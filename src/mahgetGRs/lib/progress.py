"""One status line for long runs: done/total, counts, elapsed, ETA (IST clock)."""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))


def _hms(seconds: float) -> str:
    seconds = int(max(0, seconds))
    return f"{seconds // 3600}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}"


class Progress:
    def __init__(self, name: str, total: int, shown: tuple[str, ...], offset: int = 0):
        """``offset``: done before this run (a resumed crawl), left out of the pace."""
        self.name, self.total, self.shown, self.offset = name, total, shown, offset
        self.start = time.monotonic()
        self.last_beat = self.start

    def line(self, done: int, counts, extra: str = "") -> str:
        elapsed = time.monotonic() - self.start
        parts = [f"{done}/{self.total}"] + [f"{k} {counts.get(k, 0)}" for i, k in enumerate(self.shown)
                                             if i < 1 or k == "failed" or counts.get(k)]
        if extra:
            parts.append(extra)
        parts.append(f"elapsed {_hms(elapsed)}")
        if self.offset < done < self.total:
            left = elapsed / (done - self.offset) * (self.total - done)
            eta = datetime.now(IST) + timedelta(seconds=left)
            parts.append(f"ETA {eta:%H:%M} IST ({_hms(left)} left)")
        return f"{self.name} [{' | '.join(parts)}]"

    def say(self, done: int, counts, message: str = "", extra: str = "") -> None:
        print(self.line(done, counts, extra) + (f" {message}" if message else ""), flush=True)
        self.last_beat = time.monotonic()

    def beat(self, done: int, counts, extra: str = "", every: float = 60) -> None:
        """A line at least every minute, so a quiet wait still shows the run is alive."""
        if time.monotonic() - self.last_beat >= every:
            self.say(done, counts, "still working", extra)
