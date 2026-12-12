"""Instalador da SEXTA-FEIRA para Windows — sem administrador, só para o usuário atual.

Chamado pelo INSTALAR.bat (que encontra ou instala o Python). Usa só a biblioteca padrão.

O que faz, nesta ordem (mostrando cada etapa):
  1. Lê o pacote local ou a pasta do código e copia o programa, preservando data\\, .env e
     config\\user.toml durante atualizações.
  2. Cria o ambiente Python (.venv) e instala as dependências.
  3. Baixa os modelos de voz: Vosk (palavra de ativação) e Whisper small (reconhecimento de fala).
  4. Cérebro de IA: permite configurar Gemini.
  5. Cria atalhos: Menu Iniciar, Inicialização do Windows (abre oculta, em segundo plano) e, se quiser, Área de Trabalho.
  6. Inicia a Sexta em segundo plano. Diga "Sexta-feira, hora de trabalhar" para abrir o painel.

Nada fora destas pastas é alterado: sem Registro, sem políticas de segurança, sem antivírus, sem admin.
Opções: --yes (aceita os padrões sem perguntar) · --dir PASTA · --package ZIP · --no-start · --desktop
         --update (ATUALIZAR.bat: rápida, sem perguntas; mantém memória, configurações e atalhos)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path, PureWindowsPath
from tempfile import TemporaryDirectory

SRC = Path(__file__).resolve().parent.parent
APP = "SEXTA-FEIRA"
MARKER = ".sexta-install"
LOCAL_HOME = Path("D:/Sexta-Feira")
PACKAGE_NAME = "SEXTA-FEIRA.zip"
GITHUB_REPO = "gustavo-ogomes/Sexta-feira"
PACKAGE_REQUIRED = {
    "INSTALAR.bat", "ATUALIZAR.bat", "run_sexta.pyw", "requirements.txt", "config/default.toml",
    "scripts/installer.py", "sexta/app.py", "frontend/index.html",
}
# Itens que NÃO são copiados (dados locais, ambientes, cache, arquivos de desenvolvimento).
SKIP_DIRS = {".git", ".venv", "venv", "data", "__pycache__", "dist", "build", ".pytest_cache", ".ruff_cache",
             ".idea", ".vscode", "node_modules"}
USER_FILES = (Path(".env"), Path("config") / "user.toml")    # copiados só se ainda não existirem no destino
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
    if (SRC / MARKER).is_file():
        return SRC
    if LOCAL_HOME.is_dir():
        return LOCAL_HOME / "Aplicativo"
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "Programs" / APP


def app_file(path: Path) -> bool:
    dirs = {part.lower() for part in path.parts[:-1]}
    file = path.name.lower()
    return not (
        dirs.intersection(SKIP_DIRS)
        or file in {".env", "thumbs.db", ".ds_store", MARKER}
        or (file.startswith(".env.") and file != ".env.example")
        or file.endswith((".pyc", ".pyo"))
        or path.as_posix().lower() == "config/user.toml"
    )


def app_files(src: Path):
    for root, dirs, files in os.walk(src):
        directory = Path(root)
        dirs[:] = sorted(d for d in dirs if d.lower() not in SKIP_DIRS and not (directory / d).is_symlink())
        for name in sorted(files):
            file = directory / name
            relative = file.relative_to(src)
            if app_file(relative) and not file.is_symlink():
                yield relative


def unpack_package(package: Path, target: Path) -> None:
    """Valida as entradas e lê a versão inteira antes de alterar a instalação."""
    with zipfile.ZipFile(package) as archive:
        names = set()
        files = []
        for item in archive.infolist():
            name = item.filename.rstrip("/") if item.is_dir() else item.filename
            parts = name.split("/")
            if any(not part or part in (".", "..") or part.endswith((" ", ".")) or
                   any(ord(c) < 32 or c in '\\:*?"<>|' for c in part) or
                   PureWindowsPath(part).is_reserved() for part in parts):
                raise ValueError(f"Caminho inválido no pacote: {name}")
            if item.is_dir():
                continue
            relative = Path(*parts)
            key = name.lower()
            if key in names or not app_file(relative):
                raise ValueError(f"Entrada inesperada no pacote: {name}")
            names.add(key)
            files.append(item)
        if not {name.lower() for name in PACKAGE_REQUIRED}.issubset(names):
            raise ValueError("O ZIP não contém todos os arquivos necessários da Sexta-Feira.")
        # A extração lê todo o ZIP e o zipfile valida os CRCs de cada arquivo.
        archive.extractall(target, files)


# ------------------------------------------------------------------------------------------------ 1. cópia
VERSION_RE = re.compile(r'__version__\s*=\s*"([0-9]+\.[0-9]+\.[0-9]+)"')


def parse_version(text: str | None) -> tuple[int, ...]:
    m = re.search(r"([0-9]+)\.([0-9]+)\.([0-9]+)", text or "")
    return tuple(int(x) for x in m.groups()) if m else (0, 0, 0)


def folder_version(folder: Path) -> tuple[int, ...]:
    try:
        m = VERSION_RE.search((folder / "sexta" / "__init__.py").read_text(encoding="utf-8"))
    except OSError:
        return (0, 0, 0)
    return parse_version(m.group(1)) if m else (0, 0, 0)


def zip_version(package: Path) -> tuple[int, ...]:
    try:
        with zipfile.ZipFile(package) as archive:
            m = VERSION_RE.search(archive.read("sexta/__init__.py").decode("utf-8", "replace"))
    except (OSError, KeyError, zipfile.BadZipFile):
        return (0, 0, 0)
    return parse_version(m.group(1)) if m else (0, 0, 0)


def latest_release() -> dict:
    metadata_url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
    request = urllib.request.Request(metadata_url, headers={"Accept": "application/vnd.github+json",
                                                            "User-Agent": "Sexta-Feira-Atualizador"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.load(response)


def choose_source(src: Path, target: Path, local_package: Path | None, update: bool,
                  github: dict | None) -> tuple[str, tuple[int, ...]]:
    """Escolhe a versão MAIS NOVA entre: código desta pasta, pacote local e a última release do GitHub.

    Empate: prefere o que já está no PC (sem download). Retorna ("src" | "local" | "github" | "current", versão).
    """
    options: list[tuple[tuple[int, ...], int, str]] = []
    if src != target:
        options.append((folder_version(src), 3, "src"))
    if local_package is not None and local_package.is_file():
        options.append((zip_version(local_package), 2, "local"))
    if github and re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", github.get("tag_name", "")):
        options.append((parse_version(github["tag_name"]), 1, "github"))
    if not options:
        return "current", folder_version(target)
    version, _, kind = max(options)
    if update and (target / MARKER).is_file() and version <= folder_version(target) and src == target:
        return "current", folder_version(target)
    return kind, version


def download_latest_package(destination: Path, release: dict | None = None) -> None:
    """Busca o ZIP oficial, conferindo tamanho e SHA-256 antes de extrair."""
    release = release or latest_release()
    tag = release.get("tag_name", "")
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag):
        raise ValueError("A versão publicada tem um identificador inválido.")
    asset = next((item for item in release.get("assets", []) if item.get("name") == PACKAGE_NAME), {})
    expected = asset.get("digest") or ""
    size = asset.get("size")
    if not re.fullmatch(r"sha256:[a-f0-9]{64}", expected) or not isinstance(size, int) or size <= 0:
        raise ValueError("O GitHub não forneceu os dados de integridade do ZIP.")
    url = f"https://github.com/{GITHUB_REPO}/releases/download/{tag}/{PACKAGE_NAME}"
    checksum = hashlib.sha256()
    written = 0
    with urllib.request.urlopen(url, timeout=30) as download, destination.open("wb") as output:
        while chunk := download.read(256 * 1024):
            written += len(chunk)
            if written > size:
                raise ValueError("O download excedeu o tamanho anunciado.")
            checksum.update(chunk)
            output.write(chunk)
    if written != size or f"sha256:{checksum.hexdigest()}" != expected:
        raise ValueError("O ZIP baixado não passou na verificação de integridade.")
    print(f"  Versão baixada do GitHub: {tag}")


def copy_app(src: Path, dst: Path, *, package: Path | str | None = None) -> tuple[int, list[str]]:
    """Copia o programa sem apagar nada no destino; arquivos do usuário só se ainda não existirem.
    Retorna (arquivos copiados, arquivos do usuário preservados)."""
    count, kept = 0, []
    dst.mkdir(parents=True, exist_ok=True)
    for relative in app_files(src):
        out = dst / relative
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src / relative, out)
        count += 1
    for r in USER_FILES:
        s, d = src / r, dst / r
        if d.exists():
            kept.append(str(r))
        elif s.is_file():
            d.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(s, d)
    (dst / MARKER).write_text(json.dumps({"installed_at": time.strftime("%Y-%m-%d %H:%M"),
                                         "source": str(package if isinstance(package, str) else (package.resolve() if package else src))}),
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
    ap.add_argument("--package", type=Path, help="ZIP local da versão a instalar")
    ap.add_argument("--no-start", action="store_true")
    ap.add_argument("--desktop", action="store_true")
    ap.add_argument("--update", action="store_true", help="atualização rápida: sem perguntas, mantém tudo como está")
    ap.add_argument("--offline", action="store_true", help="não consulta o GitHub; usa só o que está neste PC")
    a = ap.parse_args(argv)
    ASSUME_YES = a.yes or a.update
    if not ((3, 11) <= sys.version_info[:2] <= (3, 13)):
        print(f"Python {sys.version.split()[0]} não suportado: use 3.11, 3.12 ou 3.13.")
        return 1
    target = (a.dir or default_target()).resolve()
    local_package = target.parent / "Pacotes" / PACKAGE_NAME
    using_local_layout = SRC == (target.parent / "Codigo") or (SRC == target and (SRC / MARKER).is_file())
    package = a.package
    github = None
    if package is None and not a.offline:
        try:
            github = latest_release()
        except (OSError, ValueError) as error:
            print(f"  GitHub indisponível agora ({error}); usando a versão que está neste PC.")
    kind = "package" if package else None
    if package is None:
        kind, version = choose_source(SRC, target, local_package if using_local_layout else None, a.update, github)
        print(f"  Versão escolhida: {'.'.join(map(str, version))} "
              f"({ {'src': 'esta pasta', 'local': 'pacote local', 'github': 'GitHub', 'current': 'já instalada'}[kind] })")
        if kind == "current":
            print("  A SEXTA-FEIRA já está na versão mais recente.")
            return 0
        if kind == "src":
            return install(a, target, SRC)
        if kind == "local":
            package = local_package
    try:
        with TemporaryDirectory(prefix="sexta-pacote-") as staging:
            source = Path(staging) / "codigo"
            source.mkdir()
            if kind == "github":
                package = Path(staging) / PACKAGE_NAME
                download_latest_package(package, github)
            else:
                print(f"  Pacote local: {package}")
            unpack_package(package, source)
            return install(a, target, source, f"https://github.com/{GITHUB_REPO}/releases/latest"
                           if kind == "github" else package)
    except (OSError, zipfile.BadZipFile, ValueError) as error:
        print(f"  Falha ao preparar o pacote: {error}")
        if kind == "github" and SRC != target:
            print("  Instalando a versão desta pasta.")
            return install(a, target, SRC)
        return 1


def install(a: argparse.Namespace, target: Path, source: Path, package: Path | str | None = None) -> int:
    global ASSUME_YES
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
    if a.update and source == target:
        print(f"  Coloque o ZIP da nova versão em {target.parent / 'Pacotes' / PACKAGE_NAME}.")
        return 1

    title(1, total, "Copiando o programa" + (" (atualização: memória e configurações preservadas)" if update else ""))
    stop_running(target)
    if source == target:
        print("  Executando a partir da própria pasta instalada: nada a copiar.")
    else:
        n, kept = copy_app(source, target, package=package)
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

    title(4, total, "Cérebro de IA (Gemini)")
    user_toml = target / "config" / "user.toml"
    if not a.update and not toml_has_key(user_toml.read_text(encoding="utf-8") if user_toml.exists() else "",
                                         "assistant", "city"):
        city = ask_text("Sua cidade, para a previsão do tempo (Enter para pular):")
        if city:
            toml_set_if_missing(user_toml, "assistant", "city", city[:60])

    if not (a.update or ASSUME_YES):
        env = target / ".env"
        env_txt = env.read_text(encoding="utf-8") if env.exists() else ""
        has_key = any(k.strip() == "GEMINI_API_KEY" and value.strip() for k, _, value in
                      (ln.partition("=") for ln in env_txt.splitlines()))
        if not has_key:
            print("\n  Crie uma chave em https://aistudio.google.com/apikey")
            print("  Abra Sistema na Sexta e cole a chave para validar e salvar neste PC.")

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
