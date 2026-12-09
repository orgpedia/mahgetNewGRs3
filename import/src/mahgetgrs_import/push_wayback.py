"""``make wayback``: the Wayback Machine's capture of each GR's URL, with Save Page Now 2 (SPEC.md §5.5).

From cabsec2's ``wayback.py``. A GR is sent when it has no capture and no capture job open, has had fewer tries than
``wayback_attempts`` and was not tried today; ``--since``/``--until`` give the window by GR date; newest first. The
URL sent is the one the PDF was downloaded from (``url_fetched``), else the listed one. The Wayback Machine takes
the URL, not our file, so a GR whose download was empty or corrupt is sent too.

Jobs, not waits. A capture is submitted (``POST /save``) and its ``job_id`` written to waybackinfos at once
(``status: pending``); at most ``wayback_in_flight`` jobs are kept open, each asked about (``/save/status/<job_id>``)
until it is done. A job still open when the run ends stays ``pending`` and the next run asks again: a capture is
never submitted twice. ``--check``: before submitting, the Wayback Machine's index (CDX) is asked whether the URL was
captured with these bytes (its digest is our SHA-1 in base32); if so the capture is recorded, ``found_existing``.

Needs IA_ACCESS_KEY and IA_SECRET_KEY (.env). SPN2:
https://docs.google.com/document/d/1Nsv52MvSjbLb2PCpHlat0gkzw0EvtSgpKHu4mk0MnrA
"""

from __future__ import annotations

import time
from collections import Counter
from pathlib import Path

from mahgetgrs_import.lib.env import ia_keys
from mahgetgrs_import.lib.progress import Progress
from mahgetgrs_import.lib.infos import InfoStore, now_utc
from mahgetgrs_import.download import next_day_utc

SAVE_URL = "https://web.archive.org/save"
STATUS_URL = "https://web.archive.org/save/status/{job_id}"
CDX_URL = "https://web.archive.org/cdx/search/cdx"
ACCOUNT_DAILY = "error:too-many-daily-captures"   # the account's day is used up: stop submitting
URL_DAILY = "already captured"                    # ...unless the message is about this one URL
SESSION_LIMIT = "error:user-session-limit"        # too many jobs open: wait for some to finish
POLL_SECONDS = 10
SUBMIT_GAP_SECONDS = 5
BACKOFF_SECONDS = (60, 120, 300)                  # after a 429, before the next submit
CHECK_GAP_SECONDS = 1


class ServiceError(Exception):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


def _call(session, method: str, url: str, **kwargs) -> dict:
    import requests
    try:
        r = session.request(method, url, timeout=120, **kwargs)
    except requests.RequestException as exc:
        raise ServiceError(f"request failed: {exc}") from exc
    if r.status_code == 429 or r.status_code >= 500:
        raise ServiceError(f"HTTP {r.status_code}: {r.text[:200]}", r.status_code)
    try:
        return r.json()
    except ValueError as exc:
        raise ServiceError(f"HTTP {r.status_code} not JSON: {r.text[:200]}", r.status_code) from exc


def submit(session, url: str, reuse_days: int) -> dict:
    """POST /save: ``{"job_id": ...}``, or ``{"status": "error", "status_ext": ..., "message": ...}``."""
    return _call(session, "POST", SAVE_URL, data={"url": url, "capture_all": "1", "skip_first_archive": "1",
                                                  "if_not_archived_within": f"{reuse_days}d"})


def job_status(session, job_id: str) -> dict:
    return _call(session, "GET", STATUS_URL.format(job_id=job_id))


def find_capture(session, url: str, sha1: str, since: str = "") -> str:
    """The latest capture of ``url`` with these bytes (CDX digest = SHA-1 base32), from ``since`` (YYYYMMDD) if
    given: its timestamp, or ''."""
    params = {"url": url, "output": "json", "fl": "timestamp,digest", "filter": "statuscode:200"}
    if since:
        params["from"] = since
    r = session.get(CDX_URL, params=params, timeout=120)
    if r.status_code == 429 or r.status_code >= 500:
        raise ServiceError(f"CDX HTTP {r.status_code}", r.status_code)
    try:
        rows = r.json()[1:] if r.text.strip() else []
    except ValueError:
        return ""
    stamps = [t for t, digest in rows if not sha1 or digest == sha1]
    return max(stamps) if stamps else ""


def source_url(store: InfoStore, key: str) -> str:
    return store.get("downloadinfos", key).get("url_fetched") or store.get("urlinfos", key).get("source_url") or ""


def select(store: InfoStore, limit: int, since: str = "", until: str = "", now: str | None = None,
           force: bool = False) -> list[str]:
    now = now or now_utc()
    chosen = []
    for key, url in store.rows["urlinfos"].items():
        gr_date = url.get("record_date") or ""
        if gr_date < since or (until and gr_date >= until) or not source_url(store, key):
            continue
        wb = store.get("waybackinfos", key)
        if wb["status"] in ("success", "pending") or wb.get("attempts", 0) >= limit:
            continue
        if not force and (wb.get("next_attempt_after_utc") or "") > now:
            continue
        chosen.append(key)
    chosen.sort(key=lambda k: (store.get("urlinfos", k)["record_date"], k), reverse=True)
    return chosen


def open_jobs(store: InfoStore) -> list[str]:
    return sorted(k for k, wb in store.rows["waybackinfos"].items() if wb.get("status") == "pending" and wb.get("job_id"))


def captured(wb: dict, url: str, stamp: str, ts: str, found_existing: bool) -> None:
    wb.update(status="success", error="", url=f"https://web.archive.org/web/{stamp}/{url}", source=url,
              archive_time=f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:8]} {stamp[8:10]}:{stamp[10:12]}:{stamp[12:14]}",
              job_id=None, found_existing=found_existing, updated_at_utc=ts, next_attempt_after_utc=None)


def failed(wb: dict, reason: str, message: str, ts: str) -> None:
    wb.update(status="failed", job_id=None, error=f"{reason}: {message}".strip(": ")[:300], updated_at_utc=ts,
              next_attempt_after_utc=next_day_utc())


def run(infos_root: Path, settings, since: str = "", until: str = "", max_records: int = 0,
        budget_seconds: float = 0, max_attempts: int = 0, dry_run: bool = False, check: bool = False,
        force: bool = False, session=None, sleep=time.sleep) -> Counter:
    store = InfoStore(infos_root).load(kinds=("urlinfos", "downloadinfos", "waybackinfos"))
    limit = settings.attempts("wayback", max_attempts)
    queue = select(store, limit, since, until, force=force)
    if max_records:
        queue = queue[:max_records]
    jobs = open_jobs(store)
    counts: Counter = Counter(selected=len(queue))
    if jobs:
        counts["open jobs from before"] = len(jobs)
    print(f"wayback: {len(queue)} GRs to submit{' (index checked first)' if check else ''}, {len(jobs)} jobs open "
          f"from before; at most {settings.wayback_in_flight} at once", flush=True)
    if dry_run or not (queue or jobs):
        return counts
    if session is None:
        import requests
        access, secret = ia_keys()
        session = requests.Session()
        session.headers.update({"Accept": "application/json", "Authorization": f"LOW {access}:{secret}"})
    deadline = time.monotonic() + budget_seconds if budget_seconds else None
    spent = lambda: deadline is not None and time.monotonic() > deadline  # noqa: E731
    sha1 = lambda key: store.get("downloadinfos", key).get("sha1") or ""  # noqa: E731
    saves = 0
    total = len(queue) + len(jobs)
    progress = Progress("wayback", total, ("captured", "in the index already", "captured today already", "failed"))
    finished = lambda: sum(counts[k] for k in ("captured", "in the index already", "captured today already",  # noqa: E731
                                               "failed"))
    extra = lambda: f"open {len(started)} | queued {len(queue)}"  # noqa: E731
    started: dict = {}

    def say(message: str) -> None:
        progress.say(finished(), counts, message, extra())

    def record(key: str, wb: dict, note: str) -> None:
        nonlocal saves
        store.put("waybackinfos", wb)
        saves += 1
        if saves % 20 == 0:
            store.save()
            say(f"(saved infos after {saves} changes)")
        say(f"{key}: {note}")

    try:
        if check:  # what the index has already is recorded, not submitted
            left = []
            say(f"asking the Wayback index about {len(queue)} GRs first")
            for n, key in enumerate(queue, 1):
                if spent():
                    left.append(key)
                    continue
                try:
                    stamp = find_capture(session, source_url(store, key), sha1(key))
                except Exception:
                    stamp = ""
                if stamp:
                    wb = store.get("waybackinfos", key)
                    captured(wb, source_url(store, key), stamp, now_utc(), True)
                    record(key, wb, f"in the index already {stamp}")
                    counts["in the index already"] += 1
                else:
                    left.append(key)
                if n % 50 == 0:
                    say(f"index checked {n}/{len(queue)}")
                sleep(CHECK_GAP_SECONDS)
            say(f"index check done: {counts['in the index already']} found, {len(left)} to submit")
            queue = left

        started.update({k: time.time() for k in jobs})
        backoff, stop_submitting, failures_in_a_row, next_submit = 0, False, 0, 0.0
        while queue or started:
            if spent() and queue:
                counts["left for the next run (budget spent)"] = len(queue)
                say(f"budget spent: {len(queue)} GRs left for the next run; finishing {len(started)} open jobs")
                queue = []
            while queue and not stop_submitting and len(started) < settings.wayback_in_flight and time.time() >= next_submit:
                key = queue.pop(0)
                wb, url, ts = store.get("waybackinfos", key), source_url(store, key), now_utc()
                try:
                    body = submit(session, url, settings.wayback_reuse_days)
                except ServiceError as exc:
                    if exc.status == 429:  # too many requests: the same GR again after a wait, not a try
                        queue.insert(0, key)
                        wait = BACKOFF_SECONDS[min(backoff, len(BACKOFF_SECONDS) - 1)]
                        next_submit = time.time() + wait
                        backoff += 1
                        counts["waits (429)"] += 1
                        say(f"too many requests (429): waiting {wait} s before submitting {key} again")
                        break
                    failures_in_a_row += 1
                    wb["attempts"] = wb.get("attempts", 0) + 1
                    failed(wb, "service_failure", str(exc), ts)
                    record(key, wb, f"failed {wb['error']}")
                    counts["failed"] += 1
                    if failures_in_a_row >= settings.circuit_breaker:
                        counts["stopped: the service failed in a row"] += 1
                        say(f"STOPPED submitting: {failures_in_a_row} failures in a row; finishing open jobs")
                        stop_submitting = True
                    continue
                backoff, failures_in_a_row = 0, 0
                if body.get("job_id"):
                    wb.update(attempts=wb.get("attempts", 0) + 1, source=url, job_id=body["job_id"], status="pending",
                              error="", submitted_at_utc=ts, updated_at_utc=ts, next_attempt_after_utc=None)
                    record(key, wb, f"submitted {body['job_id']}")
                    started[key] = time.time()
                    counts["submitted"] += 1
                    next_submit = time.time() + SUBMIT_GAP_SECONDS
                    continue
                ext, message = body.get("status_ext", "error"), body.get("message", "")
                if ext == SESSION_LIMIT:  # too many open: wait for ours to finish; not a try
                    queue.insert(0, key)
                    next_submit = time.time() + (POLL_SECONDS if started else BACKOFF_SECONDS[0])
                    counts["waits (session limit)"] += 1
                    say("Save Page Now: too many captures open; waiting for ours to finish")
                    break
                if ext == ACCOUNT_DAILY and URL_DAILY in message:  # this URL was captured today: find that capture
                    try:
                        stamp = find_capture(session, url, sha1(key), since=time.strftime("%Y%m%d", time.gmtime()))
                    except Exception:
                        stamp = ""
                    if stamp:
                        captured(wb, url, stamp, ts, True)
                        record(key, wb, f"captured today already {stamp}")
                        counts["captured today already"] += 1
                        continue
                wb["attempts"] = wb.get("attempts", 0) + 1
                failed(wb, ext, message, ts)
                record(key, wb, f"failed {wb['error']}")
                counts["failed"] += 1
                if ext == ACCOUNT_DAILY and URL_DAILY not in message:
                    counts["stopped submitting: Save Page Now's daily limit"] += 1
                    say("STOPPED submitting: Save Page Now's daily limit reached; finishing open jobs")
                    stop_submitting = True
            if stop_submitting:
                queue = []
            if not started:
                if queue:
                    sleep(max(0.0, next_submit - time.time()))
                continue
            sleep(POLL_SECONDS)
            progress.beat(finished(), counts, extra())
            for key in list(started):
                wb, ts = store.get("waybackinfos", key), now_utc()
                try:
                    st = job_status(session, wb["job_id"])
                except ServiceError:
                    st = {"status": "pending"}  # asked again next round
                if st.get("status") == "success" and st.get("timestamp"):
                    captured(wb, wb.get("source") or source_url(store, key), st["timestamp"], ts, False)
                    record(key, wb, f"captured {wb['url']}")
                    counts["captured"] += 1
                    del started[key]
                elif st.get("status") == "error":
                    failed(wb, st.get("status_ext", "error"), st.get("message", ""), ts)
                    record(key, wb, f"failed {wb['error']}")
                    counts["failed"] += 1
                    del started[key]
                elif time.time() - started[key] > settings.wayback_poll_timeout_seconds:
                    counts["still open (asked again next run)"] += 1
                    say(f"{key}: job {wb['job_id']} still open after {settings.wayback_poll_timeout_seconds} s; "
                        "asked again next run")
                    del started[key]
            if spent() and not queue and started:
                counts["still open (asked again next run)"] += len(started)
                break
    finally:  # Ctrl-C too: captures and open jobs are recorded
        counts["files written"] = store.save()
    say("done")
    return counts
