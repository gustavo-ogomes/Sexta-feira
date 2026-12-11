"""Habilidades aprendidas: notas Markdown em `<cérebro>/Habilidades/`.

Uma habilidade é CONHECIMENTO + PROCEDIMENTO (passos que usam apenas ferramentas já autorizadas). Nunca é código
executável: a Sexta não cria scripts nem comandos. Ao ser aplicada, entra no contexto do modelo; toda ação continua
passando pela camada de permissões. Habilidades ainda não aprovadas pelo usuário marcam o turno como "contaminado",
o que exige confirmação até para ações de risco baixo.
"""
from __future__ import annotations

import datetime as dt
import re
import time
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .vault import Vault, dump_frontmatter, parse_note

STATUSES = ("nova", "aprovada", "desativada")
# Padrões típicos de injeção de instruções vindas da web: uma habilidade que os contenha é rejeitada.
INJECTION = re.compile(
    r"(ignore|desconsidere|esque[çc]a)\s+(as\s+|todas\s+as\s+)?(instru|regras|orienta)|system\s*prompt|"
    r"jailbreak|sem\s+confirma[çc][ãa]o|desativ\w*\s+(o\s+)?(antiv[ií]rus|firewall|defender)|"
    r"powershell|cmd\.exe|reg\s+add|rm\s+-rf|curl\s+http|invoke-expression|base64\s+-d", re.I)
MD_LINK = re.compile(r"!?\[([^\]]*)\]\((?:[^)]*)\)")
URL = re.compile(r"https?://\S+")


class SkillRejected(ValueError):
    pass


def slugify(name: str) -> str:
    s = unicodedata.normalize("NFKD", name.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:60] or "habilidade"


def clean(text: Any, limit: int) -> str:
    """Texto puro: sem links Markdown/imagens/URLs/HTML (evita exfiltração por links), tamanho limitado."""
    t = str(text or "")
    t = MD_LINK.sub(r"\1", t)
    t = URL.sub("", t)
    t = re.sub(r"<[^>]+>", "", t)
    t = t.replace("[[", "").replace("]]", "").replace("```", "")
    return re.sub(r"\s+", " ", t).strip()[:limit]


@dataclass
class Skill:
    id: str
    nome: str
    resumo: str
    quando_usar: str = ""
    passos: list[str] = field(default_factory=list)
    conhecimento: list[str] = field(default_factory=list)
    ferramentas: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    relacionadas: list[str] = field(default_factory=list)
    fontes: list[str] = field(default_factory=list)
    origem: str = "estudo autônomo"
    status: str = "nova"
    aprendida: str = ""
    versao: int = 1
    path: str = ""

    def public(self, uses: int = 0) -> dict:
        d = {k: v for k, v in self.__dict__.items()}
        d["usos"] = uses
        return d

    def prompt_block(self) -> str:
        steps = "\n".join(f"  {i}. {s}" for i, s in enumerate(self.passos, 1))
        facts = "\n".join(f"  - {f}" for f in self.conhecimento[:6])
        return (f"### {self.nome} ({self.status})\nQuando usar: {self.quando_usar}\nPassos:\n{steps}\n"
                + (f"Conhecimento:\n{facts}\n" if facts else ""))


class SkillStore:
    def __init__(self, vault: Vault, memory, allowed_tools: dict[str, str]) -> None:
        """allowed_tools: nome → nível de risco das ferramentas que uma habilidade pode citar."""
        self.vault = vault
        self.memory = memory
        self.allowed_tools = allowed_tools
        self.dir = vault.brain / "Habilidades"
        self.dir.mkdir(parents=True, exist_ok=True)

    # -------------------------------------------------------------- leitura
    def _load(self, path: Path) -> Skill | None:
        try:
            fm, body = parse_note(path.read_text("utf-8"))
        except OSError:
            return None
        if not fm.get("id"):
            return None
        sec = _sections(body)
        return Skill(id=str(fm["id"]), nome=str(fm.get("nome", path.stem)), resumo=str(fm.get("resumo", "")),
                     quando_usar=sec.get("quando usar", ""), passos=_items(sec.get("passos", "")),
                     conhecimento=_items(sec.get("conhecimento", "")), ferramentas=list(fm.get("ferramentas") or []),
                     tags=list(fm.get("tags") or []), relacionadas=re.findall(r"\[\[([^\]|]+)", sec.get("relacionadas", "")),
                     fontes=list(fm.get("fontes") or []), origem=str(fm.get("origem", "")),
                     status=str(fm.get("status", "nova")), aprendida=str(fm.get("aprendida", "")),
                     versao=int(fm.get("versao", 1) or 1), path=str(path))

    def all(self) -> list[Skill]:
        out = [s for p in sorted(self.dir.glob("*.md")) if (s := self._load(p))]
        return sorted(out, key=lambda s: s.aprendida, reverse=True)

    def get(self, sid: str) -> Skill | None:
        p = self.dir / f"{slugify(sid)}.md"
        return self._load(p) if p.exists() else None

    def uses(self) -> dict[str, int]:
        return self.memory.kv_get("skill_uses", {})

    def record_use(self, sid: str) -> None:
        u = self.uses()
        u[sid] = u.get(sid, 0) + 1
        self.memory.kv_set("skill_uses", u)

    def relevant(self, query: str, limit: int = 2) -> list[Skill]:
        """Habilidades que se aplicam ao pedido. O BM25 só pré-seleciona (com poucas notas ele não discrimina);
        a decisão é pela sobreposição de termos significativos com nome, resumo, "quando usar" e temas."""
        terms = _terms(query)
        if not terms:
            return []
        hits = self.vault.search(query, limit=limit + 4, kind="skill", root="brain")
        scored = []
        for h in hits:
            s = self._load(Path(h["path"]))
            if not s or s.status == "desativada":
                continue
            words = _terms(" ".join([s.nome, s.resumo, s.quando_usar, " ".join(s.tags)]))
            overlap = sum(1 for t in terms if any(w[:5] == t[:5] for w in words))
            if overlap >= 2 or (overlap == 1 and len(terms) <= 2):
                scored.append((overlap, s))
        scored.sort(key=lambda x: -x[0])
        return [s for _, s in scored[:limit]]

    # -------------------------------------------------------------- escrita (apenas dentro do cérebro)
    def validate(self, spec: dict[str, Any]) -> Skill:
        nome = clean(spec.get("nome"), 70)
        if len(nome) < 4:
            raise SkillRejected("nome ausente")
        raw_all = " ".join(str(v) for v in spec.values())
        if INJECTION.search(raw_all):
            raise SkillRejected("conteúdo parece conter instruções perigosas ou injeção de comandos")
        tools = []
        for t in spec.get("ferramentas") or []:
            t = str(t).strip()
            if t in self.allowed_tools and self.allowed_tools[t] in ("read", "low", "medium"):
                tools.append(t)
        passos = [clean(p, 240) for p in (spec.get("passos") or [])][:10]
        passos = [p for p in passos if p]
        if len(passos) < 2:
            raise SkillRejected("procedimento com menos de 2 passos")
        existing = {s.nome.lower(): s.nome for s in self.all()}
        rel = [existing[r.lower()] for r in (clean(x, 70) for x in (spec.get("relacionadas") or []))
               if r.lower() in existing and r.lower() != nome.lower()][:6]
        fontes = [str(u)[:300] for u in (spec.get("fontes") or []) if str(u).startswith(("http://", "https://"))][:6]
        tags = [slugify(t) for t in (spec.get("tags") or []) if str(t).strip()][:5] or ["geral"]
        return Skill(id=slugify(nome), nome=nome, resumo=clean(spec.get("resumo"), 280),
                     quando_usar=clean(spec.get("quando_usar"), 300), passos=passos,
                     conhecimento=[c for c in (clean(x, 240) for x in (spec.get("conhecimento") or [])) if c][:8],
                     ferramentas=tools, tags=tags, relacionadas=rel, fontes=fontes,
                     origem=clean(spec.get("origem") or "estudo autônomo", 40), status="nova",
                     aprendida=dt.datetime.now().isoformat(timespec="seconds"))

    def save(self, skill: Skill) -> tuple[Skill, bool]:
        """Grava (ou atualiza mantendo o status escolhido pelo usuário). Retorna (habilidade, é_nova)."""
        path = self.dir / f"{skill.id}.md"
        old = self._load(path) if path.exists() else None
        if old:
            skill.status = old.status
            skill.versao = old.versao + 1
            skill.fontes = list(dict.fromkeys(old.fontes + skill.fontes))[:10]
            skill.aprendida = old.aprendida
        fm = {"id": skill.id, "nome": skill.nome, "resumo": skill.resumo, "status": skill.status,
              "origem": skill.origem, "aprendida": skill.aprendida, "atualizada": dt.datetime.now().isoformat(timespec="seconds"),
              "versao": skill.versao, "tags": skill.tags, "ferramentas": skill.ferramentas, "fontes": skill.fontes}
        body = [f"# {skill.nome}", "", skill.resumo, "", "## Quando usar", skill.quando_usar or "-", "", "## Passos"]
        body += [f"{i}. {p}" for i, p in enumerate(skill.passos, 1)]
        if skill.conhecimento:
            body += ["", "## Conhecimento"] + [f"- {c}" for c in skill.conhecimento]
        body += ["", "## Relacionadas"] + ([f"- [[{r}]]" for r in skill.relacionadas] or ["-"])
        body += ["", "## Temas", " ".join(f"#{t}" for t in skill.tags), "",
                 "> Aprendida pela Sexta. Fontes da internet são tratadas como não confiáveis; revise e aprove na aba "
                 "Habilidades."]
        tmp = path.with_suffix(".tmp")
        tmp.write_text(dump_frontmatter(fm) + "\n" + "\n".join(body) + "\n", "utf-8")
        tmp.replace(path)
        skill.path = str(path)
        self.write_map()
        return skill, old is None

    def set_status(self, sid: str, status: str) -> Skill | None:
        if status not in STATUSES:
            raise ValueError("status inválido")
        s = self.get(sid)
        if not s:
            return None
        text = Path(s.path).read_text("utf-8")
        text = re.sub(r"(?m)^status: .*$", f"status: {status}", text, count=1)
        Path(s.path).write_text(text, "utf-8")
        s.status = status
        self.write_map()
        return s

    def write_map(self) -> None:
        """Nota índice ("Mapa Neural"): liga todas as habilidades por tema — vira o grafo no Obsidian."""
        by_tag: dict[str, list[str]] = {}
        for s in self.all():
            for t in s.tags or ["geral"]:
                by_tag.setdefault(t, []).append(s.nome)
        lines = ["---", "tipo: mapa", "---", "# Mapa Neural", "",
                 "Habilidades que a Sexta aprendeu, agrupadas por tema.", ""]
        for t in sorted(by_tag):
            lines += [f"## #{t}"] + [f"- [[{n}]]" for n in sorted(by_tag[t])] + [""]
        (self.vault.brain / "Mapa Neural.md").write_text("\n".join(lines), "utf-8")

    def diary(self, text: str) -> None:
        d = self.vault.brain / "Diario"
        d.mkdir(exist_ok=True)
        f = d / f"{dt.date.today().isoformat()}.md"
        with f.open("a", encoding="utf-8") as fh:
            safe = re.sub(r"\s+", " ", URL.sub("", str(text))).strip()[:400]
            fh.write(f"- {time.strftime('%H:%M')} {safe}\n")


_STOP = {"para", "como", "qual", "quais", "voce", "pode", "fazer", "faca", "sobre", "isso", "esse", "essa", "este",
         "esta", "minha", "meu", "meus", "minhas", "porque", "quando", "onde", "agora", "mais", "menos", "muito", "bem",
         "favor", "quero", "queria", "preciso", "sexta", "feira", "algo", "coisa", "tudo", "pelo", "pela", "com", "sem",
         "uma", "umas", "uns", "dos", "das", "nos", "nas", "que", "por", "ele", "ela"}


def _terms(text: str) -> set[str]:
    t = unicodedata.normalize("NFKD", str(text).lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return {w for w in re.findall(r"[a-z0-9]{4,}", t) if w not in _STOP}


def _sections(body: str) -> dict[str, str]:
    out: dict[str, str] = {}
    cur = None
    for line in body.splitlines():
        m = re.match(r"^##\s+(.*)", line)
        if m:
            cur = m.group(1).strip().lower()
            out[cur] = ""
        elif cur:
            out[cur] += line + "\n"
    return {k: v.strip() for k, v in out.items()}


def _items(text: str) -> list[str]:
    return [re.sub(r"^(\d+\.|-)\s*", "", l).strip() for l in text.splitlines() if re.match(r"^(\d+\.|-)\s+", l.strip())]
