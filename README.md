# Conversational Voice Agent with Live Monitoring and Warm Transfer

Production-oriented voice-agent application using FastAPI, LiveKit-ready room orchestration, provider-configurable LLM/STT/TTS, Twilio warm transfer, persistent appointment booking, and a polished Next.js monitoring dashboard.

## Here's Loom video link:
part 1 : https://www.loom.com/share/89944780154e4f95a2d5a983ff4eb8b3
part 2 : https://www.loom.com/share/4d8d9f8131d146d0ad0df311fa794f4a

```mermaid
flowchart LR
  Caller["Caller / PSTN / Browser"] --> LiveKit["LiveKit Room"]
  LiveKit --> Agent["Python Asha agent"]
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

- Conversational Asha session flow with memory, intent detection, appointment collection, tool execution, and summary generation.
- Appointment tools: check availability, book, cancel, lookup, and reschedule with overlap prevention and phone/date validation.
- Live monitoring WebSocket broadcasting transcripts, intent, agent state, tools, call status, transfer state, and summaries.
- Watcher takeover and return-control workflow that pauses or resumes AI ownership of the conversation.
- Twilio warm transfer service with real Twilio call support and explicit accept and decline paths.
- Next.js 15 dashboard with live transcript, collected fields, participants, events, latency chart, appointments, past calls, details, settings, and responsive dark SaaS UI.
- Docker Compose for backend, frontend, Postgres, and Redis.
- Tests, lint configuration, GitHub Actions, environment templates, and clean empty-database startup.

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

Provider-backed features require real API keys. The app does not generate fake LiveKit tokens,
fake Twilio transfers, or fake LLM summaries when keys are missing.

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
OPENAI_MODEL=gpt-5.4-mini
GROQ_API_KEY=
OPENROUTER_API_KEY=
LLM_PROVIDER=openai
LLM_MODEL=gpt-5.4-mini
DEEPGRAM_API_KEY=
STT_PROVIDER=deepgram
STT_MODEL=nova-3
TTS_PROVIDER=deepgram
TTS_MODEL=aura-2-thalia-en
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

The root `.env` and `frontend/.env.local` files are created for local use. Keep real
keys in `.env`; do not commit secrets.

LiveKit:

1. Create a LiveKit Cloud project or run LiveKit locally.
2. In LiveKit Cloud, open the project dashboard and copy `LIVEKIT_URL`,
   `LIVEKIT_API_KEY`, and `LIVEKIT_API_SECRET`. With the LiveKit CLI, `lk cloud auth`
   links a Cloud project and `lk project list --json` can show the URL, key, and
   secret for local environment setup.
3. Use the dashboard's Connect page to create a room token after the keys are present.

OpenAI / Groq / OpenRouter:

1. Choose exactly one provider with `LLM_PROVIDER=openai`, `groq`, or `openrouter`.
2. Set `LLM_MODEL` to a model supported by that provider.
3. Add the matching key: `OPENAI_API_KEY`, `GROQ_API_KEY`, or `OPENROUTER_API_KEY`.
4. OpenAI keys are created in the OpenAI Platform project API Keys page.
5. Groq keys are created in GroqCloud Console > API Keys.
6. OpenRouter keys are created in OpenRouter > Settings > Keys. Use OpenRouter
   model ids such as `openai/gpt-4o-mini`, not bare OpenAI model ids.

Deepgram:

1. Sign in to the Deepgram Console, create an API key, and set `DEEPGRAM_API_KEY`.
2. Keep `STT_PROVIDER=deepgram` and `TTS_PROVIDER=deepgram`.
3. Use `STT_MODEL=nova-3` for general transcription, or a streaming/conversational model when wiring the full LiveKit worker.
4. Use a Deepgram Aura TTS model in `TTS_MODEL`.
5. Missing keys produce explicit configuration errors; provider-backed behavior is not simulated.

Twilio:

1. Buy or verify a Twilio phone number.
2. Set `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER`, `HUMAN_AGENT_NUMBER`, and a publicly reachable `PUBLIC_BASE_URL`.
3. Trigger a warm transfer from the dashboard or by saying "billing", "complaint", or "talk to a person".
4. Accept and decline outcomes are supported by `/api/calls/{id}/transfer/accept` and `/api/calls/{id}/transfer/decline`.

Twilio trial accounts can make real API requests, but trial restrictions apply.
For production behavior, upgrade the Twilio account and use verified or owned phone
numbers.

## Cost Notes

This stack is not guaranteed to be totally free end to end.

- LiveKit Cloud has a free Build plan, but production usage can exceed free quotas.
- Twilio trial accounts include limited trial credits and trial restrictions; production phone calls require paid Twilio usage.
- OpenAI API usage is paid separately by model/token usage.
- Deepgram provides both STT and TTS with free-start credits, but real production usage is metered.
- Groq and OpenRouter availability and free-model limits depend on their current account policies.

Check each provider dashboard before recording calls or running production traffic.

## Flow Details

Conversation:

1. A call session creates a LiveKit-style room and starts Asha.
2. Asha greets the caller, detects intent, collects booking fields, and updates monitoring state.
3. When fields are complete, it calls `check_availability` and then `book_appointment`.
4. Transcript, state, tools, and collected fields stream to the dashboard in real time.

Monitoring and takeover:

1. The dashboard subscribes to `/ws/calls/{call_id}`.
2. Watchers see current speaker, intent, agent state, active tool, latency, participants, call timer, and activity events.
3. The `Record` button captures browser microphone audio, sends it to Deepgram STT,
   and plays Asha responses through Deepgram TTS.
4. Take Over pauses the AI and marks the watcher as active. Return Control resumes Asha.

Warm transfer:

1. Human-transfer intent starts transfer and stores a spoken summary.
2. Twilio places a human-agent call with inline TwiML that speaks the summary.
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
- If provider LLM calls fail, check `LLM_PROVIDER`, the matching API key, billing status, and model access.
