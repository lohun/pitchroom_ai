import asyncio
import json
import uuid
from pathlib import Path
from typing import Optional
import io

import aiofiles
from deepgram import (
    DeepgramClient
)
from deepgram.core.events import EventType as LiveTranscriptionEvents
from elevenlabs import ElevenLabs, save

from ..config import get_settings


class AudioService:
    def __init__(self):
        settings = get_settings()
        self.deepgram = DeepgramClient()
        self.elevenlabs = ElevenLabs(api_key=settings.ELEVENLABS_API_KEY)
        self.settings = settings

    async def start_streaming_stt(self) -> "StreamingSTTHandler":
        return StreamingSTTHandler(self.deepgram)

    async def synthesize_speech(self, text: str) -> bytes:
        audio = self.elevenlabs.text_to_speech.convert(
            voice_id="pNInz6obpgDQHFfCZkt8",
            text=text,
            model_id="eleven_multilingual_v2"
        )
        audio_bytes = b"".join(audio)
        return audio_bytes

    async def save_audio_recording(
        self,
        audio_data: bytes,
        session_id: uuid.UUID,
        user_id: uuid.UUID
    ) -> str:
        recordings_path = Path(self.settings.RECORDINGS_PATH)
        user_dir = recordings_path / str(user_id)
        user_dir.mkdir(parents=True, exist_ok=True)

        file_path = user_dir / f"{session_id}.wav"

        async with aiofiles.open(file_path, "wb") as f:
            await f.write(audio_data)

        return str(file_path)


class StreamingSTTHandler:
    def __init__(self, deepgram_client: DeepgramClient):
        self.client = deepgram_client
        self.connection = None
        self.transcript_buffer = ""
        self.final_transcript = ""
        self.is_finalizing = False
        self.end_of_speech_received = asyncio.Event()
        self._current_text = ""

    async def start(self):
        self.connection = self.client.live.transcription({
            "model": "nova-2",
            "language": "en-US",
            "interim_results": True,
            "punctuate": True,
            "smart_format": True,
            "endpointing": "200ms",
        })

        self.connection.on(LiveTranscriptionEvents.TranscriptReceived, self._on_transcript)
        self.connection.on(LiveTranscriptionEvents.SpeechStarted, self._on_speech_started)
        self.connection.on(LiveTranscriptionEvents.EndOfSpeech, self._on_end_of_speech)
        self.connection.on(LiveTranscriptionEvents.Error, self._on_error)

        await self.connection.start()

    async def stream_audio(self, audio_chunk: bytes):
        if self.connection:
            await self.connection.send(audio_chunk)

    async def finalize(self):
        if self.connection:
            await self.connection.finish()
            self.connection = None

    def _on_transcript(self, result: dict):
        transcript = result.get("channel", {}).get("alternatives", [{}])[0].get("transcript", "")
        is_final = result.get("is_final", False)

        if transcript:
            if is_final:
                self.transcript_buffer += " " + transcript
                self.final_transcript = self.transcript_buffer.strip()
            else:
                self._current_text = self.transcript_buffer + " " + transcript

    def _on_speech_started(self, result: dict):
        pass

    def _on_end_of_speech(self, result: dict):
        self.end_of_speech_received.set()

    def _on_error(self, error: dict):
        print(f"Deepgram error: {error}")

    async def wait_for_final(self, timeout: float = 2.0) -> Optional[str]:
        try:
            await asyncio.wait_for(
                self.end_of_speech_received.wait(),
                timeout=timeout
            )
        except asyncio.TimeoutError:
            pass

        if self.final_transcript:
            result = self.final_transcript
            self.transcript_buffer = ""
            self.final_transcript = ""
            self._current_text = ""
            self.end_of_speech_received.clear()
            return result

        return None

    def get_interim_text(self) -> str:
        return self._current_text.strip()


audio_service = AudioService()