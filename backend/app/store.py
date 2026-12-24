import sqlite3
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).resolve().parent.parent / "butler.db"


def connect():
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS agents (
          id TEXT PRIMARY KEY, name TEXT NOT NULL, role TEXT NOT NULL,
          instructions TEXT NOT NULL DEFAULT '', model TEXT NOT NULL DEFAULT 'default',
          enabled INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS messages (
          id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT NOT NULL,
          agent_id TEXT, content TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS memory_items (
          id TEXT PRIMARY KEY, scope TEXT NOT NULL DEFAULT 'global',
          agent_id TEXT, category TEXT NOT NULL, title TEXT NOT NULL,
          content TEXT NOT NULL, source TEXT NOT NULL DEFAULT 'user',
          created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
          updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_memory_scope_category
          ON memory_items(scope, category, updated_at);
        CREATE TABLE IF NOT EXISTS tasks (
          id TEXT PRIMARY KEY, title TEXT NOT NULL, input TEXT NOT NULL,
          status TEXT NOT NULL DEFAULT 'pending', routed_agent_id TEXT,
          created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
          updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
          error TEXT
        );
        CREATE TABLE IF NOT EXISTS runs (
          id TEXT PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
          session_id TEXT NOT NULL DEFAULT '', agent_id TEXT, status TEXT NOT NULL DEFAULT 'pending',
          started_at TEXT, finished_at TEXT, output TEXT, error TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_runs_task ON runs(task_id);
        """)
        run_columns = {row[1] for row in db.execute("PRAGMA table_info(runs)").fetchall()}
        if "session_id" not in run_columns:
            db.execute("ALTER TABLE runs ADD COLUMN session_id TEXT NOT NULL DEFAULT ''")
        # Preserve existing installations and add a personal-assistant default.
        db.execute(
            """INSERT OR IGNORE INTO agents(id,name,role,instructions,model,enabled)
               VALUES(?,?,?,?,?,1)""",
            ("butler", "个人管家", "super", 
             "你是用户的个人助手。优先理解用户目标，帮助处理学习、工作、生活和个人事务。"
             "不要默认把所有请求理解为编程任务；需要时才调用专业 Agent。", "default"),
        )
        count = db.execute("SELECT COUNT(*) FROM agents").fetchone()[0]
        if count == 1:
            db.execute(
                "INSERT OR IGNORE INTO agents(id,name,role,instructions) VALUES(?,?,?,?)",
                ("researcher", "研究助手", "research", "负责资料研究、比较和结构化总结。"),
            )


def rows(sql: str, params: tuple = ()) -> list[dict[str, Any]]:
    with connect() as db:
        return [dict(r) for r in db.execute(sql, params).fetchall()]


def execute(sql: str, params: tuple = ()):
    with connect() as db:
        cur = db.execute(sql, params)
        db.commit()
        return cur.lastrowid


def add_message(role: str, content: str, agent_id: str | None = None):
    return execute(
        "INSERT INTO messages(role,agent_id,content) VALUES(?,?,?)",
        (role, agent_id, content),
    )


def create_task(task_id: str, title: str, content: str, agent_id: str):
    with connect() as db:
        db.execute(
            "INSERT INTO tasks(id,title,input,status,routed_agent_id) VALUES(?,?,?,'running',?)",
            (task_id, title, content, agent_id),
        )


def finish_task(task_id: str, status: str, error: str | None = None):
    execute(
        "UPDATE tasks SET status=?,error=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
        (status, error, task_id),
    )


def create_run(run_id: str, task_id: str, session_id: str, agent_id: str):
    execute(
        "INSERT INTO runs(id,task_id,session_id,agent_id,status,started_at) VALUES(?,?,?,?, 'running',CURRENT_TIMESTAMP)",
        (run_id, task_id, session_id, agent_id),
    )


def finish_run(run_id: str, status: str, output: str | None = None, error: str | None = None):
    execute(
        """UPDATE runs SET status=?,output=?,error=?,finished_at=CURRENT_TIMESTAMP
           WHERE id=?""",
        (status, output, error, run_id),
    )
