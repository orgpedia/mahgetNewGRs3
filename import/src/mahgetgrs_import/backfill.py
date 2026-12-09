"""``make backfill``: the GRs older than the weekly window with no PDF anywhere, from the GR site (SPEC.md §8.4).

Run by hand, never while the daily or weekly job runs. ``download`` of every GR dated before the weekly window
(today less ``weekly_days``, 21) that is not on HuggingFace (or is there empty or corrupt, to come off) and has no
PDF here: newest first, a try a GR a day, under ``download_attempts``, with the pause of every download; then
``pdfinfo`` of what came. A run stops cleanly at its budget, and the next goes on.
"""

from __future__ import annotations

from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from mahgetgrs_import import download, pdfinfo
from mahgetgrs_import.lib.settings import Settings


def window_start(settings: Settings, today: date | None = None) -> str:
    """The first day of the weekly window: the backfill takes the GRs dated before it."""
    return ((today or date.today()) - timedelta(days=settings.weekly_days)).isoformat()


def run(infos_root: Path, pdfs_root: Path, settings: Settings, max_records: int = 0, budget_seconds: float = 0,
        max_attempts: int = 0, dry_run: bool = False) -> Counter:
    until = window_start(settings)
    counts = Counter()
    for key, value in download.run(infos_root, pdfs_root, settings, since="", max_records=max_records,
                                   budget_seconds=budget_seconds, max_attempts=max_attempts, dry_run=dry_run,
                                   until=until).items():
        counts[f"download: {key}"] = value
    if not dry_run:
        for key, value in pdfinfo.run(infos_root, pdfs_root, until=until).items():
            counts[f"pdfinfo: {key}"] = value
    return counts
