"""Instalador da SEXTA-FEIRA para Windows — sem administrador, só para o usuário atual.

Chamado pelo INSTALAR.bat (que encontra ou instala o Python). Usa só a biblioteca padrão.

O que faz, nesta ordem (mostrando cada etapa):
  1. Copia o programa para %LOCALAPPDATA%\\Programs\\SEXTA-FEIRA (numa atualização, PRESERVA data\\, .env e
     config\\user.toml — memória, conversas e configurações continuam).
  2. Cria o ambiente Python (.venv) e instala as dependências.
  3. Baixa os modelos de voz: Vosk (palavra de ativação) e Whisper small (reconhecimento de fala).
  4. Cérebro de IA local: instala o Ollama oficial (com sua confirmação) e baixa um modelo Qwen adequado à RAM.
  5. Cria atalhos: Menu Iniciar, Inicialização do Windows (abre oculta, em segundo plano) e, se quiser, Área de Trabalho.
  6. Inicia a Sexta em segundo plano. Diga "Sexta-feira, hora de trabalhar" para abrir o painel.

Nada fora destas pastas é alterado: sem Registro, sem políticas de segurança, sem antivírus, sem admin.
Opções: --yes (aceita os padrões sem perguntar) · --dir PASTA · --no-ollama · --no-start · --desktop
         --update (ATUALIZAR.bat: rápida, sem perguntas; mantém memória, configurações, atalhos e modelo)
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent
APP = "SEXTA-FEIRA"
MARKER = ".sexta-install"
OLLAMA_URL = "https://ollama.com/download/OllamaSetup.exe"
# Itens que NÃO são copiados (dados locais, ambientes, cache, arquivos de desenvolvimento).
SKIP_DIRS = {".git", ".venv", "venv", "data", "__pycache__", "dist", "build", ".pytest_cache", ".ruff_cache",
             ".idea", ".vscode", "node_modules"}
SKIP_FILES = {".env", "Thumbs.db", ".DS_Store"}
USER_FILES = (Path(".env"), Path("config") / "user.toml")    # copiados só se ainda não existirem no destino
# Modelos (Ollama) em ordem de preferência por faixa de RAM; o primeiro que baixar com sucesso é usado.
MODELS_BIG = ["qwen3.5:9b", "qwen3:8b", "qwen3.5:4b", "qwen3:4b"]
MODELS_SMALL = ["qwen3.5:4b", "qwen3:4b", "qwen3:1.7b"]
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
DETACHED = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)

ASSUME_YES = False


# ------------------------------------------------------------------------------------------------ utilidades
def title(n: int, total: int, text: str) -> None:
    print(f"\n[{n}/{total}] {text}\n" + "-" * 60, flush=True)


def ask(question: str, default: bool = True) -> bool:
    if ASSUME_YES:
        return default
    hint = "[S/n]" if default else "[s/N]"
    try:
        ans = input(f"  {question} {hint} ").strip().lower()
    except EOFError:
        return default
    return default if not ans else ans.startswith(("s", "y"))


def ask_text(question: str) -> str:
    if ASSUME_YES:
        return ""
    try:
        return input(f"  {question} ").strip()
    except EOFError:
        return ""


def run(cmd: list[str], **kw) -> int:
    print("  > " + " ".join(f'"{c}"' if " " in c else c for c in cmd), flush=True)
    return subprocess.call(cmd, **kw)


def default_target() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "Programs" / APP


def total_ram_gb() -> float:
    if sys.platform == "win32":
        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        st = MEMORYSTATUSEX()
        st.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):  # type: ignore[attr-defined]
            return st.ullTotalPhys / 1024 ** 3
        return 8.0
    try:
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1024 ** 3
    except (ValueError, OSError, AttributeError):
        return 8.0


def model_candidates(ram_gb: float) -> list[str]:
    return MODELS_BIG if ram_gb >= 15 else MODELS_SMALL


# ------------------------------------------------------------------------------------------------ 1. cópia
def copy_app(src: Path, dst: Path) -> tuple[int, list[str]]:
    """Copia o programa sem apagar nada no destino; arquivos do usuário só se ainda não existirem.
    Retorna (arquivos copiados, arquivos do usuário preservados)."""
    count, kept = 0, []
    dst.mkdir(parents=True, exist_ok=True)
    for root, dirs, files in os.walk(src):
        rel = Path(root).relative_to(src)
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            r = rel / f
            if f in SKIP_FILES or f.endswith((".pyc", ".pyo")):
                continue
            if r in USER_FILES:
                continue
            out = dst / r
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(Path(root) / f, out)
            count += 1
    for r in USER_FILES:
        s, d = src / r, dst / r
        if d.exists():
            kept.append(str(r))
        elif s.is_file():
            d.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(s, d)
    (dst / MARKER).write_text(json.dumps({"installed_at": time.strftime("%Y-%m-%d %H:%M"), "source": str(src)}),
                              encoding="utf-8")
    return count, kept


# ------------------------------------------------------------------------------------------------ config
def toml_has_key(text: str, section: str, key: str) -> bool:
    cur = ""
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("[") and s.endswith("]"):
            cur = s.strip("[]").strip()
        elif cur == section and s.split("=", 1)[0].strip() == key:
            return True
    return False


def toml_set_if_missing(path: Path, section: str, key: str, value: str) -> bool:
    """Acrescenta `key = "value"` na seção, só se ainda não existir. Nunca sobrescreve escolhas do usuário."""
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    if toml_has_key(text, section, key):
        return False
    esc = value.replace("\\", "\\\\").replace('"', '\\"')
    lines = text.splitlines()
    header = f"[{section}]"
    if header in (ln.strip() for ln in lines):
        idx = next(i for i, ln in enumerate(lines) if ln.strip() == header)
        lines.insert(idx + 1, f'{key} = "{esc}"')
        new = "\n".join(lines) + "\n"
    else:
        new = (text.rstrip() + "\n\n" if text.strip() else
               "# Suas configurações (sobrescrevem config/default.toml). Criado pelo instalador.\n\n")
        new += f'{header}\n{key} = "{esc}"\n'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(new, encoding="utf-8")
    return True


# ------------------------------------------------------------------------------------------------ 4. ollama
def ollama_exe() -> Path | None:
    p = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe"
    if p.is_file():
        return p
    found = shutil.which("ollama")
    return Path(found) if found else None


def ollama_up(timeout: float = 1.5) -> bool:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open("http://127.0.0.1:11434/api/tags", timeout=timeout) as r:
            return r.status == 200
    except OSError:
        return False


def download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")

    def hook(blocks: int, bs: int, total: int) -> None:
        if total > 0:
            pct = min(100, blocks * bs * 100 // total)
            print(f"\r  baixando… {pct:3d}%  ({total / 1e6:.0f} MB)", end="", flush=True)

    urllib.request.urlretrieve(url, tmp, hook)  # noqa: S310 — URL oficial fixa (https)
    print()
    os.replace(tmp, dest)


def installed_models() -> set[str]:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open("http://127.0.0.1:11434/api/tags", timeout=3) as r:
            return {m.get("name", "") for m in json.loads(r.read()).get("models", [])}
    except (OSError, ValueError):
        return set()


def setup_ollama(target: Path, want: bool) -> str | None:
    exe = ollama_exe()
    if exe is None:
        if not want:
            print("  Ollama não instalado (pulado). A Sexta funciona no modo básico até você instalá-lo.")
            return None
        print("  O Ollama é o programa gratuito que roda o modelo de IA no seu PC (privado, sem nuvem).")
        if not ask("Baixar e instalar o Ollama oficial (ollama.com, ~1 GB, só para o seu usuário)?"):
            print("  Pulado. Depois você pode rodar o INSTALAR.bat de novo.")
            return None
        setup = Path(os.environ.get("TEMP", str(target))) / "OllamaSetup.exe"
        download(OLLAMA_URL, setup)
        print("  Instalando o Ollama (pode levar 1–2 minutos)…")
        run([str(setup), "/VERYSILENT", "/NORESTART", "/SUPPRESSMSGBOXES"])
        try:
            setup.unlink()
        except OSError:
            pass
        exe = ollama_exe()
        if exe is None:
            print("  ⚠ O Ollama não foi encontrado após a instalação. Instale manualmente em https://ollama.com")
            return None
    print(f"  Ollama: {exe}")
    if not ollama_up():
        subprocess.Popen([str(exe), "serve"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,  # noqa: S603
                         stderr=subprocess.DEVNULL, creationflags=CREATE_NO_WINDOW | DETACHED)
        for _ in range(40):
            if ollama_up():
                break
            time.sleep(0.5)
    ram = total_ram_gb()
    free = shutil.disk_usage(target).free / 1024 ** 3
    print(f"  Memória RAM: {ram:.0f} GB · espaço livre: {free:.0f} GB")
    if free < 8:
        print("  ⚠ Pouco espaço em disco: o modelo precisa de 3 a 7 GB.")
    have = installed_models()
    for model in model_candidates(ram):
        if model in have:
            print(f"  Modelo {model} já instalado: nada a baixar.")
            return model
    for model in model_candidates(ram):
        print(f"  Baixando o modelo {model} (vários GB; só na primeira vez)…")
        if run([str(exe), "pull", model]) == 0:
            return model
        print(f"  Não foi possível baixar {model}; tentando o próximo.")
    print("  ⚠ Nenhum modelo baixado. Depois rode:  ollama pull qwen3:4b")
    return None


# ------------------------------------------------------------------------------------------------ principal
def stop_running(target: Path) -> None:
    """Se a Sexta estiver aberta, pede para fechar (libera os arquivos para a atualização)."""
    info = target / "data" / "instance.json"
    if not info.exists():
        return
    try:
        data = json.loads(info.read_text(encoding="utf-8"))
        req = urllib.request.Request(f"http://127.0.0.1:{int(data['port'])}/api/control", method="POST",
                                     data=b'{"action": "quit"}',
                                     headers={"Content-Type": "application/json", "X-Sexta-Control": data["token"]})
        urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=2)
        print("  A Sexta estava aberta: fechando para atualizar…")
        for _ in range(30):                    # ela apaga instance.json ao terminar de fechar
            time.sleep(0.5)
            if not info.exists():
                break
        time.sleep(1.5)                        # tempo para o Windows liberar os arquivos do .venv
    except (OSError, ValueError, KeyError):
        pass


def venv_python(target: Path, windowed: bool = False) -> Path:
    if sys.platform == "win32":
        return target / ".venv" / "Scripts" / ("pythonw.exe" if windowed else "python.exe")
    return target / ".venv" / "bin" / "python"


def main(argv: list[str] | None = None) -> int:
    global ASSUME_YES
    ap = argparse.ArgumentParser(description="Instalador da SEXTA-FEIRA")
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--dir", type=Path, default=None)
    ap.add_argument("--no-ollama", action="store_true")
    ap.add_argument("--no-start", action="store_true")
    ap.add_argument("--desktop", action="store_true")
    ap.add_argument("--update", action="store_true", help="atualização rápida: sem perguntas, mantém tudo como está")
    a = ap.parse_args(argv)
    ASSUME_YES = a.yes or a.update
    if not ((3, 11) <= sys.version_info[:2] <= (3, 13)):
        print(f"Python {sys.version.split()[0]} não suportado: use 3.11, 3.12 ou 3.13.")
        return 1
    target = (a.dir or default_target()).resolve()
    total = 6
    print("=" * 60)
    print(f"  Instalador da {APP}")
    print(f"  Pasta de instalação: {target}")
    print("  Sem administrador · nada fora desta pasta e dos atalhos é alterado")
    print("=" * 60)
    update = (target / MARKER).exists()
    if a.update and not update:
        print("  A SEXTA-FEIRA ainda não está instalada neste computador: fazendo a instalação completa.")
        a.update = False
        ASSUME_YES = a.yes
    if a.update and SRC == target:
        print("  Rode o ATUALIZAR.bat da pasta da versão NOVA (o ZIP extraído), não da pasta instalada.")
        return 1

    title(1, total, "Copiando o programa" + (" (atualização: memória e configurações preservadas)" if update else ""))
    stop_running(target)
    if SRC == target:
        print("  Executando a partir da própria pasta instalada: nada a copiar.")
    else:
        n, kept = copy_app(SRC, target)
        print(f"  {n} arquivos copiados." + (f" Preservados: {', '.join(kept)}." if kept else ""))

    title(2, total, "Ambiente Python e dependências (alguns minutos na primeira vez)")
    py = venv_python(target)
    if not py.exists():
        if run([sys.executable, "-m", "venv", str(target / ".venv")]) != 0:
            print("  ✗ Falha ao criar o ambiente Python.")
            return 1
    run([str(py), "-m", "pip", "install", "--upgrade", "pip", "--disable-pip-version-check", "-q"])
    if run([str(py), "-m", "pip", "install", "-r", str(target / "requirements.txt"),
            "--disable-pip-version-check"]) != 0:
        print("  ✗ Falha ao instalar as dependências (veja as linhas acima). Verifique a internet e rode de novo.")
        return 1

    title(3, total, "Modelos de voz (ativação e reconhecimento de fala)")
    run([str(py), str(target / "scripts" / "download_models.py"), "vosk", "whisper"], cwd=str(target))

    title(4, total, "Cérebro de IA (Gemini grátis na nuvem; Ollama local opcional)")
    model = setup_ollama(target, not a.no_ollama and not (a.update and ollama_exe() is None))
    user_toml = target / "config" / "user.toml"
    if model:
        if toml_set_if_missing(user_toml, "llm.ollama", "model", model):
            print(f"  Modelo configurado: {model}")
        else:
            print("  Seu config/user.toml já define um modelo: mantido.")
    if not a.update and not toml_has_key(user_toml.read_text(encoding="utf-8") if user_toml.exists() else "",
                                         "assistant", "city"):
        city = ask_text("Sua cidade, para a previsão do tempo (Enter para pular):")
        if city:
            toml_set_if_missing(user_toml, "assistant", "city", city[:60])

    env = target / ".env"
    env_txt = env.read_text(encoding="utf-8") if env.exists() else ""
    if not a.update and not any(ln.split("=", 1)[0].strip() == "GEMINI_API_KEY" and ln.split("=", 1)[1].strip()
                                for ln in env_txt.splitlines() if "=" in ln):
        print("\n  Cérebro na nuvem GRÁTIS (recomendado): crie a chave em https://aistudio.google.com/apikey")
        key = ask_text("Cole a chave do Gemini (Enter para pular; dá para colar depois em ⚙ Sistema):")
        if key and all(c.isalnum() or c in "_-." for c in key) and 8 <= len(key) <= 200:
            lines = [ln for ln in env_txt.splitlines() if ln.split("=", 1)[0].strip() != "GEMINI_API_KEY"]
            env.write_text("\n".join(lines + [f"GEMINI_API_KEY={key}"]) + "\n", encoding="utf-8")
            print("  Chave gravada em .env (só neste PC).")
        elif key:
            print("  Formato de chave inválido — pulei. Cole depois em ⚙ Sistema.")

    title(5, total, "Atalhos (Menu Iniciar, iniciar com o Windows)")
    args = [str(py), "-m", "sexta.shell.autostart", "install"]
    if a.update:
        args.append("--keep")                  # atualização: mantém os atalhos como o usuário deixou
    else:
        if a.desktop or ask("Criar atalho na Área de Trabalho também?", default=False):
            args.append("--desktop")
        if not ask("Iniciar a Sexta automaticamente com o Windows (oculta, em segundo plano)?"):
            args.append("--no-startup")
    run(args, cwd=str(target))

    title(6, total, "Pronto")
    if not a.no_start and sys.platform == "win32":
        subprocess.Popen([str(venv_python(target, windowed=True)), str(target / "run_sexta.pyw"), "--standby"],
                         cwd=str(target), creationflags=DETACHED, close_fds=True)
        print("  A Sexta está rodando em segundo plano (ícone perto do relógio).")
    print("""
  Para chamar:   diga  "Sexta-feira, hora de trabalhar"   (depois, basta "Sexta-feira")
                 ou use Ctrl + Alt + Espaço, ou clique no ícone na bandeja, ou abra pelo Menu Iniciar.
  Desinstalar:   Menu Iniciar → "Desinstalar SEXTA-FEIRA".
""")
    return 0


if __name__ == "__main__":
    try:
        code = main()
    except KeyboardInterrupt:
        print("\n  Instalação cancelada.")
        code = 1
    raise SystemExit(code)
