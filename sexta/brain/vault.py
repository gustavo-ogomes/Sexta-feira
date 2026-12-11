"""Cérebro em Markdown compatível com Obsidian.

Dois cofres:
- **Cérebro da Sexta** (`[obsidian] brain_path`, padrão `data/cerebro`): pasta do próprio aplicativo, onde ela grava
  habilidades, mapa e diário. Pode ser aberta no Obsidian ("Abrir pasta como cofre") para ver o grafo.
- **Cofre do usuário** (`[obsidian] vault_path`, opcional): SOMENTE LEITURA. A Sexta pesquisa e lê, nunca altera.

Índice derivado em SQLite/FTS5 (`data/vault_index.db`), reconstruível a qualquer momento; não fica dentro dos cofres.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SKIP_DIRS = {".obsidian", ".trash", ".smart-env", ".git", "node_modules", ".sexta"}
MAX_NOTE_BYTES = 2 * 1024 * 1024
WIKILINK = re.compile(r"\[\[([^\]|#^]+)(?:[#^][^\]|]*)?(?:\|[^\]]*)?\]\]")
TAG = re.compile(r"(?<![\w/#])#([A-Za-zÀ-ÿ0-9_\-/]{2,40})")


# ------------------------------------------------------------------ frontmatter (subconjunto simples de YAML)
def parse_note(text: str) -> tuple[dict[str, Any], str]:
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end < 0:
        return {}, text
    head, body = text[3:end], text[end + 4:].lstrip("\n")
    fm: dict[str, Any] = {}
    key = None
    for line in head.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.startswith((" ", "\t", "-")) and key and line.strip().startswith("- "):
            fm.setdefault(key, [])
            if isinstance(fm[key], list):
                fm[key].append(_scalar(line.strip()[2:]))
            continue
        if ":" in line:
            key, _, val = line.partition(":")
            key, val = key.strip(), val.strip()
            if not val:
                fm[key] = []
            elif val.startswith("[") and val.endswith("]"):
                fm[key] = [_scalar(v) for v in val[1:-1].split(",") if v.strip()]
            else:
                fm[key] = _scalar(val)
    return fm, body


def _scalar(v: str) -> Any:
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    if v in ("true", "false"):
        return v == "true"
    if re.fullmatch(r"-?\d+", v):
        return int(v)
    return v


def dump_frontmatter(fm: dict[str, Any]) -> str:
    out = ["---"]
    for k, v in fm.items():
        if isinstance(v, list):
            out.append(f"{k}:")
            out += [f"  - {_q(x)}" for x in v]
        elif isinstance(v, bool):
            out.append(f"{k}: {'true' if v else 'false'}")
        else:
            out.append(f"{k}: {_q(v)}")
    out.append("---")
    return "\n".join(out) + "\n"


def _q(v: Any) -> str:
    s = str(v).replace("\n", " ")
    return json.dumps(s, ensure_ascii=False) if re.search(r"[:#\[\]{},&*!|>'\"%@`]", s) or s != s.strip() else s


def chunks_by_heading(body: str, max_chars: int = 1500) -> list[tuple[str, str]]:
    parts: list[tuple[str, str]] = []
    heading, buf = "", []
    for line in body.splitlines():
        m = re.match(r"^(#{1,4})\s+(.*)", line)
        if m:
            if "".join(buf).strip():
                parts.append((heading, "\n".join(buf)))
            heading, buf = m.group(2).strip(), []
        else:
            buf.append(line)
    if "".join(buf).strip():
        parts.append((heading, "\n".join(buf)))
    out = []
    for h, txt in parts:
        for i in range(0, len(txt), max_chars):
            out.append((h, txt[i:i + max_chars]))
    return out


@dataclass
class NoteMeta:
    path: str
    root: str            # "brain" | "vault"
    title: str
    kind: str            # skill | map | diary | note
    tags: list[str] = field(default_factory=list)
    links: list[str] = field(default_factory=list)
    fm: dict[str, Any] = field(default_factory=dict)


class Vault:
    def __init__(self, brain_dir: Path, user_vault: Path | None, index_path: Path, exclude: list[str] | None = None):
        self.brain = brain_dir
        self.user_vault = user_vault if user_vault and str(user_vault) not in ("", ".") else None
        self.exclude = {e.strip("/\\").lower() for e in (exclude or [])}
        self.brain.mkdir(parents=True, exist_ok=True)
        index_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.db = sqlite3.connect(str(index_path), check_same_thread=False)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS notes(path TEXT PRIMARY KEY, root TEXT, title TEXT, kind TEXT, mtime REAL,
                                             tags TEXT, links TEXT, fm TEXT);
            CREATE VIRTUAL TABLE IF NOT EXISTS chunks USING fts5(path UNINDEXED, title, heading, content,
                                             tokenize='unicode61 remove_diacritics 2');
        """)

    # -------------------------------------------------------------- varredura incremental
    def _roots(self) -> list[tuple[str, Path]]:
        r = [("brain", self.brain)]
        if self.user_vault and self.user_vault.is_dir():
            r.append(("vault", self.user_vault))
        return r

    def _walk(self, root: Path):
        for dirpath, dirnames, filenames in os.walk(root):
            rel = Path(dirpath).relative_to(root)
            dirnames[:] = [d for d in dirnames if d.lower() not in SKIP_DIRS and not d.startswith(".")
                           and str(rel / d).replace("\\", "/").lower() not in self.exclude]
            for f in filenames:
                if f.lower().endswith(".md"):
                    yield Path(dirpath) / f

    def kind_of(self, root: str, path: Path) -> str:
        if root != "brain":
            return "note"
        rel = path.relative_to(self.brain).parts
        if rel and rel[0] == "Habilidades":
            return "skill"
        if rel and rel[0] == "Diario":
            return "diary"
        if path.stem == "Mapa Neural":
            return "map"
        return "note"

    def scan(self) -> dict[str, int]:
        """Atualiza o índice pelos tempos de modificação. Retorna contagens."""
        seen, changed = set(), 0
        with self._lock:
            known = dict(self.db.execute("SELECT path, mtime FROM notes").fetchall())
            for root_name, root in self._roots():
                for p in self._walk(root):
                    sp = str(p)
                    seen.add(sp)
                    try:
                        st = p.stat()
                    except OSError:
                        continue
                    if st.st_size > MAX_NOTE_BYTES or known.get(sp) == st.st_mtime:
                        continue
                    self._index(root_name, p, st.st_mtime)
                    changed += 1
            gone = [p for p in known if p not in seen]
            for p in gone:
                self.db.execute("DELETE FROM notes WHERE path=?", (p,))
                self.db.execute("DELETE FROM chunks WHERE path=?", (p,))
            self.db.commit()
        return {"notes": len(seen), "changed": changed, "removed": len(gone)}

    def _index(self, root: str, p: Path, mtime: float) -> None:
        text = p.read_text("utf-8", errors="replace")
        fm, body = parse_note(text)
        title = str(fm.get("nome") or fm.get("title") or p.stem)
        tags = sorted({*(t.lower() for t in TAG.findall(body)),
                       *(str(t).lower().lstrip("#") for t in (fm.get("tags") or []) if t)})
        links = sorted({l.strip() for l in WIKILINK.findall(body)})
        kind = self.kind_of(root, p)
        sp = str(p)
        self.db.execute("INSERT OR REPLACE INTO notes VALUES (?,?,?,?,?,?,?,?)",
                        (sp, root, title, kind, mtime, json.dumps(tags), json.dumps(links),
                         json.dumps(fm, ensure_ascii=False, default=str)))
        self.db.execute("DELETE FROM chunks WHERE path=?", (sp,))
        for h, c in chunks_by_heading(body) or [("", "")]:
            self.db.execute("INSERT INTO chunks VALUES (?,?,?,?)", (sp, title, h, c))

    # -------------------------------------------------------------- consulta
    def search(self, query: str, limit: int = 6, kind: str | None = None, root: str | None = None) -> list[dict]:
        terms = [t for t in re.findall(r"\w{3,}", query.lower())][:12]
        if not terms:
            return []
        q = " OR ".join(f'"{t}"*' for t in terms)
        sql = ("SELECT c.path, n.title, c.heading, snippet(chunks, 3, '[', ']', '…', 18), n.kind, n.root, bm25(chunks) "
               "FROM chunks c JOIN notes n ON n.path=c.path WHERE chunks MATCH ?")
        args: list[Any] = [q]
        if kind:
            sql += " AND n.kind=?"; args.append(kind)
        if root:
            sql += " AND n.root=?"; args.append(root)
        sql += " ORDER BY bm25(chunks) LIMIT ?"
        args.append(limit * 3)
        with self._lock:
            try:
                rows = self.db.execute(sql, args).fetchall()
            except sqlite3.OperationalError:
                return []
        out, seen = [], set()
        for path, title, heading, snip, k, r, score in rows:
            if path in seen:
                continue
            seen.add(path)
            out.append({"path": path, "title": title, "heading": heading, "snippet": snip, "kind": k, "root": r,
                        "score": round(-score, 3)})
            if len(out) >= limit:
                break
        return out

    def notes(self, kind: str | None = None, root: str | None = None) -> list[NoteMeta]:
        sql, args = "SELECT path, root, title, kind, tags, links, fm FROM notes WHERE 1=1", []
        if kind:
            sql += " AND kind=?"; args.append(kind)
        if root:
            sql += " AND root=?"; args.append(root)
        with self._lock:
            rows = self.db.execute(sql + " ORDER BY title", args).fetchall()
        return [NoteMeta(p, r, t, k, json.loads(tg), json.loads(lk), json.loads(fm)) for p, r, t, k, tg, lk, fm in rows]

    def read(self, path: str, max_chars: int = 12000) -> dict:
        """Lê uma nota de um dos cofres (caminho já validado pelo chamador)."""
        p = Path(path)
        text = p.read_text("utf-8", errors="replace")
        fm, body = parse_note(text)
        return {"path": str(p), "title": str(fm.get("nome") or p.stem), "frontmatter": fm,
                "content": body[:max_chars], "truncated": len(body) > max_chars}

    def resolve_title(self, title: str) -> str | None:
        t = title.strip().lower()
        with self._lock:
            row = self.db.execute("SELECT path FROM notes WHERE lower(title)=? ORDER BY root='brain' DESC LIMIT 1",
                                  (t,)).fetchone()
        return row[0] if row else None

    # -------------------------------------------------------------- grafo neural
    def graph(self, include_vault: bool = True, max_vault_notes: int = 250, highlight: list[str] | None = None) -> dict:
        """Nós: núcleo, habilidades, notas do cérebro, temas (tags) e (opcional) notas do cofre do usuário.
        Arestas: [[links]] resolvidos, tema↔nota, núcleo↔temas e núcleo↔habilidades sem tema."""
        brain = self.notes(root="brain")
        vault = self.notes(root="vault")[:max_vault_notes] if include_vault else []
        hl = set(highlight or [])
        nodes: dict[str, dict] = {"core": {"id": "core", "label": "SEXTA", "kind": "core", "new": False}}
        by_title: dict[str, str] = {}
        for n in brain + vault:
            if n.kind == "diary":
                continue
            nid = n.path
            sid = str(n.fm.get("id") or "")
            nodes[nid] = {"id": nid, "label": n.title, "kind": n.kind if n.root == "brain" else "vault",
                          "skill_id": sid, "status": n.fm.get("status", ""),
                          "summary": str(n.fm.get("resumo", ""))[:200], "new": bool(sid and sid in hl)}
            by_title[n.title.lower()] = nid
            by_title[Path(n.path).stem.lower()] = nid
        edges: set[tuple[str, str]] = set()
        tag_count: dict[str, int] = {}
        for n in brain + vault:
            if n.path not in nodes:
                continue
            for l in n.links:
                tgt = by_title.get(l.lower())
                if tgt and tgt != n.path:
                    edges.add(tuple(sorted((n.path, tgt))))
            for t in n.tags[:6]:
                tag_count[t] = tag_count.get(t, 0) + 1
        for n in brain + vault:
            if n.path not in nodes:
                continue
            useful = [t for t in n.tags[:6] if tag_count.get(t, 0) >= 2 or n.kind == "skill"]
            for t in useful:
                tid = "tag:" + t
                nodes.setdefault(tid, {"id": tid, "label": "#" + t, "kind": "tag", "new": False})
                edges.add(tuple(sorted((n.path, tid))))
            if n.kind == "skill" and not useful:
                edges.add(("core", n.path))
        for nid, nd in nodes.items():
            if nd["kind"] in ("tag", "map"):
                edges.add(("core", nid))
        degree: dict[str, int] = {}
        for a, b in edges:
            degree[a] = degree.get(a, 0) + 1
            degree[b] = degree.get(b, 0) + 1
        for nid, nd in nodes.items():
            nd["degree"] = degree.get(nid, 0)
        return {"nodes": list(nodes.values()), "edges": [list(e) for e in edges],
                "counts": {"skills": sum(1 for n in brain if n.kind == "skill"), "brain": len(brain),
                           "vault": len(vault)}}

    def close(self) -> None:
        with self._lock:
            self.db.close()
