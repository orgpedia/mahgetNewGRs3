"""``make download``: the PDFs of GRs neither on HuggingFace nor here, from the GR site (SPEC.md §5.3).

Newest first. Before every request a random pause of 1 to 4 seconds, so the site is never pressed. The URL as
the listing gave it is tried first (some end in dots, ``<code>....pdf``), then the plain ``<code>.pdf`` if the
first answers 404. A file is kept only if it is a PDF (``%PDF-``, over 1 KB): written to ``.part``, then renamed.
Each outcome goes into downloadinfos; the infos are saved every 50 GRs and at the end, so a run stopped at any
point loses at most those. Stops by itself if the site fails ten times in a row (SPEC.md §7.2).
"""

from __future__ import annotations

import hashlib
import random
import re
import time
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from mahgetGRs.lib.infos import InfoStore, now_utc, partition_month

USER_AGENT = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
PAUSE_SECONDS = (1.0, 4.0)
TIMEOUT_SECONDS = 60
MIN_PDF_BYTES = 1024
MAX_ATTEMPTS = 5
BACKOFF_HOURS = (1, 6, 24, 72, 168)
SAVE_EVERY = 50
CIRCUIT_BREAKER = 10  # failures in a row other than 404: the site is taken as down
TRAILING_DOTS_RE = re.compile(r"(?:\.|%E2%80%A6|…)+\.pdf$", re.IGNORECASE)


def candidate_urls(source_url: str, key: str) -> list[str]:
    urls = [source_url] if source_url else []
    plain = TRAILING_DOTS_RE.sub(".pdf", source_url) if source_url else ""
    if not plain or key not in plain:
        plain = f"https://gr.maharashtra.gov.in/Site/Upload/Government%20Resolutions/English/{key}.pdf"
    if plain not in urls:
        urls.append(plain)
    return urls


def _fetch(url: str) -> tuple[int | None, bytes | None, str]:
    time.sleep(random.uniform(*PAUSE_SECONDS))
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/pdf,*/*"})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return int(getattr(response, "status", 200)), response.read(), ""
    except urllib.error.HTTPError as exc:
        return int(exc.code), None, f"http {exc.code}"
    except urllib.error.URLError as exc:
        return None, None, f"url error: {exc.reason}"
    except TimeoutError:
        return None, None, "timeout"
    except Exception as exc:  # one GR never stops the run
        return None, None, f"{type(exc).__name__}: {exc}"


def select(store: InfoStore, pdfs_root: Path, since: str, retry: bool) -> list[str]:
    now = now_utc()
    chosen = []
    for key, url in store.rows["urlinfos"].items():
        if (url.get("gr_date") or "") < since:
            continue
        if store.get("hfinfos", key)["status"] == "success":
            continue
        dl = store.get("downloadinfos", key)
        path = pdfs_root / url["department_code"] / partition_month(url["gr_date"]) / f"{key}.pdf"
        if dl["status"] == "success" and path.exists():
            continue
        if not retry:
            if dl.get("attempts", 0) >= MAX_ATTEMPTS:
                continue
            if dl.get("next_attempt_after_utc") and dl["next_attempt_after_utc"] > now:
                continue
        chosen.append(key)
    chosen.sort(key=lambda k: (store.get("urlinfos", k)["gr_date"], k), reverse=True)
    return chosen


def run(infos_root: Path, pdfs_root: Path, since: str, max_records: int = 0, budget_seconds: float = 0,
        retry: bool = False, dry_run: bool = False) -> Counter:
    store = InfoStore(infos_root).load(kinds=("urlinfos", "downloadinfos", "hfinfos"))
    keys = select(store, pdfs_root, since, retry)
    if max_records:
        keys = keys[:max_records]
    counts: Counter = Counter(selected=len(keys))
    print(f"download: {len(keys)} GRs from {since}, newest first", flush=True)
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
        dest = pdfs_root / url["department_code"] / partition_month(url["gr_date"]) / f"{key}.pdf"
        status, content, error, fetched = None, None, "", ""
        for candidate in candidate_urls(url.get("source_url", ""), key):
            status, content, error = _fetch(candidate)
            fetched = candidate
            if status != 404:
                break
        ts = now_utc()
        dl["attempts"] = dl.get("attempts", 0) + 1
        dl.update(http_status=status, url_fetched=fetched, updated_at_utc=ts)
        if content is not None and status == 200 and content[:5] == b"%PDF-" and len(content) >= MIN_PDF_BYTES:
            dest.parent.mkdir(parents=True, exist_ok=True)
            part = dest.with_name(dest.name + ".part")
            part.write_bytes(content)
            part.replace(dest)
            dl.update(status="success", error="", size=len(content), sha256=hashlib.sha256(content).hexdigest(),
                      downloaded_at_utc=ts, next_attempt_after_utc=None, source="gr.maharashtra.gov.in")
            dl.pop("note", None)
            counts["downloaded"] += 1
            counts[f"downloaded {url['department_code']}"] += 1
            failures_in_a_row = 0
            outcome = f"ok {len(content) // 1024} KB"
        else:
            if content is not None and status == 200:
                error = f"not a PDF ({len(content)} bytes, starts {content[:8]!r})"
            hours = BACKOFF_HOURS[min(dl["attempts"], len(BACKOFF_HOURS)) - 1]
            dl.update(status="failed", error=error,
                      next_attempt_after_utc=(datetime.now(timezone.utc) + timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ"))
            counts["failed"] += 1
            counts[f"failed: {error.split(' (')[0][:40]}"] += 1
            failures_in_a_row = 0 if status == 404 else failures_in_a_row + 1
            outcome = f"failed: {error}"
        store.put("downloadinfos", dl)
        print(f"[{done}/{len(keys)}] {url['gr_date']} {url['department_code']} {key}: {outcome}", flush=True)
        if done % SAVE_EVERY == 0:
            store.save()
        if failures_in_a_row >= CIRCUIT_BREAKER:
            counts["stopped: the site failed 10 times in a row"] += 1
            print("download: the site failed 10 times in a row; stopping (run again later)", flush=True)
            break
    counts["files written"] = store.save()
    return counts
