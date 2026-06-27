# Conversational Voice Agent with Live Monitoring and Warm Transfer

Production-oriented voice-agent application using FastAPI, LiveKit-ready room orchestration, provider-configurable LLM/STT/TTS, Twilio warm transfer, persistent appointment booking, and a polished Next.js monitoring dashboard.

```mermaid
flowchart LR
  Caller["Caller / PSTN / Browser"] --> LiveKit["LiveKit Room"]
  LiveKit --> Agent["Python Agent A"]
  Agent --> Tools["Booking Tools"]
  Tools --> DB[("Postgres or SQLite")]
  Agent --> LLM["OpenAI / Groq / OpenRouter"]
  Agent --> Events["Event Bus"]
  Events --> WS["FastAPI WebSocket"]
  WS --> Dashboard["Next.js Monitoring UI"]
  Dashboard --> Takeover["Watcher Takeover"]
  Agent --> Twilio["Twilio Warm Transfer"]
  Twilio --> Human["Human Agent Phone"]
  Agent --> Summary["Post-call Summary"]
  Summary --> DB
```

## What Is Implemented

- Conversational Agent A session flow with memory, intent detection, appointment collection, tool execution, and summary generation.
- Appointment tools: check availability, book, cancel, lookup, and reschedule with overlap prevention and phone/date validation.
- Live monitoring WebSocket broadcasting transcripts, intent, agent state, tools, call status, transfer state, and summaries.
- Watcher takeover and return-control workflow that pauses or resumes AI ownership of the conversation.
- Twilio warm transfer service with real Twilio call support when credentials are present, plus explicit accept and decline paths for local demos.
- Next.js 15 dashboard with live transcript, collected fields, participants, events, latency chart, appointments, past calls, details, settings, and responsive dark SaaS UI.
- Docker Compose for backend, frontend, Postgres, and Redis.
- Tests, lint configuration, GitHub Actions, environment templates, and sample seed data.

## Folder Structure

```text
backend/
  app/
    agents/ services/ tools/ repositories/ db/ models/ schemas/ events/ websocket/ api/ config/ utils/
  tests/
frontend/
  app/ components/ lib/ store/
.github/workflows/ci.yml
docker-compose.yml
```

## Quick Start with Docker

1. Copy environment files:

   ```bash
   cp .env.example .env
   cp frontend/.env.example frontend/.env.local
   ```

2. Start the stack:

   ```bash
   docker compose up --build
   ```

3. Open:

   - Frontend: [http://localhost:3000](http://localhost:3000)
   - Backend API docs: [http://localhost:8000/docs](http://localhost:8000/docs)

The app runs locally without paid provider credentials. Add keys to enable live LiveKit/Twilio/LLM behavior.

## Manual Setup

Backend:

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
uvicorn app.main:app --reload --port 8000
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

## Environment Variables

Root `.env`:

```bash
DATABASE_URL=sqlite:///./voice_agent.db
REDIS_URL=redis://redis:6379/0
BACKEND_CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
LIVEKIT_URL=
LIVEKIT_API_KEY=
LIVEKIT_API_SECRET=
OPENAI_API_KEY=
OPENAI_MODEL=gpt-4.1-mini
GROQ_API_KEY=
OPENROUTER_API_KEY=
LLM_PROVIDER=local
DEEPGRAM_API_KEY=
ELEVENLABS_API_KEY=
TWILIO_ACCOUNT_SID=
TWILIO_AUTH_TOKEN=
TWILIO_FROM_NUMBER=
HUMAN_AGENT_NUMBER=
PUBLIC_BASE_URL=http://localhost:8000
```

Frontend `.env.local`:

```bash
NEXT_PUBLIC_API_BASE_URL=
NEXT_PUBLIC_WS_BASE_URL=
```

## Provider Setup

LiveKit:

1. Create a LiveKit Cloud project or run LiveKit locally.
2. Set `LIVEKIT_URL`, `LIVEKIT_API_KEY`, and `LIVEKIT_API_SECRET`.
3. Use the dashboard's Connect page to create a room token. The local text call driver remains available for demo and CI.

OpenAI / Groq / OpenRouter:

1. Set `LLM_PROVIDER=openai`, `groq`, or `openrouter`.
2. Add the matching API key.
3. The backend uses provider abstraction; when unavailable, it falls back to deterministic local responses so booking and monitoring still work.

Deepgram and ElevenLabs:

1. Add `DEEPGRAM_API_KEY` and `ELEVENLABS_API_KEY`.
2. The current repository is wired for LiveKit Agents style provider configuration and keeps local text simulation available for reliable demos.

Twilio:

1. Buy or verify a Twilio phone number.
2. Set `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER`, `HUMAN_AGENT_NUMBER`, and a publicly reachable `PUBLIC_BASE_URL`.
3. Trigger a warm transfer from the dashboard or by saying "billing", "complaint", or "talk to a person".
4. Accept and decline outcomes are supported by `/api/calls/{id}/transfer/accept` and `/api/calls/{id}/transfer/decline`.

## Flow Details

Conversation:

1. A call session creates a LiveKit-style room and starts Agent A.
2. Agent A greets the caller, detects intent, collects booking fields, and updates monitoring state.
3. When fields are complete, it calls `check_availability` and then `book_appointment`.
4. Transcript, state, tools, and collected fields stream to the dashboard in real time.

Monitoring and takeover:

1. The dashboard subscribes to `/ws/calls/{call_id}`.
2. Watchers see current speaker, intent, agent state, active tool, latency, participants, call timer, and activity events.
3. Take Over pauses the AI and marks the watcher as active. Return Control resumes Agent A.

Warm transfer:

1. Human-transfer intent starts transfer and stores a spoken summary.
2. Twilio places a human-agent call when credentials are configured.
3. Accept bridges the caller to the human and exits AI control.
4. Decline resumes AI and tells the caller the team is unavailable.

Post-call summary:

1. Ending a call generates a structured summary with highlights, sentiment, duration, intent, booking, and transfer details.
2. Summaries are persisted and visible in Past Calls and Call Details.

## Verification

Run all checks:

```bash
cd backend
pytest
ruff check .

cd ../frontend
npm run lint
npm run typecheck
npm run build
```

Assignment coverage:

- Conversational Voice Agent using LiveKit-ready rooms: implemented through room/session APIs and LiveKit token generation.
- Appointment booking with function-style tools: implemented in `backend/app/tools/appointment_tools.py`.
- Real-time transcript streaming: implemented through the event bus and WebSocket endpoint.
- Live monitoring dashboard: implemented in `frontend/app/monitor/page.tsx`.
- Agent state visualization, intent, and tool status: implemented in live state cards and activity feed.
- Watcher takeover and return control: implemented through takeover APIs and dashboard controls.
- Twilio warm transfer accept and decline flows: implemented in transfer APIs and service layer.
- Post-call summaries: implemented and persisted when calls end.
- Persistent storage: SQLAlchemy models for calls, transcripts, events, appointments, summaries, and users.
- Dockerized deployment: `docker-compose.yml`, backend and frontend Dockerfiles.
- CI: `.github/workflows/ci.yml`.

## Demo Recording Checklist

Record these scenes in order:

1. Start a call from Connect Call.
2. Book an appointment by providing name, reason, date/time, and phone.
3. Show Monitoring updating transcript, intent, tool execution, and collected fields.
4. Click Take Over, send a watcher message, then Return Control.
5. Trigger warm transfer and show accept.
6. Start a second transfer and show decline.
7. End the call and open the generated summary in Past Calls.

## Troubleshooting

- If WebSocket does not connect, leave `NEXT_PUBLIC_WS_BASE_URL` empty for automatic loopback detection, or set it to the exact host you opened in the browser.
- If Postgres is unavailable, set `DATABASE_URL=sqlite:///./voice_agent.db`.
- If Twilio calls do not start, check verified trial numbers and `PUBLIC_BASE_URL`.
- If LiveKit token generation fails, verify API key, secret, and room URL.
- If provider LLM calls fail, set `LLM_PROVIDER=local` to keep the app fully demoable.
