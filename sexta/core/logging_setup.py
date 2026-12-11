from __future__ import annotations

import logging
import logging.handlers
from pathlib import Path


class _RedactFilter(logging.Filter):
    """Remove valores que parecem chaves de API dos logs."""

    import re as _re

    _pat = _re.compile(r"(sk-[A-Za-z0-9_\-]{12,}|gsk_[A-Za-z0-9]{12,}|AIza[0-9A-Za-z_\-]{20,}|Bearer\s+[A-Za-z0-9._\-]{12,})")

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = self._pat.sub("[REDACTED]", record.msg)
        return True


def setup_logging(level: str, log_dir: Path) -> None:
    log_dir.mkdir(parents=True, exist_ok=True)
    root = logging.getLogger()
    root.setLevel(level.upper())
    for h in list(root.handlers):
        root.removeHandler(h)
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s")
    fh = logging.handlers.RotatingFileHandler(log_dir / "sexta.log", maxBytes=2_000_000, backupCount=5,
                                              encoding="utf-8")
    fh.setFormatter(fmt)
    fh.addFilter(_RedactFilter())
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    sh.addFilter(_RedactFilter())
    root.addHandler(fh)
    root.addHandler(sh)
    for noisy in ("aiohttp.access", "urllib3", "asyncio", "PIL", "comtypes"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
