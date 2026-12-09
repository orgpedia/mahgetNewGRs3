"""``.env`` at the repository's top (not in git): the keys the services need, read into the environment."""

from __future__ import annotations

import os
from pathlib import Path


def load_env(path: Path = Path(".env")) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        os.environ.setdefault(name.strip(), value.strip().strip('"').strip("'"))


def ia_keys() -> tuple[str, str]:
    """IA_ACCESS_KEY and IA_SECRET_KEY, for archive.org and Save Page Now."""
    load_env()
    access, secret = os.environ.get("IA_ACCESS_KEY", ""), os.environ.get("IA_SECRET_KEY", "")
    if not access or not secret:
        raise SystemExit("IA_ACCESS_KEY and IA_SECRET_KEY are needed (.env at the repository's top)")
    return access, secret
