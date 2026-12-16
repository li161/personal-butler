# Personal Butler

A local-first desktop companion for running your own small AI team.

## Run as a desktop app (Windows / macOS)

Prerequisites:
- Python 3.11+
- Node.js LTS (includes npm)

Windows: double-click `start.bat`.

macOS: from Terminal run:

```bash
chmod +x start.command
./start.command
```

The first launch creates a Python virtual environment, installs dependencies, builds the frontend, and opens the desktop window. Later launches reuse the installed dependencies and rebuild the frontend before opening the app.

The local API binds to `127.0.0.1:8765`; it is not exposed to your LAN or the public internet. SQLite data is stored in `backend/butler.db`. Your Agent definitions and conversation history remain on this computer.

## Current capability boundary

- Desktop window: pywebview shell around the local web UI.
- Agent management: create, edit (enable/disable), and delete Agents.
- Conversation: messages persist in local SQLite.
- Runtime: Mock Runtime by default. The DSH adapter is not yet implemented; do not set `BUTLER_RUNTIME=dsh` expecting real model execution.
- Local Markdown API: disabled until `BUTLER_DOCUMENTS_API_TOKEN` is configured.
- Voice, screen perception, computer control, task timeline and durable task recovery are not implemented yet.

## Development mode

Backend:

```bash
cd backend
python -m venv .venv
# activate the environment, then:
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Frontend (another terminal):

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Set `VITE_API_URL=http://localhost:8000` only if the backend uses a different address.

## Local Markdown documents

Set `BUTLER_DOCUMENTS_DIR` to the directory containing your notes and `BUTLER_DOCUMENTS_API_TOKEN` to a strong random token before starting the backend. Never expose this local API directly to the public internet.

## Architecture

- Frontend: React + TypeScript + Vite
- Backend: FastAPI + Pydantic
- Persistence: SQLite
- Desktop shell: pywebview
- Runtime boundary: Mock Runtime now; real DeepSeek Harness integration is pending API verification.
