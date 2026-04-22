import asyncio
import json
import uuid
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from ..database import get_db
from ..models.user import User
from ..models.pitch_session import PitchSession, SessionStatus
from ..models.conversation_turn import ConversationTurn
from .deps import get_current_user
from ..config import get_settings
from ..services.audio_service import audio_service, StreamingSTTHandler

router = APIRouter()


class ConnectionManager:
    def __init__(self):
        self.active_connections: dict[str, WebSocket] = {}

    async def connect(self, session_id: str, websocket: WebSocket):
        await websocket.accept()
        self.active_connections[session_id] = websocket

    def disconnect(self, session_id: str):
        if session_id in self.active_connections:
            del self.active_connections[session_id]

    async def send_json(self, session_id: str, data: dict):
        if session_id in self.active_connections:
            await self.active_connections[session_id].send_json(data)

    async def send_bytes(self, session_id: str, data: bytes):
        if session_id in self.active_connections:
            await self.active_connections[session_id].send_bytes(data)


manager = ConnectionManager()


WS_MESSAGE_TYPES = {
    "AUDIO": "audio",
    "TRANSCRIPT": "transcript",
    "SESSION_STATE": "session_state",
    "TIME_WARNING": "time_warning",
    "SESSION_END": "session_end",
    "AI_RESPONSE": "ai_response",
    "ERROR": "error",
}


class PitchSessionWebSocket:
    def __init__(
        self,
        websocket: WebSocket,
        session: PitchSession,
        user: User,
        db: AsyncSession
    ):
        self.websocket = websocket
        self.session = session
        self.user = user
        self.db = db
        self.settings = get_settings()

        self.stt_handler: Optional[StreamingSTTHandler] = None
        self.audio_buffer = bytearray()
        self.transcript_history = []

        self.session_start_time: Optional[float] = None
        self.time_limit_seconds = session.duration_limit_minutes * 60
        self.elapsed_seconds = 0

        self.turn_number = 0
        self.last_audio_time: Optional[float] = None
        self.silence_threshold = 2.0

        self.is_active = True
        self.warning_sent = False

    async def initialize(self):
        self.stt_handler = await audio_service.start_streaming_stt()
        await self.stt_handler.start()
        self.session_start_time = time.time()

    async def handle_audio_chunk(self, audio_data: bytes):
        if not self.stt_handler:
            return

        self.audio_buffer.extend(audio_data)
        await self.stt_handler.stream_audio(audio_data)
        self.last_audio_time = time.time()

    async def check_silence_and_process(self):
        if not self.last_audio_time or not self.stt_handler:
            return None

        elapsed_since_audio = time.time() - self.last_audio_time

        if elapsed_since_audio >= self.silence_threshold:
            transcript = await self.stt_handler.wait_for_final(timeout=0.5)

            if transcript:
                return await self.process_user_turn(transcript)

        return None

    async def process_user_turn(self, transcript: str) -> Optional[dict]:
        self.turn_number += 1

        turn = ConversationTurn(
            session_id=self.session.id,
            turn_number=self.turn_number,
            speaker="user",
            text_content=transcript,
            timestamp_ms=int((time.time() - self.session_start_time) * 1000)
        )

        self.db.add(turn)
        await self.db.commit()
        await self.db.refresh(turn)

        self.transcript_history.append({
            "speaker": "user",
            "text": transcript,
            "turn": self.turn_number
        })

        ai_response_text = await self.generate_ai_response(transcript)

        if ai_response_text:
            await self.send_ai_response(ai_response_text)

            ai_turn = ConversationTurn(
                session_id=self.session.id,
                turn_number=self.turn_number,
                speaker="ai",
                text_content=ai_response_text,
                timestamp_ms=int((time.time() - self.session_start_time) * 1000)
            )
            self.db.add(ai_turn)
            await self.db.commit()

            self.transcript_history.append({
                "speaker": "ai",
                "text": ai_response_text,
                "turn": self.turn_number
            })

        return {"turn": turn, "ai_response": ai_response_text}

    async def generate_ai_response(self, user_transcript: str) -> Optional[str]:
        pitch_type = self.session.pitch_type.value if self.session.pitch_type else "two_min"

        conversation_context = "\n".join([
            f"{t['speaker']}: {t['text']}"
            for t in self.transcript_history[-5:]
        ])

        prompt = f"""You are an investor conducting a pitch meeting. The founder is pitching their {pitch_type} startup.

Previous conversation:
{conversation_context}

The founder just said: "{user_transcript}"

Ask a relevant, probing question that a real investor would ask. Keep it brief and conversational. If they finished their pitch, ask a tough question about market size, competition, or business model."""

        try:
            from google.genai import Client
            client = Client(api_key=self.settings.GOOGLE_GEMINI_API_KEY).aio

            response = await client.models.generate_content(
                model="gemini-2.0-flash",
                contents=prompt,
                config={
                    "max_output_tokens": 200,
                }
            )

            response_text = response.text
            return response_text.strip()

        except Exception as e:
            print(f"AI response generation error: {e}")
            return "Could you tell me more about your business model?"

    async def send_ai_response(self, text: str):
        await self.websocket.send_json({
            "type": WS_MESSAGE_TYPES["TRANSCRIPT"],
            "speaker": "ai",
            "text": text
        })

        audio_bytes = await audio_service.synthesize_speech(text)

        await self.websocket.send_json({
            "type": WS_MESSAGE_TYPES["AI_RESPONSE"],
            "text": text,
            "has_audio": True
        })

        await self.websocket.send_bytes(audio_bytes)

    async def check_time_limits(self):
        if not self.session_start_time:
            return

        self.elapsed_seconds = time.time() - self.session_start_time
        remaining_seconds = self.time_limit_seconds - self.elapsed_seconds

        if remaining_seconds <= 60 and not self.warning_sent:
            await self.websocket.send_json({
                "type": WS_MESSAGE_TYPES["TIME_WARNING"],
                "message": f"1 minute remaining",
                "remaining_seconds": int(remaining_seconds)
            })
            self.warning_sent = True

        if remaining_seconds <= 0:
            await self.end_session()
            return {"reason": "time_expired", "duration": self.elapsed_seconds}

        return None

    async def end_session(self):
        self.is_active = False

        if self.stt_handler:
            await self.stt_handler.finalize()

        full_transcript = "\n".join([
            f"{t['speaker']}: {t['text']}"
            for t in self.transcript_history
        ])

        self.session.transcript_text = full_transcript
        self.session.status = SessionStatus.COMPLETED
        self.session.ended_at = datetime.now(timezone.utc)
        self.session.actual_duration_seconds = int(self.elapsed_seconds)

        if self.audio_buffer:
            audio_path = await audio_service.save_audio_recording(
                bytes(self.audio_buffer),
                self.session.id,
                self.user.id
            )
            self.session.audio_recording_path = audio_path

        await self.db.commit()
        await self.db.refresh(self.session)

        await self.websocket.send_json({
            "type": WS_MESSAGE_TYPES["SESSION_END"],
            "session_id": str(self.session.id),
            "status": "completed",
            "duration_seconds": int(self.elapsed_seconds)
        })

    async def cleanup(self):
        if self.stt_handler:
            await self.stt_handler.finalize()


async def get_session_from_websocket(
    session_id: str,
    token: Optional[str],
    db: AsyncSession
) -> tuple[PitchSession, User]:
    from models.user import User
    import jwt

    settings = get_settings()

    try:
        payload = jwt.decode(
            token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM]
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token"
        )

    user_id = payload.get("user_id")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload"
        )

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )

    try:
        session_uuid = uuid.UUID(session_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid session ID format"
        )

    result = await db.execute(
        select(PitchSession).where(
            PitchSession.id == session_uuid,
            PitchSession.user_id == user.id
        )
    )
    session = result.scalar_one_or_none()

    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found"
        )

    if session.status != SessionStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Session is not active (status: {session.status.value})"
        )

    return session, user


@router.websocket("/ws/{session_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    session_id: str,
    token: str,
    db: AsyncSession = Depends(get_db)
):
    try:
        session, user = await get_session_from_websocket(session_id, token, db)
    except HTTPException as e:
        await websocket.close(code=4004, reason=e.detail)
        return

    await manager.connect(session_id, websocket)

    session_handler = PitchSessionWebSocket(websocket, session, user, db)

    try:
        await session_handler.initialize()

        await websocket.send_json({
            "type": WS_MESSAGE_TYPES["SESSION_STATE"],
            "session_id": str(session.id),
            "status": "active",
            "duration_limit_minutes": session.duration_limit_minutes
        })

        silence_check_task = None

        while session_handler.is_active:
            try:
                message = await asyncio.wait_for(
                    websocket.receive(),
                    timeout=0.5
                )

                if "text" in message:
                    try:
                        data = json.loads(message["text"])
                        msg_type = data.get("type")

                        if msg_type == WS_MESSAGE_TYPES["AUDIO"]:
                            if silence_check_task and not silence_check_task.done():
                                silence_check_task.cancel()

                            audio_data = bytes(data.get("data", []))
                            await session_handler.handle_audio_chunk(audio_data)

                            silence_check_task = asyncio.create_task(
                                session_handler.check_silence_and_process()
                            )

                        elif msg_type == "ping":
                            await websocket.send_json({"type": "pong"})

                    except json.JSONDecodeError:
                        pass

                elif "bytes" in message:
                    audio_data = message["bytes"]
                    if silence_check_task and not silence_check_task.done():
                        silence_check_task.cancel()

                    await session_handler.handle_audio_chunk(audio_data)

                    silence_check_task = asyncio.create_task(
                        session_handler.check_silence_and_process()
                    )

                time_check = await session_handler.check_time_limits()
                if time_check:
                    break

            except asyncio.TimeoutError:
                if silence_check_task and not silence_check_task.done():
                    try:
                        result = await asyncio.wait_for(
                            silence_check_task,
                            timeout=0.1
                        )
                    except asyncio.TimeoutError:
                        silence_check_task.cancel()

                time_check = await session_handler.check_time_limits()
                if time_check:
                    break

    except WebSocketDisconnect:
        pass

    except Exception as e:
        await websocket.send_json({
            "type": WS_MESSAGE_TYPES["ERROR"],
            "message": str(e)
        })

    finally:
        await session_handler.cleanup()
        manager.disconnect(session_id)


@router.websocket("/ws/sessions/{session_id}")
async def websocket_session_endpoint(
    websocket: WebSocket,
    session_id: str,
    db: AsyncSession = Depends(get_db)
):
    from fastapi import Query

    token = Query(default=None)

    session, user = await get_session_from_websocket(session_id, token, db)

    await manager.connect(session_id, websocket)

    session_handler = PitchSessionWebSocket(websocket, session, user, db)

    try:
        await session_handler.initialize()

        await websocket.send_json({
            "type": WS_MESSAGE_TYPES["SESSION_STATE"],
            "session_id": str(session.id),
            "status": "active",
            "duration_limit_minutes": session.duration_limit_minutes
        })

        silence_check_task = None

        while session_handler.is_active:
            try:
                message = await asyncio.wait_for(
                    websocket.receive(),
                    timeout=0.5
                )

                if "text" in message:
                    try:
                        data = json.loads(message["text"])
                        msg_type = data.get("type")

                        if msg_type == WS_MESSAGE_TYPES["AUDIO"]:
                            if silence_check_task and not silence_check_task.done():
                                silence_check_task.cancel()

                            audio_data = bytes(data.get("data", []))
                            await session_handler.handle_audio_chunk(audio_data)

                            silence_check_task = asyncio.create_task(
                                session_handler.check_silence_and_process()
                            )

                        elif msg_type == "ping":
                            await websocket.send_json({"type": "pong"})

                    except json.JSONDecodeError:
                        pass

                elif "bytes" in message:
                    audio_data = message["bytes"]
                    if silence_check_task and not silence_check_task.done():
                        silence_check_task.cancel()

                    await session_handler.handle_audio_chunk(audio_data)

                    silence_check_task = asyncio.create_task(
                        session_handler.check_silence_and_process()
                    )

                time_check = await session_handler.check_time_limits()
                if time_check:
                    break

            except asyncio.TimeoutError:
                if silence_check_task and not silence_check_task.done():
                    try:
                        result = await asyncio.wait_for(
                            silence_check_task,
                            timeout=0.1
                        )
                    except asyncio.TimeoutError:
                        silence_check_task.cancel()

                time_check = await session_handler.check_time_limits()
                if time_check:
                    break

    except WebSocketDisconnect:
        pass

    except Exception as e:
        await websocket.send_json({
            "type": WS_MESSAGE_TYPES["ERROR"],
            "message": str(e)
        })

    finally:
        await session_handler.cleanup()
        manager.disconnect(session_id)