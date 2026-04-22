import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import String, DateTime, Integer, ForeignKey, Text, JSON
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base


class PitchFeedback(Base):
    __tablename__ = "pitch_feedbacks"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("pitch_sessions.id"), unique=True
    )
    communication_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    viability_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    conviction_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    overall_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    executive_summary: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    strengths: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    weaknesses: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    actionable_suggestions: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    filler_words_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    avg_pace_wpm: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    pause_patterns: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    key_points_covered: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    questions_answered_well: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    questions_dodged: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    analyzed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    session: Mapped["PitchSession"] = relationship(
        "PitchSession", back_populates="feedback"
    )