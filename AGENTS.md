# AGENTS.md - Pitch Practice AI

## Project Overview
AI-powered investor pitch practice tool. Users practice 2/6/10 minute pitches with an AI acting as an investor asking targeted questions, then receive post-session feedback with strengths/weaknesses.

## Tech Stack
- **Backend**: FastAPI + Pydantic AI + SQLAlchemy 2.0 (async) + PostgreSQL 16
- **Frontend**: Next.js 14 (App Router) + TypeScript + Tailwind CSS
- **Audio**: Deepgram (STT), ElevenLabs (TTS), WebRTC
- **AI**: Google Gemini 3 Pro Preview
- **Infra**: Docker Compose + Nginx

## Architecture
- Turn-based conversation: user speaks → 2s pause detected → Deepgram finalizes → AI generates response → ElevenLabs TTS → repeat
- Session time enforcement with warnings at 1 minute remaining
- Post-session analysis pipeline for feedback generation
- Local logging of all events and errors

## Key Constraints
- Free tier: 1 session/month
- Auto-delete recordings after 7 days
- Cost target: ~$0.57-1.17/session

## Files Structure
```
pitch_demo/
├── backend/app/{main.py, config.py, database.py, models/, api/, services/, utils/}
├── frontend/src/{app/, components/, lib/}
├── data/{recordings/, postgres/}
├── docker-compose.yml
└── .env.example
```

## Required Env Vars
```
DATABASE_URL, DEEPGRAM_API_KEY, ELEVENLABS_API_KEY, GOOGLE_GEMINI_API_KEY, JWT_SECRET
```