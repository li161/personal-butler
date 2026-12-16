from contextlib import asynccontextmanager
from uuid import uuid4
import asyncio
import os

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from . import store
from .runtime import MockRuntime, DshRuntime

runtime = DshRuntime() if os.getenv("BUTLER_RUNTIME") == "dsh" else MockRuntime()

@asynccontextmanager
async def lifespan(app: FastAPI):
    store.init_db()
    yield

app = FastAPI(title="Personal Butler API", version="0.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"],
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

class AgentInput(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    role: str = Field(default="general", max_length=60)
    instructions: str = ""
    model: str = "default"
    enabled: bool = True

class ChatInput(BaseModel):
    content: str = Field(min_length=1, max_length=10000)

@app.get("/api/health")
def health():
    return {"status": "ok", "runtime": "dsh" if isinstance(runtime, DshRuntime) else "mock"}

@app.get("/api/agents")
def list_agents():
    return store.rows("SELECT * FROM agents ORDER BY created_at, name")

@app.post("/api/agents")
def create_agent(data: AgentInput):
    agent_id = str(uuid4())
    store.execute("INSERT INTO agents(id,name,role,instructions,model,enabled) VALUES(?,?,?,?,?,?)",
                  (agent_id, data.name, data.role, data.instructions, data.model, int(data.enabled)))
    return next(a for a in list_agents() if a["id"] == agent_id)

@app.patch("/api/agents/{agent_id}")
def update_agent(agent_id: str, data: AgentInput):
    if not store.rows("SELECT id FROM agents WHERE id=?", (agent_id,)):
        raise HTTPException(404, "Agent not found")
    store.execute("UPDATE agents SET name=?,role=?,instructions=?,model=?,enabled=? WHERE id=?",
                  (data.name, data.role, data.instructions, data.model, int(data.enabled), agent_id))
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
    agents = [a for a in list_agents() if a["enabled"]]
    if not agents:
        reply = "当前没有启用的 Agent。请先在 Agent 管理中启用至少一个。"
        store.add_message("butler", reply)
        return {"reply": reply, "results": []}

    async def run_one(agent):
        prompt = f"角色：{agent['role']}\n指令：{agent['instructions']}\n用户任务：{content}"
        try:
            result = await runtime.run(agent=agent, prompt=prompt)
            return {"agent_id": agent["id"], "agent_name": agent["name"],
                    "status": "completed", "content": result}
        except Exception as exc:
            return {"agent_id": agent["id"], "agent_name": agent["name"],
                    "status": "failed", "content": str(exc)}

    results = await asyncio.gather(*(run_one(a) for a in agents))
    for item in results:
        store.add_message("agent" if item["status"] == "completed" else "system",
                          item["content"], item["agent_id"])
    successful = [r for r in results if r["status"] == "completed"]
    reply = (f"已调度 {len(agents)} 个 Agent 并行执行，{len(successful)} 个成功。"
             if successful else "本次没有 Agent 成功完成任务，请检查 Runtime 配置。")
    store.add_message("butler", reply)
    return {"reply": reply, "results": results}
