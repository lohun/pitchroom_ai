import uuid
from datetime import datetime
from enum import Enum
from logging.config import fileConfig

from sqlalchemy import Column, String, Integer, DateTime, Text, ForeignKey, Enum as SQLEnum
from sqlalchemy.dialects.postgresql import UUID, JSON, JSONB
from sqlalchemy.orm import declarative_base

from alembic import context

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


Base = declarative_base()


class SubscriptionTier(str, Enum):
    FREE = "free"
    PRO = "pro"
    ENTERPRISE = "enterprise"


class PitchType(str, Enum):
    ELEVATOR = "elevator"
    TWO_MIN = "two_min"
    TEN_MIN = "ten_min"


class SessionStatus(str, Enum):
    PENDING = "pending"
    ACTIVE = "active"
    COMPLETED = "completed"
    EXPIRED = "expired"


class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, index=True)
    password_hash = Column(String(255))
    subscription_tier = Column(SQLEnum(SubscriptionTier), default=SubscriptionTier.FREE)
    monthly_sessions_used = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)


class UserRateLimit(Base):
    __tablename__ = "user_rate_limits"

    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), primary_key=True)
    current_month = Column(Integer)
    sessions_count = Column(Integer, default=0)
    last_reset_at = Column(DateTime(timezone=True))


class PitchSession(Base):
    __tablename__ = "pitch_sessions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), index=True)
    duration_limit_minutes = Column(Integer)
    pitch_type = Column(SQLEnum(PitchType))
    started_at = Column(DateTime(timezone=True), nullable=True)
    ended_at = Column(DateTime(timezone=True), nullable=True)
    actual_duration_seconds = Column(Integer, nullable=True)
    status = Column(SQLEnum(SessionStatus), default=SessionStatus.PENDING)
    audio_recording_path = Column(Text, nullable=True)
    transcript_text = Column(Text, nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)


class ConversationTurn(Base):
    __tablename__ = "conversation_turns"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id = Column(UUID(as_uuid=True), ForeignKey("pitch_sessions.id"), index=True)
    turn_number = Column(Integer)
    speaker = Column(String(50))
    text_content = Column(Text, nullable=True)
    audio_url = Column(Text, nullable=True)
    timestamp_ms = Column(Integer, nullable=True)
    duration_ms = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)


class PitchFeedback(Base):
    __tablename__ = "pitch_feedbacks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id = Column(UUID(as_uuid=True), ForeignKey("pitch_sessions.id"), unique=True)
    communication_score = Column(Integer, nullable=True)
    viability_score = Column(Integer, nullable=True)
    conviction_score = Column(Integer, nullable=True)
    overall_score = Column(Integer, nullable=True)
    executive_summary = Column(JSONB, nullable=True)
    strengths = Column(JSON, nullable=True)
    weaknesses = Column(JSON, nullable=True)
    actionable_suggestions = Column(JSON, nullable=True)
    filler_words_count = Column(Integer, nullable=True)
    avg_pace_wpm = Column(Integer, nullable=True)
    pause_patterns = Column(JSONB, nullable=True)
    key_points_covered = Column(JSON, nullable=True)
    questions_answered_well = Column(JSON, nullable=True)
    questions_dodged = Column(JSON, nullable=True)
    analyzed_at = Column(DateTime(timezone=True), nullable=True)


target_metadata = Base.metadata