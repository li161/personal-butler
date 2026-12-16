"""Safe, local-first Markdown document provider.

Only Markdown files under BUTLER_DOCUMENTS_DIR are exposed. This module deliberately
supports create/read/search/list only; overwrite and delete are not exposed to agents.
"""
from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Protocol


MAX_DOCUMENT_BYTES = 1_000_000


class DocumentProvider(Protocol):
    def list_documents(self) -> list[dict]: ...
    def search_documents(self, query: str, limit: int = 20) -> list[dict]: ...
    def read_document(self, path: str) -> dict: ...
    def create_document(self, path: str, content: str) -> dict: ...


@dataclass
class LocalMarkdownProvider:
    """A filesystem provider constrained to one configured root directory."""

    root: Path

    @classmethod
    def from_env(cls) -> "LocalMarkdownProvider":
        configured = os.getenv("BUTLER_DOCUMENTS_DIR", "./data/documents")
        root = Path(configured).expanduser()
        if not root.is_absolute():
            root = Path(__file__).resolve().parent.parent / root
        root.mkdir(parents=True, exist_ok=True)
        return cls(root=root.resolve())

    def _parts(self, relative_path: str) -> tuple[str, ...]:
        if not relative_path or "\x00" in relative_path or "\\" in relative_path:
            raise ValueError("Invalid document path")
        pure = PurePosixPath(relative_path)
        if pure.is_absolute() or any(part in ("", ".", "..") for part in pure.parts):
            raise ValueError("Document path must be relative and cannot contain '..'")
        if pure.suffix.lower() != ".md":
            raise ValueError("Only .md documents are supported")
        return pure.parts

    def _target(self, relative_path: str, *, create_parents: bool = False) -> Path:
        parts = self._parts(relative_path)
        current = self.root
        for part in parts[:-1]:
            current = current / part
            if current.is_symlink():
                raise ValueError("Symlinks are not allowed in document paths")
            if not current.exists() and create_parents:
                current.mkdir()
            if current.exists() and not current.is_dir():
                raise ValueError("A parent path is not a directory")
        target = current / parts[-1]
        if target.is_symlink():
            raise ValueError("Symlinks are not allowed in document paths")
        # Resolve the parent (not the leaf, which may not exist) and enforce containment.
        parent = current.resolve()
        if parent != self.root and self.root not in parent.parents:
            raise ValueError("Document path escapes the configured root")
        return target

    def list_documents(self) -> list[dict]:
        items = []
        for path in self.root.rglob("*.md"):
            if path.is_symlink() or any(parent.is_symlink() for parent in path.parents if parent != self.root.parent):
                continue
            try:
                resolved = path.resolve()
                if self.root not in resolved.parents or not resolved.is_file():
                    continue
                stat = resolved.stat()
                items.append({
                    "path": resolved.relative_to(self.root).as_posix(),
                    "title": path.stem,
                    "size_bytes": stat.st_size,
                    "updated_at": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
                })
            except OSError:
                continue
        return sorted(items, key=lambda item: item["path"].lower())

    def search_documents(self, query: str, limit: int = 20) -> list[dict]:
        needle = query.strip().casefold()
        if not needle:
            raise ValueError("Search query cannot be empty")
        if len(needle) > 200:
            raise ValueError("Search query is too long")
        matches = []
        for item in self.list_documents():
            if len(matches) >= max(1, min(limit, 100)):
                break
            path = self.root / item["path"]
            try:
                if path.stat().st_size > MAX_DOCUMENT_BYTES:
                    continue
                content = path.read_text(encoding="utf-8")
            except (OSError, UnicodeError):
                continue
            if needle in item["title"].casefold() or needle in content.casefold():
                excerpt_source = content
                index = content.casefold().find(needle)
                excerpt = content[max(0, index - 80): index + 240].replace("\n", " ") if index >= 0 else ""
                matches.append({**item, "excerpt": excerpt})
        return matches

    def read_document(self, path: str) -> dict:
        target = self._target(path)
        if not target.is_file():
            raise FileNotFoundError("Document not found")
        size = target.stat().st_size
        if size > MAX_DOCUMENT_BYTES:
            raise ValueError("Document exceeds the 1 MB read limit")
        return {"path": path, "content": target.read_text(encoding="utf-8")}

    def create_document(self, path: str, content: str) -> dict:
        if len(content.encode("utf-8")) > MAX_DOCUMENT_BYTES:
            raise ValueError("Document exceeds the 1 MB write limit")
        target = self._target(path, create_parents=True)
        target.parent.mkdir(parents=True, exist_ok=True)
        # Create a temporary file in the same directory, then hard-link it into place.
        # os.link fails if the destination already exists, preventing accidental overwrite.
        temp_name = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=target.parent, prefix=".butler-", suffix=".tmp",
                delete=False
            ) as handle:
                temp_name = handle.name
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            os.link(temp_name, target)
        except FileExistsError:
            raise FileExistsError("Document already exists; overwrite is not permitted")
        finally:
            if temp_name and os.path.exists(temp_name):
                os.unlink(temp_name)
        return self.read_document(path)
