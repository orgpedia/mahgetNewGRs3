"""import/config/settings.yml (SPEC.md §7.5), in the shape of import.md 1.2 §I7d: the shared settings at the top, a
block for the publisher, the crawl, the Wayback Machine, archive.org and pdfinfo. Read into one flat ``Settings``, so
the programs keep their names (``wayback.reuse_days`` is ``wayback_reuse_days``)."""

from __future__ import annotations

from dataclasses import dataclass, field, fields
from pathlib import Path

import yaml

SERVICES = ("download", "wayback", "archive")


@dataclass(frozen=True)
class Settings:
    domains: str = "depts.yml"
    layout: str = "zips"
    dataset: str = "Orgpedia/mahGRs"
    site: str = "https://gr.maharashtra.gov.in"
    year_folders: dict[str, str] = field(default_factory=dict)  # {"2027": "mahgr2027"}: one folder for a year's GRs
    download_attempts: int = 10
    download_404_attempts: int = 3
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
    crawl_stop_known: int = 2
    archive_enabled: bool = True
    archive_identifier_prefix: str = "in.gov.maharashtra.gr."
    archive_collection: str = "maharashtragr"
    archive_backoff_seconds: float = 3600
    legacy_fonts: tuple[str, ...] = field(default_factory=tuple)

    def attempts(self, service: str, override: int = 0) -> int:
        """The limit of tries for a service: MAX_ATTEMPTS for this run if given, else the file's."""
        if service not in SERVICES:
            raise ValueError(f"no limit of tries for {service!r}")
        return override or getattr(self, f"{service}_attempts")

    def attempts_404(self, override: int = 0) -> int:
        """The limit of download tries for a GR the site last answered 404: MAX_ATTEMPTS for this run if given."""
        return override or min(self.download_404_attempts, self.download_attempts)

    def folder_for(self, dept: str, year: str) -> str:
        """Where a new GR is filed: its year's one folder (``year_folders``) if it has one, else its department's.
        A GR whose department is not known waits under ``unknown`` whatever its year."""
        return dept if dept == "unknown" else self.year_folders.get(str(year), dept)

    def is_legacy_font(self, font_name: str) -> bool:
        name = font_name.split("+", 1)[1] if "+" in font_name[:8] else font_name
        name = name.casefold()
        return any(name.startswith(prefix.casefold()) for prefix in self.legacy_fonts)


# The blocks of settings.yml and the flat names their keys are read into. A key of the publisher's block not named
# here is the publisher's own, kept in the file for people and for code that reads it there.
BLOCKS = {
    "publisher": {"site": "site"},
    "crawl": {"stop_known": "crawl_stop_known"},
    "wayback": {"reuse_days": "wayback_reuse_days", "max_wait_minutes": "wayback_poll_timeout_seconds",
                "in_flight": "wayback_in_flight"},
    "archive": {"enabled": "archive_enabled", "identifier_prefix": "archive_identifier_prefix",
                "collection": "archive_collection", "backoff_seconds": "archive_backoff_seconds"},
    "pdfinfo": {"legacy_fonts": "legacy_fonts"},
}
OPEN_BLOCKS = {"publisher"}


def load_settings(config_dir: str | Path = "import/config") -> Settings:
    path = Path(config_dir) / "settings.yml"
    raw = dict(yaml.safe_load(path.read_text(encoding="utf-8")) or {}) if path.exists() else {}
    values: dict = {}
    for block, names in BLOCKS.items():
        for key, value in (raw.pop(block, None) or {}).items():
            if key in names:
                values[names[key]] = value * 60 if key == "max_wait_minutes" else value
            elif block not in OPEN_BLOCKS:
                raise ValueError(f"{path}: unknown setting {block}.{key}")
    known = {f.name for f in fields(Settings)} - {name for names in BLOCKS.values() for name in names.values()}
    unknown = set(raw) - known
    if unknown:
        raise ValueError(f"{path}: unknown settings {sorted(unknown)} (blocks: {sorted(BLOCKS)})")
    values.update(raw)
    if "pause_seconds" in values:
        low, high = values["pause_seconds"]
        if low < 1 or high < low:
            raise ValueError(f"{path}: pause_seconds must be [low, high] with 1 <= low <= high")
        values["pause_seconds"] = (float(low), float(high))
    if "legacy_fonts" in values:
        values["legacy_fonts"] = tuple(values["legacy_fonts"] or ())
    if not isinstance(values.get("archive_enabled", True), bool):
        raise ValueError(f"{path}: archive.enabled must be true or false")
    return Settings(**values)
