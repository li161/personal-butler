import json
import sqlite3
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).resolve().parent.parent / "butler.db"

def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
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
        """)
        count = db.execute("SELECT COUNT(*) FROM agents").fetchone()[0]
        if count == 0:
            db.execute("INSERT INTO agents(id,name,role,instructions) VALUES(?,?,?,?)",
                       ("analyst", "分析 Agent", "analysis", "分析问题并给出结构化建议。"))
            db.execute("INSERT INTO agents(id,name,role,instructions) VALUES(?,?,?,?)",
                       ("researcher", "研究 Agent", "research", "从研究和信息整理角度提供帮助。"))

def rows(sql: str, params: tuple = ()) -> list[dict[str, Any]]:
    with connect() as db:
        return [dict(r) for r in db.execute(sql, params).fetchall()]

def execute(sql: str, params: tuple = ()):
    with connect() as db:
        cur = db.execute(sql, params)
        db.commit()
        return cur.lastrowid

def add_message(role: str, content: str, agent_id: str | None = None):
    return execute("INSERT INTO messages(role,agent_id,content) VALUES(?,?,?)",
                   (role, agent_id, content))
