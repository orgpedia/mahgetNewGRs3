"""When this run started against its schedule slot, and the last week's slots against its runs.

GitHub starts scheduled runs when it has room: hours late under load, and some never (SPEC.md §8). This writes, for
the run's page: the slot this run is (the latest slot of its cron before GitHub made the run), how late it started,
and, over the last 7 days, how many slots there were and how many scheduled runs GitHub made (fewer runs: slots
dropped, or still to come). The slots are read from the workflow file itself. Only the standard library and `gh`.
Never fails the job: it only reports.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

IST = timezone(timedelta(hours=5, minutes=30))
WORKFLOW = Path(".github/workflows/mahgrs.yml")
LATE = timedelta(hours=2)


def parse(t: str) -> datetime:
    return datetime.fromisoformat(t.replace("Z", "+00:00"))


def days_of_week(field: str) -> set[int]:
    """A cron day-of-week field (0 or 7 Sunday, 1 Monday … 6 Saturday; lists and ranges)."""
    out: set[int] = set()
    for part in field.split(","):
        a, _, b = part.partition("-")
        out |= set(range(int(a), int(b or a) + 1))
    return {d % 7 for d in out}


def slots(cron: str, after: datetime, until: datetime) -> list[datetime]:
    """Every slot of a cron (minute hour * * day-of-week, UTC) in (after, until]."""
    minute, hour, _, _, dow = cron.split()
    days = days_of_week(dow)
    out, day = [], after.date()
    while day <= until.date():
        s = datetime(day.year, day.month, day.day, int(hour), int(minute), tzinfo=timezone.utc)
        if s.isoweekday() % 7 in days and after < s <= until:
            out.append(s)
        day += timedelta(days=1)
    return out


def show(t: datetime) -> str:
    return f"{t.astimezone(IST):%a %d %b %H:%M} IST ({t:%H:%M} UTC)"


def gh(path: str) -> dict:
    return json.loads(subprocess.run(["gh", "api", path], check=True, capture_output=True, text=True).stdout)


def main() -> None:
    repo, run_id = os.environ["GITHUB_REPOSITORY"], int(os.environ["GITHUB_RUN_ID"])
    event, cron = os.environ.get("GITHUB_EVENT_NAME", ""), os.environ.get("SCHEDULE", "")
    live = "\n".join(line for line in WORKFLOW.read_text(encoding="utf-8").splitlines()
                     if not line.lstrip().startswith("#"))  # a commented-out schedule is no schedule
    crons = re.findall(r'cron:\s*"([^"]+)"', live)
    created = parse(gh(f"repos/{repo}/actions/runs/{run_id}")["created_at"])
    lines, warn = [], False
    if event == "schedule" and cron:
        mine = slots(cron, created - timedelta(days=8), created)
        slot = mine[-1]
        late = created - slot
        warn = late > LATE
        lines.append(f"Slot {show(slot)} (`{cron}`); GitHub started this run at {show(created)}: "
                     f"**{late.total_seconds() / 3600:.1f} h late**.")
    else:
        lines.append(f"Started by `{event}` at {show(created)}; not a scheduled run.")
    since = os.environ.get("SCHEDULE_SINCE")  # when the schedule was switched on: no slots before it
    week = max(created - timedelta(days=7), parse(since)) if since else created - timedelta(days=7)
    if not crons:
        lines.append("No schedule in the workflow: runs are started by hand.")
    else:
        expected = sorted(s for c in crons for s in slots(c, week, created))
        runs = gh(f"repos/{repo}/actions/workflows/{WORKFLOW.name}/runs?event=schedule&per_page=30")["workflow_runs"]
        made = sorted(parse(r["created_at"]) for r in runs if week < parse(r["created_at"]) <= created)
        missing = len(expected) - len(made)
        warn = warn or missing != 0
        lines.append(f"Since {show(week)}: {len(expected)} slots, {len(made)} scheduled runs"
                     + (f": **{missing} slot(s) without a run** (dropped by GitHub, or still to come)." if missing > 0
                        else f": **{-missing} more run(s) than slots** (a slot run twice)." if missing < 0 else "."))
        if made:
            lines.append("Runs made: " + ", ".join(f"{t.astimezone(IST):%a %d %H:%M}" for t in made) + " IST.")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write("### When this run started\n\n" + "\n\n".join(lines) + "\n\n")
    text = " ".join(lines).replace("**", "").replace("`", "")
    print(f"::{'warning' if warn else 'notice'} title=Run timing::{text}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # it only reports: never the reason a job fails
        print(f"::notice title=Run timing::not worked out ({type(exc).__name__}: {exc})")
