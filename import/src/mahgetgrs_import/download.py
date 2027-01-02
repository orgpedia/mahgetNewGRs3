"""``make download``: the missing PDFs from the GR site, a try a GR a day (SPEC.md §5.3).

A GR is fetched when it is not on HuggingFace, has no PDF here, has had fewer tries than ``download_attempts``
(``config/settings.yml``; ``--max-attempts`` for one run) and was not tried today. Newest first. One whose last answer
was a 404 stops sooner, at ``download_404_attempts`` tries: the site has no such file.

A try: a random pause (``pause_seconds``) before each request; the URL as listed, then, on a 404 or a page that is
not a file (an old link the new site sends to its listing), the new site's ``/gr/<record_key>/mr`` and
``/gr/<record_key>/en`` (December 27, 2026: the old ``/Site/Upload/…/English/<code>.pdf`` links lead to ``/en``, which
GRs since December 24 lack); if that fails, one second go after ``second_go_pause_seconds``. Every try counts, whatever its outcome, and the GR waits
for the next day. **Each file is checked as it comes** (``lib/filecheck.py``, import.md 1.2 §I4a, §I7 rule 4): its
type from its first bytes, then opened by type: ``valid``, ``empty`` or ``corrupt``, recorded as ``pdf_check`` with
its size and SHA-1. Only a valid file is kept, as ``<record_key>.pdf`` (``.<ext>`` with ``format`` for one that is
not a PDF; through ``.part``); an empty or corrupt one is not kept, and is a failed try. ``pdfinfo`` decides
nothing. Infos saved every 50 GRs; the run stops when the site fails ``circuit_breaker`` times in a row.
"""

from __future__ import annotations

import random
import time
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from mahgetgrs_import.lib.filecheck import check as check_file
from mahgetgrs_import.lib.hashes import sha1_b32_bytes
from mahgetgrs_import.lib.infos import folder_of, InfoStore, is_record_key, now_utc, on_hf, partition_month
from mahgetgrs_import.lib.settings import Settings

USER_AGENT = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
SITE = "https://gr.maharashtra.gov.in/gr/"
SAVE_EVERY = 50
IST = timezone(timedelta(hours=5, minutes=30))


def candidate_urls(source_url: str, key: str) -> list[str]:
    """The URL as listed, then the new site's links for the GR: Marathi (every GR has it), English."""
    urls = [source_url] if source_url else []
    for url in (f"{SITE}{key}/mr", f"{SITE}{key}/en"):
        if url not in urls:
            urls.append(url)
    return urls


def is_page(content: bytes | None) -> bool:
    """An HTML page where a file was asked for: the new site sends an old link it cannot match to its listing."""
    return bool(content) and content.lstrip()[:1] == b"<"


def next_day_utc(now: datetime | None = None) -> str:
    """The start of tomorrow in India, in UTC: a GR tried today waits for it."""
    now = (now or datetime.now(timezone.utc)).astimezone(IST)
    tomorrow = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return tomorrow.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _fetch(url: str, settings: Settings) -> tuple[int | None, bytes | None, str]:
    time.sleep(random.uniform(*settings.pause_seconds))
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/pdf,*/*"})
    try:
        with urllib.request.urlopen(request, timeout=settings.timeout_seconds) as response:
            return int(getattr(response, "status", 200)), response.read(), ""
    except urllib.error.HTTPError as exc:
        return int(exc.code), None, f"http {exc.code}"
    except urllib.error.URLError as exc:
        return None, None, f"url error: {exc.reason}"
    except TimeoutError:
        return None, None, "timeout"
    except Exception as exc:  # one GR never stops the run
        return None, None, f"{type(exc).__name__}: {exc}"


def _one_go(source_url: str, key: str, settings: Settings) -> tuple[int | None, bytes | None, str, str]:
    status, content, error, fetched = None, None, "", ""
    for url in candidate_urls(source_url, key):
        status, content, error = _fetch(url, settings)
        fetched = url
        if status == 200 and is_page(content):
            status, content, error = 404, None, "a page, not a file"
        if status != 404:
            break
    return status, content, error, fetched


def first_look(content: bytes) -> str:
    """'empty', 'corrupt', or '' (a PDF by its first bytes; pdfinfo decides whether it is valid)."""
    if len(content) == 0:
        return "empty"
    if content[:5] != b"%PDF-":
        return "corrupt"
    return ""


def pdf_path(pdfs_root: Path, url: dict, key: str, ext: str = "pdf") -> Path:
    """Always ``<record_key>.<ext>``, whatever the URL's name holds (dots, '…', spaces, Devanagari)."""
    if not is_record_key(key):
        raise ValueError(f"record_key {key!r} is not all digits")
    return pdfs_root / folder_of(url) / partition_month(url["record_date"]) / f"{key}.{ext}"


def no_such_file(dl: dict) -> bool:
    """The last try's answer was a 404 (the infos brought from mahgetGR have only its error, "http_404")."""
    return dl.get("status") == "failed" and (dl.get("http_status") == 404 or dl.get("error") in ("http 404", "http_404"))


def select(store: InfoStore, pdfs_root: Path, since: str, limit: int, now: str | None = None,
           until: str = "", limit_404: int = 0) -> list[str]:
    """GRs dated from `since` (and before `until`, if given) with no PDF on HuggingFace or here, under the limit
    (`limit_404`, if given, for one last answered 404), not tried today; newest first."""
    now = now or now_utc()
    chosen = []
    for key, url in store.rows["urlinfos"].items():
        gr_date = url.get("record_date") or ""
        if gr_date < since or (until and gr_date >= until):
            continue
        if on_hf(store.get("hfinfos", key)):
            continue
        dl = store.get("downloadinfos", key)
        if dl["status"] == "success" and pdf_path(pdfs_root, url, key).exists():
            continue
        if dl.get("attempts", 0) >= (limit_404 if limit_404 and no_such_file(dl) else limit):
            continue
        if dl.get("next_attempt_after_utc") and dl["next_attempt_after_utc"] > now:
            continue
        chosen.append(key)
    chosen.sort(key=lambda k: (store.get("urlinfos", k)["record_date"], k), reverse=True)
    return chosen


def run(infos_root: Path, pdfs_root: Path, settings: Settings, since: str, max_records: int = 0,
        budget_seconds: float = 0, max_attempts: int = 0, dry_run: bool = False, until: str = "") -> Counter:
    store = InfoStore(infos_root).load(kinds=("urlinfos", "downloadinfos", "hfinfos"))
    limit = settings.attempts("download", max_attempts)
    limit_404 = settings.attempts_404(max_attempts)
    keys = select(store, pdfs_root, since, limit, until=until, limit_404=limit_404)
    if max_records:
        keys = keys[:max_records]
    counts: Counter = Counter(selected=len(keys))
    window = f"from {since or 'the start'}" + (f" to before {until}" if until else "")
    print(f"download: {len(keys)} GRs {window}, newest first, fewer than {limit} tries "
          f"({limit_404} if the site answered 404)", flush=True)
    if dry_run:
        return counts

    deadline = time.monotonic() + budget_seconds if budget_seconds else None
    failures_in_a_row = 0
    for done, key in enumerate(keys, 1):
        if deadline is not None and time.monotonic() > deadline:
            counts["left for the next run (budget spent)"] = len(keys) - done + 1
            break
        url = store.get("urlinfos", key)
        dl = store.get("downloadinfos", key)

        status, content, error, fetched = _one_go(url.get("source_url", ""), key, settings)
        if not (status == 200 and content is not None):
            time.sleep(settings.second_go_pause_seconds)
            status, content, error, fetched = _one_go(url.get("source_url", ""), key, settings)

        ts = now_utc()
        dl.update(attempts=dl.get("attempts", 0) + 1, http_status=status, url_fetched=fetched,
                  next_attempt_after_utc=None, updated_at_utc=ts, source="gr.maharashtra.gov.in")
        dl.pop("sha256", None)
        got = status == 200 and content is not None
        pdf_check, fmt = check_file(content) if got else ("", "")
        if got:
            dl.update(size=len(content), sha1=sha1_b32_bytes(content), downloaded_at_utc=ts, pdf_check=pdf_check)
            dl.pop("format", None)
        if pdf_check == "valid":
            if fmt != "pdf":
                dl["format"] = fmt
                counts[f"downloaded: {fmt}"] += 1
            target = pdf_path(pdfs_root, url, key, fmt)
            target.parent.mkdir(parents=True, exist_ok=True)
            part = target.with_name(target.name + ".part")
            part.write_bytes(content)
            part.replace(target)
            dl.update(status="success", error="")
            dl.pop("note", None)
            counts["downloaded"] += 1
            failures_in_a_row = 0
            outcome = f"ok {fmt} {len(content) // 1024} KB"
        else:
            if pdf_check:
                error = pdf_check
            dl.update(status="failed", error=error, next_attempt_after_utc=next_day_utc())
            counts["failed"] += 1
            counts[f"failed: {error[:40]}"] += 1
            failures_in_a_row = 0 if status in (200, 404) else failures_in_a_row + 1
            outcome = f"failed: {error}"
        store.put("downloadinfos", dl)
        print(f"[{done}/{len(keys)}] {url['record_date']} {url['department_code']} {key}: {outcome} "
              f"(try {dl['attempts']} of {limit})", flush=True)
        if done % SAVE_EVERY == 0:
            store.save()
        if failures_in_a_row >= settings.circuit_breaker:
            counts["stopped: the site failed in a row"] += 1
            print(f"download: the site failed {failures_in_a_row} times in a row; stopping (run again later)", flush=True)
            break
    counts["files written"] = store.save()
    return counts
