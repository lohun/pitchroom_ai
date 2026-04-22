import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete as sql_delete

from ..database import get_db
from ..models.user import User, SubscriptionTier
from ..models.pitch_session import PitchSession, PitchType, SessionStatus
from ..models.conversation_turn import ConversationTurn
from .deps import get_current_user
from ..config import get_settings

router = APIRouter(prefix="/sessions", tags=["sessions"])


class CreateSessionRequest(BaseModel):
    duration_limit_minutes: int
    pitch_type: str

    class Config:
        json_schema_extra = {
            "example": {
                "duration_limit_minutes": 6,
                "pitch_type": "investor_saas"
            }
        }


class CreateSessionResponse(BaseModel):
    session_id: str
    message: str


class SessionListItem(BaseModel):
    id: str
    duration_limit_minutes: int
    pitch_type: str
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


class SessionDetailResponse(BaseModel):
    id: str
    user_id: str
    duration_limit_minutes: int
    pitch_type: str
    status: str
    started_at: datetime | None
    ended_at: datetime | None
    actual_duration_seconds: int | None
    audio_recording_path: str | None
    transcript_text: str | None
    created_at: datetime

    class Config:
        from_attributes = True


class StartSessionResponse(BaseModel):
    session_id: str
    status: str
    websocket_url: str


class EndSessionResponse(BaseModel):
    session_id: str
    status: str
    actual_duration_seconds: int
    feedback: dict | None


def check_rate_limit(user: User) -> None:
    if user.subscription_tier == SubscriptionTier.FREE and user.monthly_sessions_used >= 1:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Monthly session limit reached. Upgrade to Pro for unlimited sessions."
        )


@router.post("", response_model=CreateSessionResponse, status_code=status.HTTP_201_CREATED)
async def create_session(
    request: CreateSessionRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    if request.duration_limit_minutes not in [2, 6, 10]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="duration_limit_minutes must be 2, 6, or 10"
        )

    if request.pitch_type not in ["investor_saas", "investor_ai", "seed", "series_a", "series_b", "extension"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="pitch_type must be 'investor_saas' or 'investor_ai'"
        )

    # check_rate_limit(current_user)

    pitch_type_map = {
        "investor_saas": PitchType.TWO_MIN,
        "investor_ai": PitchType.TEN_MIN,
        "seed": PitchType.TEN_MIN,
        "series_a": PitchType.TEN_MIN,
        "series_b": PitchType.TEN_MIN,
        "extension": PitchType.TEN_MIN,
    }

    session = PitchSession(
        user_id=current_user.id,
        duration_limit_minutes=request.duration_limit_minutes,
        pitch_type=pitch_type_map[request.pitch_type],
        status=SessionStatus.PENDING
    )

    db.add(session)
    current_user.monthly_sessions_used += 1
    await db.commit()
    await db.refresh(session)

    return CreateSessionResponse(
        session_id=str(session.id),
        message="Session created successfully"
    )


@router.get("", response_model=list[SessionListItem])
async def list_sessions(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(PitchSession)
        .where(PitchSession.user_id == current_user.id)
        .order_by(PitchSession.created_at.desc())
    )
    sessions = result.scalars().all()

    return [
        SessionListItem(
            id=str(s.id),
            duration_limit_minutes=s.duration_limit_minutes,
            pitch_type=s.pitch_type.value,
            status=s.status.value,
            created_at=s.created_at
        )
        for s in sessions
    ]


@router.get("/{session_id}", response_model=SessionDetailResponse)
async def get_session(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(PitchSession).where(
            PitchSession.id == session_id,
            PitchSession.user_id == current_user.id
        )
    )
    session = result.scalar_one_or_none()

    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found"
        )

    return SessionDetailResponse(
        id=str(session.id),
        user_id=str(session.user_id),
        duration_limit_minutes=session.duration_limit_minutes,
        pitch_type=session.pitch_type.value,
        status=session.status.value,
        started_at=session.started_at,
        ended_at=session.ended_at,
        actual_duration_seconds=session.actual_duration_seconds,
        audio_recording_path=session.audio_recording_path,
        transcript_text=session.transcript_text,
        created_at=session.created_at
    )


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(PitchSession).where(
            PitchSession.id == session_id,
            PitchSession.user_id == current_user.id
        )
    )
    session = result.scalar_one_or_none()

    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found"
        )

    if session.audio_recording_path:
        try:
            if os.path.exists(session.audio_recording_path):
                os.remove(session.audio_recording_path)
        except OSError:
            pass

    await db.execute(
        sql_delete(ConversationTurn).where(ConversationTurn.session_id == session_id)
    )
    await db.delete(session)
    await db.commit()


@router.post("/{session_id}/start", response_model=StartSessionResponse)
async def start_session(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(PitchSession).where(
            PitchSession.id == session_id,
            PitchSession.user_id == current_user.id
        )
    )
    session = result.scalar_one_or_none()

    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found"
        )

    if session.status != SessionStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot start session in {session.status.value} status"
        )

    settings = get_settings()
    recordings_path = Path(settings.RECORDINGS_PATH)
    audio_dir = recordings_path / str(current_user.id)
    audio_dir.mkdir(parents=True, exist_ok=True)

    audio_path = audio_dir / f"{session_id}.webm"

    session.status = SessionStatus.ACTIVE
    session.started_at = datetime.now(timezone.utc)
    session.audio_recording_path = str(audio_path)

    await db.commit()
    await db.refresh(session)

    ws_url = f"ws://localhost:8000/ws/sessions/{session_id}"

    return StartSessionResponse(
        session_id=str(session.id),
        status=session.status.value,
        websocket_url=ws_url
    )


@router.post("/{session_id}/end", response_model=EndSessionResponse)
async def end_session(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(PitchSession).where(
            PitchSession.id == session_id,
            PitchSession.user_id == current_user.id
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
            detail=f"Cannot end session in {session.status.value} status"
        )

    ended_at = datetime.now(timezone.utc)
    actual_duration = int((ended_at - session.started_at).total_seconds())

    session.status = SessionStatus.COMPLETED
    session.ended_at = ended_at
    session.actual_duration_seconds = actual_duration

    await db.commit()
    await db.refresh(session)

    feedback = None
    if session.feedback:
        feedback = {
            "overall_score": session.feedback.overall_score,
            "strengths": session.feedback.strengths,
            "weaknesses": session.feedback.weaknesses,
            "actionable_suggestions": session.feedback.actionable_suggestions
        }

    return EndSessionResponse(
        session_id=str(session.id),
        status=session.status.value,
        actual_duration_seconds=session.actual_duration_seconds,
        feedback=feedback
    )