"""Personal memory: SQLite index + local Markdown source of truth."""
from pathlib import Path
from uuid import uuid4
import os
import re

from . import store


class MemoryService:
    def __init__(self):
        configured = Path(os.getenv("BUTLER_MEMORY_DIR", "./data/memory")).expanduser()
        if not configured.is_absolute():
            configured = Path(__file__).resolve().parent.parent / configured
        self.root = configured.resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _safe_path(self, scope: str, category: str, memory_id: str) -> Path:
        for value in (scope, category, memory_id):
            if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", value):
                raise ValueError("Invalid memory path component")
        target = (self.root / scope / category / f"{memory_id}.md").resolve()
        if self.root not in target.parents:
            raise ValueError("Memory path escapes configured root")
        return target

    def create(self, title: str, content: str, category: str = "preference",
               scope: str = "global", agent_id: str | None = None,
               source: str = "user") -> dict:
        title, content = title.strip(), content.strip()
        if not title or not content:
            raise ValueError("Title and content are required")
        if len(title) > 160 or len(content) > 12000:
            raise ValueError("Memory is too long")
        memory_id = str(uuid4())
        path = self._safe_path(scope, category, memory_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        markdown = f"---\nid: {memory_id}\nscope: {scope}\ncategory: {category}\n---\n\n# {title}\n\n{content}\n"
        # Exclusive creation prevents overwriting an existing memory file.
        with path.open("x", encoding="utf-8") as handle:
            handle.write(markdown)
        try:
            store.execute(
                """INSERT INTO memory_items(id,scope,agent_id,category,title,content,source)
                   VALUES(?,?,?,?,?,?,?)""",
                (memory_id, scope, agent_id, category, title, content, source),
            )
        except Exception:
            path.unlink(missing_ok=True)
            raise
        return {"id": memory_id, "scope": scope, "agent_id": agent_id,
                "category": category, "title": title, "content": content,
                "source": source}

    def list(self, query: str | None = None, limit: int = 30) -> list[dict]:
        if query:
            needle = f"%{query.strip()}%"
            return store.rows(
                """SELECT * FROM memory_items WHERE title LIKE ? OR content LIKE ?
                   ORDER BY updated_at DESC LIMIT ?""", (needle, needle, limit)
            )
        return store.rows(
            "SELECT * FROM memory_items ORDER BY updated_at DESC LIMIT ?", (limit,)
        )

    def relevant(self, query: str, agent_id: str | None = None) -> list[dict]:
        # Simple local lexical retrieval for MVP; replaceable by hybrid/vector retrieval.
        tokens = set(re.findall(r"[a-z0-9_]{2,}", query.lower()))
        for run in re.findall(r"[\u4e00-\u9fff]+", query):
            tokens.update(run[i:i + 2] for i in range(len(run) - 1))
        items = store.rows(
            """SELECT * FROM memory_items WHERE scope='global' OR agent_id=?
               ORDER BY updated_at DESC LIMIT 100""", (agent_id,)
        )
        scored = []
        for item in items:
            text = (item["title"] + " " + item["content"]).lower()
            score = sum(1 for token in tokens if token in text)
            if score:
                scored.append((score, item))
        scored.sort(key=lambda pair: (pair[0], pair[1]["updated_at"]), reverse=True)
        return [item for _, item in scored[:8]]
