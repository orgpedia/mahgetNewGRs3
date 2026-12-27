"""``make crawl``: the GR site's listing, all departments together, page after page (SPEC.md §5.1).

Since December 24, 2026 the listing is https://gr.maharashtra.gov.in/gr: a server-built page of 10 GRs, the newest
GR date first, back to 1874, paged by ``/gr?page=N``; no browser, and no captcha (the search fields have one, and
are never used). The language is a cookie, set by ``/lang?l=en`` or ``?l=mr``: one HTTP session a language
(``--langs en,mr``), the languages in step: page N in English, page N in Marathi, then page N+1. Every page is saved as
fetched (``import/crawl/<run_id>/page-NNNNN-<lang>.html``) before it is read, and its rows, each with its ``lang``, go to
``rows.jsonl``; ``register`` joins the two languages by the code. Before each request, the pause ``pause_seconds``.

Each page is checked: in its language (``<html lang>``; once more after setting the language again), the page number
asked for, and a table on it. A request that fails (no answer in ``timeout_seconds``, an error from the site) is
tried again after ``second_go_pause_seconds``, three tries in all. ``--start-page N`` starts there, and ``--resume
<run>`` continues a stopped run from the last page it finished (read again: GRs posted since shift the rows, and a GR
seen twice is counted once). ``state.json`` is written after every page.

It stops at the first of (``stop_reason`` in ``run.json``):
* ``older_than_window``: a page whose every row is dated before ``--since``;
* ``known_pages``: ``--stop-known`` pages in a row whose every GR is known (on HuggingFace, or downloaded here);
* ``last_page``: no Next;
* ``max_pages`` or ``budget``;
* ``no_table_on_first_page``, or ``error: …`` (a page that did not come after three tries, or not in its language):
  the run's pages are kept, ``register`` takes them, ``--resume`` continues it, and ``crawl`` exits with 1, so the job
  shows the failure (SPEC.md §7.3).
"""

from __future__ import annotations

import json
import random
import time
from collections import Counter
from collections.abc import Callable, Container
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import requests

from mahgetgrs_import.lib.infos import InfoStore, known_key, make_record_key, now_utc
from mahgetgrs_import.lib.progress import Progress
from mahgetgrs_import.lib.settings import Settings
from mahgetgrs_import.parse import Page, Row, parse_page

SITE = "https://gr.maharashtra.gov.in"
LISTING_URL = f"{SITE}/gr"
LANGS = ("en", "mr")
USER_AGENT = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
TRIES = 3
FAILED = ("no_table_on_first_page",)  # with "error: …": crawl exits with 1


def failed(stop_reason: str | None) -> bool:
    return bool(stop_reason) and (stop_reason in FAILED or stop_reason.startswith("error"))


def row_key(row: Row, known: Container[str] = ()) -> str:
    """The row's record_key as register gives it (without its one-code-two-GRs suffix): a longer code the new site
    shows for a GR we hold under its first digits is that GR (``known_key``)."""
    return known_key(make_record_key(row.unique_code, row.source_url, row.gr_date), known)


@dataclass
class Stopper:
    """The stop rules, apart from the site so they can be tested."""

    since: str
    stop_known: int
    known: set[str]
    key_of: Callable[[Row], str] = row_key
    known_in_a_row: int = 0
    dates_seen: list[str] = field(default_factory=list)

    def after(self, page: Page) -> str | None:
        """The reason to stop after this page, or None to go on."""
        dates = [row.gr_date for row in page.rows if row.gr_date]
        self.dates_seen.extend(dates)
        if dates and all(d < self.since for d in dates):
            return "older_than_window"
        keys = [self.key_of(r) for r in page.rows]
        if self.stop_known and keys and all(k in self.known for k in keys):
            self.known_in_a_row += 1
            if self.known_in_a_row >= self.stop_known:
                return "known_pages"
        else:
            self.known_in_a_row = 0
        if not page.has_next:
            return "last_page"
        return None


def known_keys(infos_root: Path) -> set[str]:
    """GRs whose PDF is on HuggingFace or downloaded here: known, for the known-page stop."""
    store = InfoStore(infos_root).load(kinds=("hfinfos", "downloadinfos"))
    return {k for k, row in store.rows["hfinfos"].items() if row["status"] == "success"} | \
           {k for k, row in store.rows["downloadinfos"].items() if row["status"] == "success"}


def known_record_keys(infos_root: Path) -> set[str]:
    return set(InfoStore(infos_root).load(kinds=("urlinfos",)).rows["urlinfos"])


def run_id(job: str) -> str:
    return f"{datetime.now(timezone.utc):%Y-%m-%dT%H%M}-{job}"


class Listing:
    """One language's session on the site: its cookie set once, then the pages by number."""

    def __init__(self, lang: str, settings: Settings):
        self.lang, self.settings = lang, settings
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT, "Accept": "text/html,*/*"})
        self.set_language()

    def _get(self, url: str, **params) -> requests.Response:
        """A GET after the pause; three tries, ``second_go_pause_seconds`` apart; the last failure raised."""
        for attempt in range(1, TRIES + 1):
            time.sleep(random.uniform(*self.settings.pause_seconds))
            try:
                response = self.session.get(url, params=params or None, timeout=self.settings.timeout_seconds)
                if response.status_code == 200:
                    return response
                problem = f"http {response.status_code}"
            except requests.RequestException as exc:
                problem = f"{type(exc).__name__}: {str(exc)[:120]}"
            if attempt == TRIES:
                raise RuntimeError(f"{url} {params or ''}: {problem}, {TRIES} tries")
            print(f"crawl: {url} {params or ''} ({self.lang}): {problem}; again in "
                  f"{self.settings.second_go_pause_seconds:.0f} s", flush=True)
            time.sleep(self.settings.second_go_pause_seconds)
        raise AssertionError("not reached")

    def set_language(self) -> None:
        self._get(f"{SITE}/lang", l=self.lang, next="/gr")

    def page(self, number: int) -> tuple[str, Page]:
        """Page ``number`` in this language: its HTML and what it says. Not in its language: the language set again,
        and the page asked for once more."""
        for again in (False, True):
            if again:
                self.set_language()
            response = self._get(LISTING_URL, page=number)
            response.encoding = "utf-8"
            parsed = parse_page(response.text, response.url, number)
            if parsed.lang == self.lang:
                break
        else:
            raise RuntimeError(f"page {number} came in {parsed.lang!r}, not {self.lang}")
        if parsed.page_number and parsed.page_number != number:
            raise RuntimeError(f"page {number} asked for, the site gave page {parsed.page_number}")
        return response.text, parsed


def crawl(out_root: Path, infos_root: Path, settings: Settings, since: str, stop_known: int = 0,
          max_pages: int = 0, budget_seconds: float = 0, job: str = "crawl",
          langs: tuple[str, ...] = ("en",), resume: Path | None = None, start_page: int = 0) -> tuple[Path, dict]:
    if resume:
        out = resume
        state = json.loads((out / "state.json").read_text(encoding="utf-8"))
        langs, since, stop_known = tuple(state["langs"]), state["since"], state["stop_known"]
        start = max(1, state["last_page"])  # the last page finished, read again
        record = json.loads((out / "run.json").read_text(encoding="utf-8")) if (out / "run.json").exists() else {}
        record.setdefault("resumed", []).append({"at_utc": _now(), "from_page": start})
        record["stop_reason"] = None
    else:
        out = out_root / run_id(job)
        out.mkdir(parents=True, exist_ok=False)
        start = max(1, start_page)
        state = {"langs": list(langs), "since": since, "stop_known": stop_known, "start_page": start, "last_page": 0}
        record = {"listing_url": LISTING_URL, "since": since, "stop_known": stop_known, "langs": list(langs),
                  "started_utc": _now(), "start_page": start, "pages": 0, "rows": 0, "stop_reason": None,
                  "total_records": None, "dropdown": {}}
    for lang in langs:
        if lang not in LANGS:
            raise SystemExit(f"crawl: --langs: {lang!r} is not one of {', '.join(LANGS)}")
    lead = langs[0]  # its pages decide when to stop
    ours = known_record_keys(infos_root)
    stopper = Stopper(since, stop_known, known_keys(infos_root) if stop_known else set(), lambda r: row_key(r, ours))
    seen: dict[str, set[str]] = {lang: set() for lang in langs}
    counts: Counter = Counter()
    deadline = time.monotonic() + budget_seconds if budget_seconds else None
    rows_file = (out / "rows.jsonl").open("a", encoding="utf-8")
    pages_read = 0
    try:
        listings = {lang: Listing(lang, settings) for lang in langs}
        number = start
        progress = None
        while True:
            parsed_by_lang: dict[str, Page] = {}
            for lang in langs:
                html, parsed = listings[lang].page(number)
                (out / f"page-{number:05d}-{lang}.html").write_text(html, encoding="utf-8")
                fetched_at_utc = now_utc()  # the page's time, to the second (import.md 1.2 §I4a)
                for row in parsed.rows:
                    line = row.to_dict()
                    line["lang"] = lang
                    line["fetched_at_utc"] = fetched_at_utc
                    rows_file.write(json.dumps(line, ensure_ascii=False) + "\n")
                    key = row_key(row, ours)
                    if key not in seen[lang]:
                        seen[lang].add(key)
                        counts["new to us" if key not in ours else "known"] += lang == lead
                rows_file.flush()
                parsed_by_lang[lang] = parsed
            parsed = parsed_by_lang[lead]
            if progress is None:
                print(f"crawl: {'+'.join(langs)}, from page {start} of {parsed.total_pages or '?'} "
                      f"({parsed.total_records or '?'} GRs listed){' (resuming ' + out.name + ')' if resume else ''}; "
                      f"{out}", flush=True)
                progress = Progress("crawl", parsed.total_pages or 0, (), offset=start - 1)
            if number == start and not record.get("total_records"):
                record["total_records"] = parsed.total_records
                record["total_pages"] = parsed.total_pages
                record["dropdown"] = {lang: p.options for lang, p in parsed_by_lang.items()}
            pages_read += 1
            record["pages"] = record.get("pages", 0) + 1
            record["rows"] = record.get("rows", 0) + sum(len(p.rows) for p in parsed_by_lang.values())
            state["last_page"] = number
            _write_json(out / "state.json", state)
            first = parsed.rows[0] if parsed.rows else None
            both = len(seen[langs[0]] & seen[langs[-1]]) if len(langs) > 1 else len(seen[lead])
            extra = " | ".join([f"rows {'/'.join(str(len(p.rows)) for p in parsed_by_lang.values())}",
                                f"new {counts['new to us']}", f"known {counts['known']}"]
                               + ([f"in both {both}"] if len(langs) > 1 else []))
            progress.say(number, counts, (f"{parsed.rows[-1].gr_date} .. {first.gr_date}" if first else "no table"),
                         extra)
            if not parsed.rows and number == start:
                record["stop_reason"] = "no_table_on_first_page"
                break
            reason = stopper.after(parsed)
            if reason is None and max_pages and pages_read >= max_pages:
                reason = "max_pages"
            if reason is None and deadline is not None and time.monotonic() > deadline:
                reason = "budget"
            if reason:
                record["stop_reason"] = reason
                break
            number += 1
    except Exception as exc:  # recorded, so the run can be resumed
        record["stop_reason"] = f"error: {type(exc).__name__}: {str(exc)[:200]}"
        print(f"crawl: {record['stop_reason']}", flush=True)
    finally:
        rows_file.close()
        dates = stopper.dates_seen
        record.update(ended_utc=_now(), last_page=state["last_page"], newest_first=all(a >= b for a, b in zip(dates, dates[1:])),
                      newest=max(dates, default=record.get("newest")), oldest=min(dates, default=record.get("oldest")),
                      **({"seen_in_both": len(seen[langs[0]] & seen[langs[-1]])} if len(langs) > 1 else {}))
        _write_json(out / "run.json", record)
    reason = record["stop_reason"]
    print(f"crawl: stopped ({reason}) at page {state['last_page']}, {record['pages']} pages, {record['rows']} rows; "
          f"{out}" + (f"\n  to go on: make {'crawl_both' if len(langs) > 1 else 'crawl'} RESUME={out}"
                      if reason in ("budget", "max_pages") or failed(reason) else ""), flush=True)
    return out, record


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _write_json(path: Path, data: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)
