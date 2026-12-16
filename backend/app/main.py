from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4
import asyncio
import hmac
import os

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import store
from .documents import LocalMarkdownProvider
from .runtime import MockRuntime, DshRuntime

runtime = DshRuntime() if os.getenv("BUTLER_RUNTIME") == "dsh" else MockRuntime()
documents = LocalMarkdownProvider.from_env()
FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


@asynccontextmanager
async def lifespan(app: FastAPI):
    store.init_db()
    yield


app = FastAPI(title="Personal Butler API", version="0.3.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AgentInput(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    role: str = Field(default="general", max_length=60)
    instructions: str = ""
    model: str = "default"
    enabled: bool = True


class ChatInput(BaseModel):
    content: str = Field(min_length=1, max_length=10000)


class DocumentCreateInput(BaseModel):
    path: str = Field(min_length=1, max_length=240)
    content: str = Field(max_length=1_000_000)


def require_documents_access(authorization: str | None = Header(default=None)):
    token = os.getenv("BUTLER_DOCUMENTS_API_TOKEN")
    if not token:
        raise HTTPException(503, "Document API is disabled: configure BUTLER_DOCUMENTS_API_TOKEN")
    expected = f"Bearer {token}"
    if not authorization or not hmac.compare_digest(authorization, expected):
        raise HTTPException(401, "Invalid or missing document API token")


@app.get("/api/health")
def health():
    return {"status": "ok", "runtime": "dsh" if isinstance(runtime, DshRuntime) else "mock"}


@app.get("/api/documents")
def list_documents(_auth: None = Depends(require_documents_access)):
    return {"provider": "local-markdown", "documents": documents.list_documents()}


@app.get("/api/documents/search")
def search_documents(
    q: str = Query(min_length=1, max_length=200),
    limit: int = Query(default=20, ge=1, le=100),
    _auth: None = Depends(require_documents_access),
):
    try:
        return {"provider": "local-markdown", "results": documents.search_documents(q, limit)}
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.get("/api/documents/read")
def read_document(
    path: str = Query(min_length=1, max_length=240),
    _auth: None = Depends(require_documents_access),
):
    try:
        return documents.read_document(path)
    except FileNotFoundError as exc:
        raise HTTPException(404, "Document not found") from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/api/documents", status_code=201)
def create_document(
    data: DocumentCreateInput,
    _auth: None = Depends(require_documents_access),
):
    try:
        return documents.create_document(data.path, data.content)
    except FileExistsError as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.get("/api/agents")
def list_agents():
    return store.rows("SELECT * FROM agents ORDER BY created_at, name")


@app.post("/api/agents")
def create_agent(data: AgentInput):
    agent_id = str(uuid4())
    store.execute(
        "INSERT INTO agents(id,name,role,instructions,model,enabled) VALUES(?,?,?,?,?,?)",
        (agent_id, data.name, data.role, data.instructions, data.model, int(data.enabled)),
    )
    return next(a for a in list_agents() if a["id"] == agent_id)


@app.patch("/api/agents/{agent_id}")
def update_agent(agent_id: str, data: AgentInput):
    if not store.rows("SELECT id FROM agents WHERE id=?", (agent_id,)):
        raise HTTPException(404, "Agent not found")
    store.execute(
        "UPDATE agents SET name=?,role=?,instructions=?,model=?,enabled=? WHERE id=?",
        (data.name, data.role, data.instructions, data.model, int(data.enabled), agent_id),
    )
    return next(a for a in list_agents() if a["id"] == agent_id)


@app.delete("/api/agents/{agent_id}")
def delete_agent(agent_id: str):
    if not store.rows("SELECT id FROM agents WHERE id=?", (agent_id,)):
        raise HTTPException(404, "Agent not found")
    store.execute("DELETE FROM agents WHERE id=?", (agent_id,))
    return {"deleted": True}


@app.get("/api/messages")
def list_messages():
    return store.rows("SELECT * FROM messages ORDER BY id ASC LIMIT 300")


@app.post("/api/chat")
async def chat(data: ChatInput):
    content = data.content.strip()
    if not content:
        raise HTTPException(400, "Message cannot be empty")
    store.add_message("user", content)
    agents = [agent for agent in list_agents() if agent["enabled"]]
    if not agents:
        reply = "当前没有启用的 Agent。请先在 Agent 管理中启用至少一个。"
        store.add_message("butler", reply)
        return {"reply": reply, "results": []}

    async def run_one(agent):
        prompt = f"角色：{agent['role']}\n指令：{agent['instructions']}\n用户任务：{content}"
        try:
            result = await runtime.run(agent=agent, prompt=prompt)
            return {
                "agent_id": agent["id"],
                "agent_name": agent["name"],
                "status": "completed",
                "content": result,
            }
        except Exception as exc:
            return {
                "agent_id": agent["id"],
                "agent_name": agent["name"],
                "status": "failed",
                "content": str(exc),
            }

    results = await asyncio.gather(*(run_one(agent) for agent in agents))
    for item in results:
        role = "agent" if item["status"] == "completed" else "system"
        store.add_message(role, item["content"], item["agent_id"])
    successful = [item for item in results if item["status"] == "completed"]
    reply = (
        f"已调度 {len(agents)} 个 Agent 并行执行，{len(successful)} 个成功。"
        if successful
        else "本次没有 Agent 成功完成任务，请检查 Runtime 配置。"
    )
    store.add_message("butler", reply)
    return {"reply": reply, "results": results}


# Serve the production frontend from the same local process in desktop mode.
# Keep this mount last so it never shadows /api routes.
if FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
