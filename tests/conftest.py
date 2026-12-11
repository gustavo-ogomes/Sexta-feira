import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sexta.config import Settings, load_settings  # noqa: E402
from sexta.core.events import EventBus  # noqa: E402
from sexta.memory.store import MemoryStore  # noqa: E402


@pytest.fixture
def settings(tmp_path) -> Settings:
    s = load_settings(ROOT, user_file=tmp_path / "none.toml")
    s.security.allowed_roots = [str(tmp_path / "home")]
    (tmp_path / "home").mkdir()
    s.security.confirm_timeout_seconds = 2
    s.memory.db_path = str(tmp_path / "test.db")
    s.tts.provider, s.tts.fallback = "null", []      # testes não usam motores de voz reais
    s.obsidian.brain_path = str(tmp_path / "cerebro")
    s.obsidian.index_path = str(tmp_path / "vault_index.db")
    s.obsidian.vault_path = ""
    return s


@pytest.fixture
def memory(tmp_path) -> MemoryStore:
    m = MemoryStore(tmp_path / "mem.db")
    yield m
    m.close()


@pytest.fixture
def bus() -> EventBus:
    return EventBus()
