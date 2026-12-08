"""config/settings.yml (SPEC.md §7.5): the limits of tries, the pauses, the windows, the 8-bit fonts."""

from __future__ import annotations

from dataclasses import dataclass, field, fields
from pathlib import Path

import yaml

SERVICES = ("download", "wayback", "archive")


@dataclass(frozen=True)
class Settings:
    download_attempts: int = 10
    wayback_attempts: int = 5
    archive_attempts: int = 3
    pause_seconds: tuple[float, float] = (1.0, 4.0)
    second_go_pause_seconds: float = 30
    circuit_breaker: int = 10
    timeout_seconds: float = 60
    daily_days: int = 7
    weekly_days: int = 60
    artifact_retention_days: int = 14
    wayback_reuse_days: int = 30
    wayback_poll_timeout_seconds: float = 600
    wayback_in_flight: int = 4
    archive_collection: str = "maharashtragr"
    archive_backoff_seconds: float = 3600
    legacy_fonts: tuple[str, ...] = field(default_factory=tuple)

    def attempts(self, service: str, override: int = 0) -> int:
        """The limit of tries for a service: MAX_ATTEMPTS for this run if given, else the file's."""
        if service not in SERVICES:
            raise ValueError(f"no limit of tries for {service!r}")
        return override or getattr(self, f"{service}_attempts")

    def is_legacy_font(self, font_name: str) -> bool:
        name = font_name.split("+", 1)[1] if "+" in font_name[:8] else font_name
        name = name.casefold()
        return any(name.startswith(prefix.casefold()) for prefix in self.legacy_fonts)


def load_settings(config_dir: str | Path = "config") -> Settings:
    path = Path(config_dir) / "settings.yml"
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}
    known = {f.name for f in fields(Settings)}
    unknown = set(raw or {}) - known
    if unknown:
        raise ValueError(f"{path}: unknown settings {sorted(unknown)}")
    values = dict(raw or {})
    if "pause_seconds" in values:
        low, high = values["pause_seconds"]
        if low < 1 or high < low:
            raise ValueError(f"{path}: pause_seconds must be [low, high] with 1 <= low <= high")
        values["pause_seconds"] = (float(low), float(high))
    if "legacy_fonts" in values:
        values["legacy_fonts"] = tuple(values["legacy_fonts"] or ())
    return Settings(**values)
