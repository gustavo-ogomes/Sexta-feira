import asyncio

import pytest

from sexta.security.paths import PathGuard, PathPolicyError
from sexta.security.permissions import PermissionManager
from sexta.tools.base import Confirmation, RiskLevel


def test_path_guard_limits(tmp_path):
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    (home / "docs").mkdir()
    (home / "docs" / "a.txt").write_text("x")
    g = PathGuard([str(home)])
    assert g.check(home / "docs" / "a.txt") == (home / "docs" / "a.txt").resolve()
    with pytest.raises(PathPolicyError):
        g.check(tmp_path / "outside.txt")
    with pytest.raises(PathPolicyError):
        g.check(home / "docs" / ".." / ".." / "outside.txt")       # escapar com ..
    with pytest.raises(PathPolicyError):
        g.check(home / ".env")
    with pytest.raises(PathPolicyError):
        g.check(home / ".ssh" / "id_rsa")
    with pytest.raises(PathPolicyError):
        g.check(home / "docs" / "virus.exe", write=True)
    with pytest.raises(PathPolicyError):
        g.check(home, write=True)
    with pytest.raises(PathPolicyError):
        g.check("relativo/a.txt")


def test_symlink_escape(tmp_path):
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    secret = tmp_path / "secret"
    secret.mkdir()
    (home / "link").symlink_to(secret, target_is_directory=True)
    g = PathGuard([str(home)])
    with pytest.raises(PathPolicyError):
        g.check(home / "link" / "x.txt")


def _conf():
    return Confirmation("t", "op")


async def test_policy_levels(bus):
    pm = PermissionManager(bus, timeout=0.3)
    assert (await pm.authorize("x", {}, RiskLevel.READ, _conf())).allowed
    assert (await pm.authorize("x", {}, RiskLevel.LOW, _conf())).allowed
    assert not (await pm.authorize("x", {}, RiskLevel.FORBIDDEN, _conf())).allowed
    d = await pm.authorize("x", {}, RiskLevel.MEDIUM, _conf())        # sem resposta → negado por padrão
    assert not d.allowed and "expirou" in d.reason
    d = await pm.authorize("x", {}, RiskLevel.LOW, _conf(), tainted=True)  # contaminado → pede confirmação
    assert not d.allowed


async def test_click_approval_and_voice_rules(bus):
    pm = PermissionManager(bus, timeout=2)
    seen = []
    bus.subscribe("confirm.request", lambda t, d: seen.append(d))

    async def approve_later(via, risk_high):
        await asyncio.sleep(0.05)
        cid = seen[-1]["id"]
        if risk_high:
            assert not pm.resolve(cid, True, via="voice")             # alto risco não aceita voz
        assert pm.resolve(cid, True, via=via)

    t = asyncio.create_task(approve_later("click", True))
    d = await pm.authorize("delete_file", {"path": "/a"}, RiskLevel.HIGH, _conf())
    await t
    assert d.allowed and d.confirmed_by == "click"

    t = asyncio.create_task(approve_later("voice", False))
    d = await pm.authorize("close_app", {"name": "x"}, RiskLevel.MEDIUM, _conf())
    await t
    assert d.allowed and d.confirmed_by == "voice"
    assert not pm.pending


async def test_args_mutation_rejected(bus):
    pm = PermissionManager(bus, timeout=2)
    args = {"path": "/a"}
    seen = []
    bus.subscribe("confirm.request", lambda t, d: seen.append(d))

    async def mutate():
        await asyncio.sleep(0.05)
        args["path"] = "/b"                                          # troca o alvo depois de exibido
        pm.resolve(seen[-1]["id"], True)

    t = asyncio.create_task(mutate())
    d = await pm.authorize("delete_file", args, RiskLevel.HIGH, _conf())
    await t
    assert not d.allowed


async def test_cancel_denies(bus):
    pm = PermissionManager(bus, timeout=5)
    cancel = asyncio.Event()
    asyncio.get_running_loop().call_later(0.05, cancel.set)
    d = await pm.authorize("x", {}, RiskLevel.HIGH, _conf(), cancel=cancel)
    assert not d.allowed and "interrompida" in d.reason


def test_obsidian_internal_folders_blocked(tmp_path):
    import pytest
    from sexta.security.paths import PathGuard, PathPolicyError
    root = tmp_path / "vault"; (root / ".obsidian").mkdir(parents=True)
    g = PathGuard([str(root)])
    with pytest.raises(PathPolicyError):
        g.check(str(root / ".obsidian" / "workspace.json"))


async def test_cancelled_confirmation_denies_cleanly(bus):
    """Cancelar a tarefa (ex.: encerrar o app) com uma confirmação aberta nega e limpa, sem erro mascarado."""
    pm = PermissionManager(bus, timeout=30)
    resolved = []
    bus.subscribe("confirm.resolved", lambda t, d: resolved.append(d))
    task = asyncio.create_task(pm.authorize("close_app", {"name": "x"}, RiskLevel.MEDIUM, _conf()))
    await asyncio.sleep(0.05)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert not pm.pending
    assert resolved and resolved[-1]["approved"] is False
