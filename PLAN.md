Implementation Plan
Tech Stack (Finalized)
yamlBackend:
  - FastAPI (async, WebSocket support)
  - Pydantic AI (agent framework)
  - SQLAlchemy 2.0 (async ORM)
  - PostgreSQL 16
  - Redis (session state, rate limiting)
  
Audio Processing:
  - Deepgram (streaming STT) - ~$0.12/10min
  - ElevenLabs (TTS) - ~$0.25/10min
  - WebRTC (browser → server audio stream)
  
AI:
  - Anthropic Claude 3.5 Sonnet - ~$0.80/session
  
Storage:
  - PostgreSQL (metadata, transcripts)
  - Local filesystem (audio recordings)
  
Frontend:
  - Next.js 14 (App Router)
  - TypeScript
  - Tailwind CSS
  - WebRTC client library
  
Deployment:
  - Docker Compose
  - Nginx (reverse proxy)
  - Localhost
Simplified Architecture
┌─────────────────────────────────────────┐
│         Next.js Frontend                │
│  ┌──────────────┐  ┌─────────────────┐ │
│  │ Pitch Setup  │  │ Audio Recorder  │ │
│  │ (duration,   │  │ (WebRTC)        │ │
│  │  type)       │  │                 │ │
│  └──────────────┘  └─────────────────┘ │
│  ┌──────────────────────────────────┐  │
│  │ Feedback Dashboard               │  │
│  │ (narrative, strengths/weakness)  │  │
│  └──────────────────────────────────┘  │
└────────────┬────────────────────────────┘
             │ WebSocket (audio stream)
             │ REST API (session mgmt)
┌────────────▼────────────────────────────┐
│         FastAPI Backend                 │
│  ┌────────────────────────────────────┐ │
│  │  Session Manager                   │ │
│  │  - Time enforcement (2/6/10min)   │ │
│  │  - Audio buffering & storage      │ │
│  │  - State tracking                 │ │
│  └────────────────────────────────────┘ │
│  ┌────────────────────────────────────┐ │
│  │  Audio Pipeline                    │ │
│  │  - Deepgram STT (streaming)       │ │
│  │  - Transcript accumulation        │ │
│  │  - ElevenLabs TTS (AI responses)  │ │
│  └────────────────────────────────────┘ │
│  ┌────────────────────────────────────┐ │
│  │  Pydantic AI Agent                │ │
│  │  - Context: SaaS/AI startups      │ │
│  │  - Question bank (investor POV)   │ │
│  │  - Turn-based conversation        │ │
│  │  - Time-aware prompting           │ │
│  └────────────────────────────────────┘ │
│  ┌────────────────────────────────────┐ │
│  │  Post-Session Analysis             │ │
│  │  - Transcript analysis            │ │
│  │  - Narrative feedback generation  │ │
│  │  - Score calculation (internal)   │ │
│  └────────────────────────────────────┘ │
└─────────┬────────────┬─────────────────┘
          │            │
┌─────────▼──────┐  ┌──▼──────────────┐
│   PostgreSQL   │  │ Local Filesystem │
│   - Sessions   │  │ /data/recordings │
│   - Transcripts│  │ /data/audio      │
│   - Users      │  │                  │
│   - Feedback   │  │ (1-week TTL)     │
└────────────────┘  └──────────────────┘
Database Schema (Optimized)
sql-- Users & Auth
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    subscription_tier VARCHAR(20) DEFAULT 'free', -- 'free' or 'premium'
    monthly_sessions_used INT DEFAULT 0,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Pitch Sessions
CREATE TABLE pitch_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    
    -- Session config
    duration_limit_minutes INT NOT NULL CHECK (duration_limit_minutes IN (2, 6, 10)),
    pitch_type VARCHAR(50) DEFAULT 'investor_saas', -- 'investor_saas', 'investor_ai'
    
    -- Session lifecycle
    started_at TIMESTAMP NOT NULL DEFAULT NOW(),
    ended_at TIMESTAMP,
    actual_duration_seconds INT,
    status VARCHAR(20) DEFAULT 'in_progress', -- 'in_progress', 'completed', 'analyzed'
    
    -- File references
    audio_recording_path VARCHAR(500),
    transcript_text TEXT,
    
    -- Cleanup tracking
    expires_at TIMESTAMP DEFAULT (NOW() + INTERVAL '7 days'),
    
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_sessions_expires ON pitch_sessions(expires_at);
CREATE INDEX idx_sessions_user ON pitch_sessions(user_id);

-- Conversation Turns (for analysis)
CREATE TABLE conversation_turns (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id UUID REFERENCES pitch_sessions(id) ON DELETE CASCADE,
    
    turn_number INT NOT NULL,
    speaker VARCHAR(10) NOT NULL, -- 'user' or 'ai'
    
    -- Content
    text_content TEXT NOT NULL,
    audio_url VARCHAR(500), -- if we store individual chunks
    
    -- Timing
    timestamp_ms BIGINT NOT NULL, -- milliseconds from session start
    duration_ms BIGINT,
    
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_turns_session ON conversation_turns(session_id, turn_number);

-- Feedback & Analysis
CREATE TABLE pitch_feedback (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id UUID UNIQUE REFERENCES pitch_sessions(id) ON DELETE CASCADE,
    
    -- Internal scores (not shown to user)
    communication_score DECIMAL(3,2), -- 0.00 to 1.00
    viability_score DECIMAL(3,2),
    conviction_score DECIMAL(3,2),
    overall_score DECIMAL(3,2),
    
    -- Narrative feedback (shown to user)
    executive_summary TEXT NOT NULL,
    strengths JSONB NOT NULL, -- [{category: "...", description: "..."}, ...]
    weaknesses JSONB NOT NULL,
    actionable_suggestions JSONB NOT NULL,
    
    -- Communication metrics (for internal tracking)
    filler_words_count INT,
    avg_pace_wpm INT,
    pause_patterns JSONB,
    
    -- Business analysis
    key_points_covered JSONB, -- ["problem", "solution", "market size", ...]
    questions_answered_well JSONB,
    questions_dodged JSONB,
    
    analyzed_at TIMESTAMP DEFAULT NOW()
);

-- Rate limiting (Redis alternative in Postgres for localhost)
CREATE TABLE user_rate_limits (
    user_id UUID PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    current_month VARCHAR(7) NOT NULL, -- 'YYYY-MM'
    sessions_count INT DEFAULT 0,
    last_reset_at TIMESTAMP DEFAULT NOW()
);
Implementation Phases
Phase 1: Foundation (Week 1)
Day 1-2: Project Setup
bashpitch-ai/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── models/
│   │   ├── api/
│   │   │   ├── auth.py
│   │   │   ├── sessions.py
│   │   │   └── websocket.py
│   │   ├── services/
│   │   │   ├── audio_service.py
│   │   │   ├── ai_agent.py
│   │   │   └── analysis_service.py
│   │   └── utils/
│   ├── tests/
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   ├── components/
│   │   └── lib/
│   ├── package.json
│   └── Dockerfile
├── data/
│   ├── recordings/
│   └── postgres/
├── docker-compose.yml
└── .env.example
Day 3-4: Database & Auth

SQLAlchemy models
Alembic migrations
JWT authentication
User registration/login endpoints
Rate limiting logic (1 free session/month)

Day 5-7: Audio Infrastructure

WebRTC WebSocket handler
Deepgram streaming integration
Audio file storage (WAV format)
Basic transcript accumulation

Phase 2: AI Agent (Week 2)
Day 1-3: Pydantic AI Agent Core
python# Conceptual structure (not actual code)

class InvestorPitchAgent:
    """
    Context-aware AI agent for SaaS/AI startup pitches
    """
    
    def __init__(self, session_config):
        self.pitch_type = session_config.pitch_type  # saas or ai
        self.duration_minutes = session_config.duration_limit
        self.time_elapsed = 0
        self.questions_asked = []
        self.key_topics_covered = set()
        
    async def generate_response(self, user_message, conversation_history):
        """
        Generate AI response based on:
        - Pitch type (SaaS vs AI startup)
        - Time remaining
        - Topics already covered
        - Investor question patterns
        """
        
    def _build_system_prompt(self):
        """
        System prompt includes:
        - Investor persona (VC evaluating seed/Series A)
        - Industry context (SaaS/AI market dynamics)
        - Question strategy (problem, solution, market, traction, team)
        - Time awareness (push for details if 8/10min used)
        """
        
    def _select_next_question(self):
        """
        Question bank strategy:
        - First 30%: Understanding the problem/solution
        - Middle 40%: Business model, market size, competition
        - Final 30%: Traction, team, ask/round details
        """
Day 4-5: Question Bank

Curated investor questions for SaaS startups
Curated investor questions for AI startups
Context-aware question selection logic
Time-based question prioritization

Day 6-7: Conversation Flow

Turn management (user speaks → pause detected → AI responds)
Time tracking and warnings (e.g., "You have 2 minutes left")
Graceful session termination at time limit

Phase 3: Post-Session Analysis (Week 3)
Day 1-3: Analysis Pipeline
python# Analysis structure

class PitchAnalyzer:
    """
    Analyze completed pitch session
    """
    
    async def analyze_session(self, session_id):
        # 1. Load full transcript
        # 2. Extract metrics
        # 3. Generate narrative feedback
        # 4. Store results
        
    async def _analyze_communication(self, transcript):
        """
        - Filler word detection ("um", "uh", "like")
        - Speech pace calculation (WPM)
        - Pause patterns
        - Clarity assessment (via LLM)
        """
        
    async def _analyze_business_viability(self, transcript, questions_asked):
        """
        - Key components mentioned (problem, solution, market, traction, team)
        - Depth of answers to critical questions
        - Market understanding
        - Competitive awareness
        - Financial literacy (CAC, LTV, burn rate for SaaS)
        """
        
    async def _analyze_conviction(self, transcript):
        """
        - Confidence markers in language
        - Directness of answers
        - Ability to defend claims
        - Handling objections
        """
        
    async def _generate_narrative_feedback(self, metrics):
        """
        Use Claude to synthesize:
        - Executive summary (2-3 sentences)
        - Top 3 strengths (with examples)
        - Top 3 weaknesses (with examples)
        - 5 actionable suggestions
        """
Day 4-5: Feedback Generation

LLM-based narrative synthesis
Structured feedback format (strengths/weaknesses/suggestions)
Example-driven feedback (quote specific parts of pitch)

Day 6-7: Integration & Testing

End-to-end flow: pitch → analysis → feedback
Test with sample transcripts
Validate feedback quality

Phase 4: Frontend (Week 4)
Day 1-2: Session Setup UI

Pitch configuration (duration, startup type)
Session history view
Rate limit display (free: X/1 used this month)

Day 3-4: Recording Interface

WebRTC audio capture
Real-time timer display
Visual feedback (mic active, AI speaking)
Time warnings (1 minute left)

Day 5-6: Feedback Dashboard

Narrative feedback display
Strengths/weaknesses cards
Actionable suggestions list
Transcript viewer (optional)
Delete session option

Day 7: Polish & Testing

Responsive design
Error handling
Loading states
End-to-end testing with real users

Docker Compose Setup
yamlversion: '3.8'

services:
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: pitchai
      POSTGRES_USER: pitchuser
      POSTGRES_PASSWORD: ${DB_PASSWORD}
    volumes:
      - ./data/postgres:/var/lib/postgresql/data
    ports:
      - "5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U pitchuser"]
      interval: 10s
      timeout: 5s
      retries: 5

  backend:
    build: ./backend
    depends_on:
      postgres:
        condition: service_healthy
    environment:
      DATABASE_URL: postgresql+asyncpg://pitchuser:${DB_PASSWORD}@postgres:5432/pitchai
      DEEPGRAM_API_KEY: ${DEEPGRAM_API_KEY}
      ELEVENLABS_API_KEY: ${ELEVENLABS_API_KEY}
      ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY}
      JWT_SECRET: ${JWT_SECRET}
    volumes:
      - ./data/recordings:/app/data/recordings
    ports:
      - "8000:8000"

  frontend:
    build: ./frontend
    depends_on:
      - backend
    environment:
      NEXT_PUBLIC_API_URL: http://localhost:8000
    ports:
      - "3000:3000"

  nginx:
    image: nginx:alpine
    depends_on:
      - frontend
      - backend
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
    ports:
      - "80:80"
Key Technical Decisions
1. Turn-Based Conversation Flow
User speaks → Pause detected (2s silence) → 
Deepgram finalizes transcript → 
Pydantic AI generates response → 
ElevenLabs TTS → 
Audio played to user →
Repeat
Why turn-based for MVP:

Simpler state management
Clearer conversational boundaries
Easier to debug
Lower API costs (not streaming Claude responses)

2. Time Enforcement Strategy
python# Pseudo-code
class SessionTimer:
    def __init__(self, duration_minutes):
        self.limit_seconds = duration_minutes * 60
        self.elapsed = 0
        
    async def check_time_warnings(self):
        remaining = self.limit_seconds - self.elapsed
        
        if remaining == 60:
            # AI: "You have one minute remaining to wrap up"
            return "time_warning_1min"
        elif remaining == 0:
            # Force end session
            return "time_expired"
3. Audio Storage Strategy

Format: WAV (uncompressed, easier to work with)
Path: /data/recordings/{user_id}/{session_id}/full_session.wav
Cleanup: Cron job runs daily, deletes sessions where expires_at < NOW()

4. Question Bank Architecture
pythonSAAS_INVESTOR_QUESTIONS = {
    "early": [  # First 30% of time
        "What specific problem are you solving?",
        "Who experiences this problem most acutely?",
        "Walk me through your solution.",
        "What's your unfair advantage?",
    ],
    "middle": [  # Middle 40%
        "How big is the market opportunity?",
        "Who are your main competitors?",
        "What's your business model?",
        "What are your unit economics? CAC and LTV?",
        "How do you acquire customers?",
    ],
    "late": [  # Final 30%
        "What traction do you have so far?",
        "Who's on the founding team?",
        "How much are you raising and at what valuation?",
        "What are the biggest risks to this business?",
    ]
}

AI_STARTUP_QUESTIONS = {
    "early": [
        "What's the AI/ML core of your product?",
        "What data moat do you have?",
        "Is this a feature or a product?",
    ],
    "middle": [
        "How do you defend against OpenAI/Google building this?",
        "What's your inference cost structure?",
        "How does accuracy impact your business model?",
        "What's your model training strategy?",
    ],
    "late": [
        "What AI talent is on your team?",
        "How do you handle model hallucinations/errors?",
        "What regulatory considerations exist?",
    ]
}
Cost Breakdown (Per Session)
Service2min6min10minDeepgram STT$0.024$0.072$0.12ElevenLabs TTS (3 AI turns)$0.15$0.20$0.25Claude API (conversation + analysis)$0.40$0.60$0.80Total$0.57$0.87$1.17
Well within $2 budget! Room for more AI turns or deeper analysis.
MVP Success Criteria

✅ User can complete 2/6/10 minute investor pitch
✅ AI asks 3-5 relevant questions during pitch
✅ Session auto-terminates at time limit
✅ Post-session feedback generated within 30 seconds
✅ Feedback includes narrative summary + strengths/weaknesses/suggestions
✅ Free users limited to 1 session/month
✅ Users can delete their sessions
✅ Data auto-deleted after 7 days

Week-by-Week Checklist
Week 1:

 Docker Compose setup
 PostgreSQL schema + migrations
 User auth (register, login, JWT)
 WebSocket audio streaming
 Deepgram integration
 Audio file storage

Week 2:

 Pydantic AI agent setup
 Question bank (SaaS + AI startups)
 Conversation turn management
 Time tracking & enforcement
 ElevenLabs TTS integration

Week 3:

 Post-session analysis pipeline
 Communication metrics extraction
 Business viability analysis
 Narrative feedback generation
 Feedback storage

Week 4:

 Next.js frontend setup
 Session configuration UI
 Recording interface with WebRTC
 Feedback dashboard
 Session history & deletion
 End-to-end testing

Critical Implementation Notes

WebSocket Connection Management:

Handle disconnections gracefully
Reconnection strategy with session state recovery
Heartbeat/ping-pong to keep connection alive


Audio Quality:

Enforce minimum mic quality requirements
Test on different browsers (Chrome/Firefox/Safari)
Handle audio echo/feedback issues


AI Response Latency:

Target <3 seconds from user pause to AI audio playback
Pipeline: STT finalize (0.5s) + AI generation (1-2s) + TTS (0.5-1s)
Show "AI is thinking..." indicator during generation


Rate Limiting:

Check at session start: if user.monthly_sessions_used >= 1 and user.subscription_tier == 'free': raise RateLimitError
Reset counter on 1st of each month (cron job)


Data Privacy:

User-initiated deletion: immediate removal from DB + filesystem
Auto-expiry: cron job runs daily at 2 AM
No data shared with third parties (all processing in-house)



