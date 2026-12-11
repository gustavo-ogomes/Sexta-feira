"""Memória persistente em SQLite (WAL) + FTS5.

- conversations/messages: histórico de conversas.
- memories: fatos e preferências que o usuário autorizou guardar (visíveis e apagáveis na UI).
- audit_log: registro de operações de ferramentas.
- kv: pequenos estados persistentes (ex.: última interação).

Acesso síncrono protegido por lock; as chamadas são rápidas e podem ser feitas do loop asyncio
ou via `asyncio.to_thread` para operações grandes.
"""
from __future__ import annotations

import json
import re
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at REAL NOT NULL,
    title TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    meta TEXT DEFAULT '{}',
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_conv ON messages(conversation_id, id);
CREATE TABLE IF NOT EXISTS memories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL DEFAULT 'fact',
    content TEXT NOT NULL,
    source TEXT DEFAULT 'user',
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(content, kind, content='memories', content_rowid='id',
    tokenize='unicode61 remove_diacritics 2');
CREATE TRIGGER IF NOT EXISTS memories_ai AFTER INSERT ON memories BEGIN
  INSERT INTO memories_fts(rowid, content, kind) VALUES (new.id, new.content, new.kind);
END;
CREATE TRIGGER IF NOT EXISTS memories_ad AFTER DELETE ON memories BEGIN
  INSERT INTO memories_fts(memories_fts, rowid, content, kind) VALUES('delete', old.id, old.content, old.kind);
END;
CREATE TRIGGER IF NOT EXISTS memories_au AFTER UPDATE ON memories BEGIN
  INSERT INTO memories_fts(memories_fts, rowid, content, kind) VALUES('delete', old.id, old.content, old.kind);
  INSERT INTO memories_fts(rowid, content, kind) VALUES (new.id, new.content, new.kind);
END;
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL,
    tool TEXT NOT NULL,
    risk TEXT NOT NULL,
    args TEXT NOT NULL,
    decision TEXT NOT NULL,
    result TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS kv (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

# Padrões que nunca devem ser memorizados (credenciais, cartões, documentos).
_SENSITIVE = [
    re.compile(r"\b(senha|password|passwd|pin|token|api[_ -]?key|chave de api|cvv|c[oó]digo de seguran[cç]a)\b", re.I),
    re.compile(r"\b(?:\d[ -]?){13,19}\b"),                       # cartões
    re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b"),               # CPF
    re.compile(r"(sk-[A-Za-z0-9]{16,}|gsk_[A-Za-z0-9]{16,}|AIza[0-9A-Za-z_\-]{20,})"),
]


class SensitiveDataError(ValueError):
    pass


def looks_sensitive(text: str) -> bool:
    return any(p.search(text) for p in _SENSITIVE)


def _fts_query(text: str) -> str:
    words = re.findall(r"\w{3,}", text.lower())
    stop = {"que", "para", "com", "uma", "por", "dos", "das", "nos", "nas", "meu", "minha", "você", "voce",
            "qual", "quais", "como", "isso", "esse", "essa", "sobre", "tem", "ser", "foi", "the", "and"}
    words = [w for w in words if w not in stop][:12]
    return " OR ".join(f'"{w}"*' for w in words)


class MemoryStore:
    def __init__(self, db_path: Path | str) -> None:
        self.path = Path(db_path)
        if str(db_path) != ":memory:":
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._db = sqlite3.connect(str(db_path), check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        with self._lock:
            self._db.execute("PRAGMA journal_mode=WAL")
            self._db.execute("PRAGMA foreign_keys=ON")
            self._db.executescript(SCHEMA)
            self._db.commit()

    # ------------------------------------------------------------------ util
    def _exec(self, sql: str, params: tuple | dict = ()) -> sqlite3.Cursor:
        with self._lock:
            cur = self._db.execute(sql, params)
            self._db.commit()
            return cur

    def _all(self, sql: str, params: tuple | dict = ()) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(r) for r in self._db.execute(sql, params).fetchall()]

    def close(self) -> None:
        with self._lock:
            self._db.close()

    # --------------------------------------------------------- conversations
    def new_conversation(self, title: str = "") -> int:
        return int(self._exec("INSERT INTO conversations(started_at, title) VALUES (?, ?)",
                              (time.time(), title)).lastrowid)

    def add_message(self, conversation_id: int, role: str, content: str, meta: dict | None = None) -> int:
        return int(self._exec(
            "INSERT INTO messages(conversation_id, role, content, meta, created_at) VALUES (?,?,?,?,?)",
            (conversation_id, role, content, json.dumps(meta or {}, ensure_ascii=False), time.time())).lastrowid)

    def recent_messages(self, conversation_id: int, limit: int = 16) -> list[dict[str, Any]]:
        rows = self._all("SELECT role, content, created_at FROM messages WHERE conversation_id=? "
                         "ORDER BY id DESC LIMIT ?", (conversation_id, limit))
        return list(reversed(rows))

    def search_messages(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        like = f"%{query}%"
        return self._all("SELECT conversation_id, role, content, created_at FROM messages WHERE content LIKE ? "
                         "ORDER BY id DESC LIMIT ?", (like, limit))

    def list_conversations(self, limit: int = 30) -> list[dict[str, Any]]:
        return self._all(
            "SELECT c.id, c.started_at, c.title, COUNT(m.id) AS messages FROM conversations c "
            "LEFT JOIN messages m ON m.conversation_id=c.id GROUP BY c.id ORDER BY c.id DESC LIMIT ?", (limit,))

    def conversation_preview(self, limit: int = 15) -> list[dict[str, Any]]:
        """Conversas não vazias com a primeira fala do usuário como título."""
        return self._all(
            "SELECT c.id, c.started_at, COUNT(m.id) AS messages, "
            "(SELECT content FROM messages WHERE conversation_id=c.id AND role='user' ORDER BY id LIMIT 1) AS first "
            "FROM conversations c JOIN messages m ON m.conversation_id=c.id GROUP BY c.id ORDER BY c.id DESC LIMIT ?",
            (limit,))

    def delete_conversation(self, conversation_id: int) -> None:
        self._exec("DELETE FROM messages WHERE conversation_id=?", (conversation_id,))
        self._exec("DELETE FROM conversations WHERE id=?", (conversation_id,))

    def clear_history(self) -> None:
        self._exec("DELETE FROM messages")
        self._exec("DELETE FROM conversations")

    # -------------------------------------------------------------- memories
    def add_memory(self, content: str, kind: str = "fact", source: str = "user") -> int:
        content = content.strip()
        if not content:
            raise ValueError("Memória vazia.")
        if looks_sensitive(content):
            raise SensitiveDataError("Conteúdo parece conter dado sensível (senha, token, cartão ou documento).")
        dup = self._all("SELECT id FROM memories WHERE lower(content)=lower(?)", (content,))
        if dup:
            self._exec("UPDATE memories SET updated_at=? WHERE id=?", (time.time(), dup[0]["id"]))
            return int(dup[0]["id"])
        now = time.time()
        return int(self._exec("INSERT INTO memories(kind, content, source, created_at, updated_at) "
                              "VALUES (?,?,?,?,?)", (kind, content, source, now, now)).lastrowid)

    def list_memories(self, kind: str | None = None) -> list[dict[str, Any]]:
        if kind:
            return self._all("SELECT * FROM memories WHERE kind=? ORDER BY updated_at DESC", (kind,))
        return self._all("SELECT * FROM memories ORDER BY updated_at DESC")

    def delete_memory(self, memory_id: int) -> bool:
        return self._exec("DELETE FROM memories WHERE id=?", (memory_id,)).rowcount > 0

    def clear_memories(self) -> int:
        return self._exec("DELETE FROM memories").rowcount

    def search_memories(self, text: str, limit: int = 6) -> list[dict[str, Any]]:
        q = _fts_query(text)
        if not q:
            return []
        try:
            return self._all(
                "SELECT m.*, bm25(memories_fts) AS score FROM memories_fts JOIN memories m ON m.id=memories_fts.rowid "
                "WHERE memories_fts MATCH ? ORDER BY score LIMIT ?", (q, limit))
        except sqlite3.OperationalError:
            return []

    # ----------------------------------------------------------------- audit
    def audit(self, tool: str, risk: str, args: dict, decision: str, result: str = "") -> None:
        self._exec("INSERT INTO audit_log(ts, tool, risk, args, decision, result) VALUES (?,?,?,?,?,?)",
                   (time.time(), tool, risk, json.dumps(args, ensure_ascii=False, default=str)[:4000],
                    decision, result[:2000]))

    def audit_entries(self, limit: int = 50) -> list[dict[str, Any]]:
        return self._all("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,))

    # -------------------------------------------------------------------- kv
    def kv_get(self, key: str, default: Any = None) -> Any:
        rows = self._all("SELECT value FROM kv WHERE key=?", (key,))
        return json.loads(rows[0]["value"]) if rows else default

    def kv_set(self, key: str, value: Any) -> None:
        self._exec("INSERT INTO kv(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                   (key, json.dumps(value, ensure_ascii=False)))
