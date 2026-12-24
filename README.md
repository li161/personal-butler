# Personal Butler

A local-first Personal Agent desktop app. DeepSeek-compatible model execution, personal memory, and task/run tracking are included as an incremental foundation.

## Run (Windows / macOS)

Prerequisites: Python 3.11+ and Node.js LTS.

- Windows: double-click `start.bat`.
- macOS: `chmod +x start.command && ./start.command`.

The local API binds to `127.0.0.1:8765`. SQLite data is stored in `backend/butler.db`; Markdown memories are stored in `backend/data/memory` by default.

## Configure a real model

Set these environment variables before launching:

```bash
export BUTLER_RUNTIME=deepseek
export DEEPSEEK_API_KEY=your_api_key
export DEEPSEEK_MODEL=deepseek-chat
# Optional:
export DEEPSEEK_BASE_URL=https://api.deepseek.com
```

Without these settings the app uses Mock Runtime and clearly labels its response as a demo. `BUTLER_RUNTIME=dsh` is intentionally not enabled yet: the native DSH adapter requires verification against the exact installed DeepSeek Harness version and its supported session, streaming, cancellation and tool APIs.

## Current capabilities

- Personal Butler default identity; normal messages route to it rather than broadcasting to every Agent.
- Explicit `@AgentName` routing and optional multi-Agent task execution via `POST /api/tasks`.
- Separate durable Task and Run records with statuses and outputs.
- Global and per-Agent personal memory, indexed in SQLite and stored as Markdown.
- Simple lexical memory retrieval injected into model context.
- DeepSeek / OpenAI-compatible chat completion adapter.
- Existing Agent CRUD and safe local Markdown document API.

## API

- `GET /api/health`
- `GET/POST /api/agents`, `PATCH/DELETE /api/agents/{id}`
- `POST /api/chat` with `{ "content": "..." }`; optionally pass `agent_id`.
- `POST /api/tasks` with `{ "content": "...", "agent_ids": ["..."] }` to fan out one task to selected Agents.
- `GET /api/tasks` for task and run history.
- `GET/POST /api/memories` for personal memory.
- `GET/POST /api/documents` (requires `BUTLER_DOCUMENTS_API_TOKEN`).

## Development

Backend:
```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Frontend:
```bash
cd frontend
npm install
npm run dev
```

Tests:
```bash
cd backend
python -m unittest discover -s tests -v
```

## Not implemented yet

- Native DeepSeek Harness runtime integration (API compatibility must be verified first).
- Tool/plugin execution and user-granted external account connections.
- Streaming, cancellation and durable recovery of in-flight runs after process restart.
- Scheduler, proactive notifications, voice, screen perception and computer control.
- Vector/semantic memory retrieval and user-confirmed memory candidate workflow.
