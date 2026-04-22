"""initial migration

Revision ID: 36dd03e23f87
Revises: 
Create Date: 2026-04-21 02:21:04.136934

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '36dd03e23f87'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('users',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False, default=sa.text('gen_random_uuid()')),
        sa.Column('email', sa.String(length=255), nullable=True),
        sa.Column('password_hash', sa.String(length=255), nullable=True),
        sa.Column('subscription_tier', sa.Enum('FREE', 'PRO', 'ENTERPRISE', name='subscriptiontier'), nullable=True, server_default='FREE'),
        sa.Column('monthly_sessions_used', sa.Integer(), nullable=True, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_users_email'), 'users', ['email'], unique=True)

    op.create_table('user_rate_limits',
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('current_month', sa.Integer(), nullable=True),
        sa.Column('sessions_count', sa.Integer(), nullable=True, server_default='0'),
        sa.Column('last_reset_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
        sa.PrimaryKeyConstraint('user_id')
    )

    op.create_table('pitch_sessions',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False, default=sa.text('gen_random_uuid()')),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('duration_limit_minutes', sa.Integer(), nullable=True),
        sa.Column('pitch_type', sa.Enum('ELEVATOR', 'TWO_MIN', 'TEN_MIN', name='pitchtype'), nullable=True),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('ended_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('actual_duration_seconds', sa.Integer(), nullable=True),
        sa.Column('status', sa.Enum('PENDING', 'ACTIVE', 'COMPLETED', 'EXPIRED', name='sessionstatus'), nullable=True, server_default='PENDING'),
        sa.Column('audio_recording_path', sa.Text(), nullable=True),
        sa.Column('transcript_text', sa.Text(), nullable=True),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True, server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_pitch_sessions_user_id'), 'pitch_sessions', ['user_id'], unique=False)

    op.create_table('conversation_turns',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False, default=sa.text('gen_random_uuid()')),
        sa.Column('session_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('turn_number', sa.Integer(), nullable=True),
        sa.Column('speaker', sa.String(length=50), nullable=True),
        sa.Column('text_content', sa.Text(), nullable=True),
        sa.Column('audio_url', sa.Text(), nullable=True),
        sa.Column('timestamp_ms', sa.Integer(), nullable=True),
        sa.Column('duration_ms', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True, server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['session_id'], ['pitch_sessions.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_conversation_turns_session_id'), 'conversation_turns', ['session_id'], unique=False)

    op.create_table('pitch_feedbacks',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False, default=sa.text('gen_random_uuid()')),
        sa.Column('session_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('communication_score', sa.Integer(), nullable=True),
        sa.Column('viability_score', sa.Integer(), nullable=True),
        sa.Column('conviction_score', sa.Integer(), nullable=True),
        sa.Column('overall_score', sa.Integer(), nullable=True),
        sa.Column('executive_summary', postgresql.JSONB(asjson=True), nullable=True),
        sa.Column('strengths', postgresql.JSON(asjson=True), nullable=True),
        sa.Column('weaknesses', postgresql.JSON(asjson=True), nullable=True),
        sa.Column('actionable_suggestions', postgresql.JSON(asjson=True), nullable=True),
        sa.Column('filler_words_count', sa.Integer(), nullable=True),
        sa.Column('avg_pace_wpm', sa.Integer(), nullable=True),
        sa.Column('pause_patterns', postgresql.JSONB(asjson=True), nullable=True),
        sa.Column('key_points_covered', postgresql.JSON(asjson=True), nullable=True),
        sa.Column('questions_answered_well', postgresql.JSON(asjson=True), nullable=True),
        sa.Column('questions_dodged', postgresql.JSON(asjson=True), nullable=True),
        sa.Column('analyzed_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['session_id'], ['pitch_sessions.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('session_id')
    )


def downgrade() -> None:
    op.drop_table('pitch_feedbacks')
    op.drop_index(op.f('ix_conversation_turns_session_id'), table_name='conversation_turns')
    op.drop_table('conversation_turns')
    op.drop_index(op.f('ix_pitch_sessions_user_id'), table_name='pitch_sessions')
    op.drop_table('pitch_sessions')
    op.drop_table('user_rate_limits')
    op.drop_index(op.f('ix_users_email'), table_name='users')
    op.drop_table('users')
    op.execute('DROP TYPE IF EXISTS subscriptiontier')
    op.execute('DROP TYPE IF EXISTS pitchtype')
    op.execute('DROP TYPE IF EXISTS sessionstatus')