# Personal Butler

A minimal, single-room multi-agent workspace. Users create their own agents; all agents collaborate in one shared room, coordinated by a Butler/Super Agent.

## MVP scope

- One unified chat room per user (single-user local demo for now).
- Create, edit, enable/disable and delete agents.
- The chat endpoint fans a request out to all enabled agents concurrently (simple MVP dispatch; intelligent Super Agent planning is not implemented yet).
- Agent replies and task events appear in the same conversation.
- Runtime adapter boundary: mock runtime works out of the box; DSH integration is an explicit pending adapter, not a fabricated implementation.
- Local Markdown document provider: list, search, read and create documents under a configured directory.
- Document creation never overwrites an existing file. Update/delete operations are intentionally not exposed.

## Stack

- Frontend: React + TypeScript + Vite
- Backend: FastAPI + Pydantic
- Persistence: SQLite (local MVP)
- Documents: local Markdown directory (default: `backend/data/documents`)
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

## Local Markdown documents

By default, Butler uses `backend/data/documents`. Override this with an absolute directory. Document endpoints are disabled unless an API token is configured:

```bash
export BUTLER_DOCUMENTS_DIR="$HOME/ButlerNotes"
export BUTLER_DOCUMENTS_API_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
uvicorn app.main:app --reload --port 8000
```

Send `Authorization: Bearer $BUTLER_DOCUMENTS_API_TOKEN` on document API requests. Never commit the token or expose the local service directly to the public internet.

API:
- `GET /api/documents` — list Markdown files.
- `GET /api/documents/search?q=keyword` — search titles and content.
- `GET /api/documents/read?path=folder/note.md` — read a document.
- `POST /api/documents` — create a new document with JSON `{"path":"folder/note.md","content":"# Note"}`.

Only relative `.md` paths are accepted. Path traversal and symlink paths are rejected; files are limited to 1 MB. Existing files cannot be overwritten. The provider protocol is the extension point for future Shimo/other document providers; no Shimo API integration is claimed yet.

**Important deployment boundary:** a Render-hosted API can only access the filesystem attached to its Render service, not your Mac/Windows notes directory. To use personal local notes, run the backend on the computer that owns the notes directory. A secure local-to-cloud connector is a separate future feature; do not expose the local API directly to the public internet.

## Runtime configuration

The demo uses `BUTLER_RUNTIME=mock` by default. Do not set it to DSH yet: `DshRuntime` is an integration seam and intentionally reports that the DSH adapter is not implemented until its real invocation/session/cancellation contract is verified.

## Current status

- Implemented: agent CRUD, local SQLite persistence for agents/messages, unified chat UI, concurrent fan-out to enabled agents in mock mode, local Markdown list/search/read/create API and provider protocol.
- Pending: frontend document browser/editor UI, LLM-based Super Agent planning/routing, persisted task/run state, real DSH invocation, authentication/multi-tenancy, durable task queue, sandboxing, memory learning/approval, secure remote access to a user's local documents, Shimo API integration, automated full-stack tests.
