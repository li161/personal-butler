from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4
import asyncio
import hmac
import os
import re

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import store
from .documents import LocalMarkdownProvider
from .memory import MemoryService
from .runtime import build_runtime

runtime = build_runtime()
documents = LocalMarkdownProvider.from_env()
memory = MemoryService()
FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


@asynccontextmanager
async def lifespan(app: FastAPI):
    store.init_db()
    yield


app = FastAPI(title="Personal Butler API", version="0.4.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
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
    agent_id: str | None = None


class TaskInput(BaseModel):
    content: str = Field(min_length=1, max_length=10000)
    agent_ids: list[str] = Field(default_factory=list, max_length=8)


class MemoryInput(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    content: str = Field(min_length=1, max_length=12000)
    category: str = Field(default="preference", pattern=r"^[a-zA-Z0-9_-]{1,64}$")
    scope: str = Field(default="global", pattern=r"^[a-zA-Z0-9_-]{1,64}$")
    agent_id: str | None = None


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
    return {"status": "ok", "runtime": os.getenv("BUTLER_RUNTIME", "mock")}


@app.get("/api/documents")
def list_documents(_auth: None = Depends(require_documents_access)):
    return {"provider": "local-markdown", "documents": documents.list_documents()}


@app.get("/api/documents/search")
def search_documents(q: str = Query(min_length=1, max_length=200),
                     limit: int = Query(default=20, ge=1, le=100),
                     _auth: None = Depends(require_documents_access)):
    try:
        return {"provider": "local-markdown", "results": documents.search_documents(q, limit)}
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.get("/api/documents/read")
def read_document(path: str = Query(min_length=1, max_length=240),
                  _auth: None = Depends(require_documents_access)):
    try:
        return documents.read_document(path)
    except FileNotFoundError as exc:
        raise HTTPException(404, "Document not found") from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/api/documents", status_code=201)
def create_document(data: DocumentCreateInput,
                    _auth: None = Depends(require_documents_access)):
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
    if agent_id == "butler":
        raise HTTPException(400, "The default Personal Butler cannot be deleted")
    if not store.rows("SELECT id FROM agents WHERE id=?", (agent_id,)):
        raise HTTPException(404, "Agent not found")
    store.execute("DELETE FROM agents WHERE id=?", (agent_id,))
    return {"deleted": True}


@app.get("/api/messages")
def list_messages():
    return store.rows("SELECT * FROM messages ORDER BY id ASC LIMIT 300")


@app.get("/api/memories")
def list_memories(q: str | None = None, limit: int = Query(default=30, ge=1, le=100)):
    return memory.list(q, limit)


@app.post("/api/memories", status_code=201)
def create_memory(data: MemoryInput):
    if data.agent_id and not store.rows("SELECT id FROM agents WHERE id=?", (data.agent_id,)):
        raise HTTPException(404, "Agent not found")
    try:
        return memory.create(data.title, data.content, data.category, data.scope, data.agent_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.get("/api/tasks")
def list_tasks(limit: int = Query(default=50, ge=1, le=200)):
    tasks = store.rows("SELECT * FROM tasks ORDER BY created_at DESC LIMIT ?", (limit,))
    for task in tasks:
        task["runs"] = store.rows("SELECT * FROM runs WHERE task_id=? ORDER BY started_at", (task["id"],))
    return tasks


def route_agent(content: str, requested_id: str | None = None) -> dict:
    enabled = [a for a in list_agents() if a["enabled"]]
    if requested_id:
        match = next((a for a in enabled if a["id"] == requested_id), None)
        if not match:
            raise HTTPException(404, "Requested Agent is missing or disabled")
        return match

    # Explicit @AgentName routing. Without a mention, always enter through the Butler.
    mention = re.match(r"^@([^\s，,:：]+)\s*", content)
    if mention:
        name = mention.group(1).casefold()
        match = next((a for a in enabled if a["name"].casefold() == name or a["id"].casefold() == name), None)
        if match:
            return match
        raise HTTPException(404, f"Agent not found: {mention.group(1)}")
    butler = next((a for a in enabled if a["id"] == "butler"), None)
    if butler:
        return butler
    raise HTTPException(409, "Personal Butler is disabled; enable it or explicitly select an Agent")


async def execute_task(content: str, agents: list[dict]) -> dict:
    task_id = str(uuid4())
    title = content.strip().splitlines()[0][:100]
    store.create_task(task_id, title, content, agents[0]["id"])
    store.add_message("user", content)
    run_ids = {agent["id"]: str(uuid4()) for agent in agents}
    session_ids = {agent["id"]: str(uuid4()) for agent in agents}
    for agent in agents:
        store.create_run(run_ids[agent["id"]], task_id, session_ids[agent["id"]], agent["id"])

    async def run_one(agent):
        try:
            relevant = memory.relevant(content, agent["id"])
            prompt = (
                f"用户请求：{content}\n\n"
                "请先判断用户真正想完成的目标，再给出直接、可执行的帮助。"
                "除非用户明确要求，不要默认把任务变成编程工作。"
            )
            output = await runtime.run(agent=agent, prompt=prompt, memory=relevant)
            store.finish_run(run_ids[agent["id"]], "completed", output=output)
            store.add_message("agent", output, agent["id"])
            return {"agent_id": agent["id"], "agent_name": agent["name"],
                    "run_id": run_ids[agent["id"]], "session_id": session_ids[agent["id"]], "status": "completed", "content": output}
        except Exception as exc:
            store.finish_run(run_ids[agent["id"]], "failed", error=str(exc))
            return {"agent_id": agent["id"], "agent_name": agent["name"],
                    "run_id": run_ids[agent["id"]], "session_id": session_ids[agent["id"]], "status": "failed", "content": str(exc)}

    results = await asyncio.gather(*(run_one(agent) for agent in agents))
    successful = [item for item in results if item["status"] == "completed"]
    task_status = "completed" if len(successful) == len(results) else ("partial" if successful else "failed")
    store.finish_task(task_id, task_status, None if successful else "All runs failed")
    reply = (
        f"任务已完成：{len(successful)}/{len(results)} 个执行实例成功。"
        if successful else "任务执行失败，请检查 Runtime 配置和服务日志。"
    )
    store.add_message("butler", reply, "butler")
    return {"task_id": task_id, "reply": reply, "results": results}


@app.post("/api/chat")
async def chat(data: ChatInput):
    content = data.content.strip()
    if not content:
        raise HTTPException(400, "Message cannot be empty")
    agent = route_agent(content, data.agent_id)
    # Strip the explicit mention from the actual model prompt.
    clean_content = re.sub(r"^@[^\s，,:：]+\s*", "", content).strip() or content
    return await execute_task(clean_content, [agent])


@app.post("/api/tasks")
async def create_task(data: TaskInput):
    content = data.content.strip()
    if not content:
        raise HTTPException(400, "Task content cannot be empty")
    if data.agent_ids:
        if len(set(data.agent_ids)) != len(data.agent_ids):
            raise HTTPException(400, "agent_ids must be unique")
        agents = []
        for agent_id in data.agent_ids:
            agent = next((a for a in list_agents() if a["id"] == agent_id and a["enabled"]), None)
            if not agent:
                raise HTTPException(404, f"Agent missing or disabled: {agent_id}")
            agents.append(agent)
    else:
        agents = [route_agent(content)]
    return await execute_task(content, agents)


# Serve the production frontend from the same local process in desktop mode.
if FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
