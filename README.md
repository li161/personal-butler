# Personal Butler

A minimal, single-room multi-agent workspace. Users create their own agents; all agents collaborate in one shared room, coordinated by a Butler/Super Agent.

## MVP scope

- One unified chat room per user (single-user local demo for now).
- Create, edit, enable/disable and delete agents.
- The chat endpoint fans a request out to all enabled agents concurrently (simple MVP dispatch; intelligent Super Agent planning is not implemented yet).
- Agent replies and task events appear in the same conversation.
- Runtime adapter boundary: mock runtime works out of the box; DSH integration is an explicit pending adapter, not a fabricated implementation.

## Stack

- Frontend: React + TypeScript + Vite
- Backend: FastAPI + Pydantic
- Persistence: SQLite (local MVP)
- Runtime: adapter interface; mock runtime by default; DSH adapter pending verification against the actual DSH API.

## Run locally

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The frontend expects the API at http://localhost:8000.

## Runtime configuration

The demo uses `BUTLER_RUNTIME=mock` by default. Do not set it to DSH yet: `DshRuntime` is an integration seam and intentionally reports that the DSH adapter is not implemented until its real invocation/session/cancellation contract is verified.

## Current status

- Implemented: agent CRUD, local SQLite persistence for agents/messages, unified chat UI, concurrent fan-out to enabled agents in mock mode.
- Pending: LLM-based Super Agent planning/routing, persisted task/run state, real DSH invocation, authentication/multi-tenancy, durable task queue, sandboxing, memory learning/approval, automated integration tests.
