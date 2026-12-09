"""``make crawl``: the GR site's listing, all departments together, page after page (SPEC.md §5.1).

The default listing is opened in a headless Chromium (Playwright), one browser context a language (``--langs en,mr``:
English and Marathi, each with its own cookies so it keeps its language), and read page after page by clicking
**Next >**, the languages in step: page N in English, page N in Marathi, then page N+1. Never the search form (it has
a captcha), never the date fields, never the department filter. Every page is saved as fetched
(``import/crawl/<run_id>/page-NNNN-<lang>.html``) before it is read, and its rows, each with its ``lang``, go to
``rows.jsonl``; ``register`` joins the two languages by record_key. Before each click, the pause ``pause_seconds``.

A date window (``--from-date``/``--to-date``, by GR date: the listing goes back only to December 7, 2023; with
dates, to April 11, 1908) needs no captcha the way the site allows it: the dates typed on page 1, then **Next** (the
dates apply, page 2 of the window), then **Previous** (page 1 of the window). Never the Search button (it asks for
the captcha). Every row must be in the window, or the run stops (``outside_window``).

Each page is checked: in its language (the department list's first entry), and the page number asked for. A page
can be reached directly (the Page No. box and Go): ``--start-page N`` starts there, and ``--resume <run>`` continues
a stopped run from the last page it finished (read again: GRs posted since shift the rows, and a GR seen twice is
counted once). ``state.json`` is written after every page. Next failing twice: the page is asked for by number, twice;
then the run stops (resume it).

It stops at the first of (``stop_reason`` in ``run.json``):
* ``older_than_window``: a page whose every row is dated before ``--since``;
* ``known_pages``: ``--stop-known`` pages in a row whose every GR is known (on HuggingFace, or downloaded here);
* ``last_page``: no Next;
* ``max_pages`` or ``budget``;
* ``page_failed``: the page could not be reached by Next nor by its number (the run's pages are kept; ``register``
  takes them; ``--resume`` continues it).
"""

from __future__ import annotations

import json
import random
import re
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from mahgetgrs_import.lib.infos import InfoStore, make_record_key, now_utc
from mahgetgrs_import.lib.progress import Progress
from mahgetgrs_import.lib.settings import Settings
from mahgetgrs_import.parse import Page, parse_page

LISTING_URL = "https://gr.maharashtra.gov.in/1145/Government-Resolutions"
LANGUAGE_BUTTON = '[id$="SetCulture1_btn_Language"]'  # one in the desktop header, one in the mobile one
DEVANAGARI = re.compile(r"[\u0900-\u097F]")
NEXT = "#SitePH_ucPaging_lnkNext"
PREVIOUS = "#SitePH_ucPaging_lnkPre"
FROM_DATE, TO_DATE, BY_GR_DATE = "#SitePH_txtFromDate", "#SitePH_txtToDate", "#SitePH_rblDateFilter_0"
FIRST_CODE = "#SitePH_dgvDocuments_Label2_0"
PAGE_BOX, GO = "#SitePH_ucPaging_txtPageNo", "#SitePH_ucPaging_btnGo"
CURRENT_PAGE, TOTAL_PAGES = "#SitePH_ucPaging_lblCurrentPageNo", "#SitePH_ucPaging_lblTotalPages"
LANGS = ("en", "mr")
BUTTON_FOR = {"en": "English", "mr": "मराठी"}  # the language button's label that switches to it
CLICK_TIMEOUT_MS = 90_000


@dataclass
class Stopper:
    """The stop rules, apart from the browser so they can be tested."""

    since: str
    stop_known: int
    known: set[str]
    known_in_a_row: int = 0
    dates_seen: list[str] = field(default_factory=list)

    def after(self, page: Page) -> str | None:
        """The reason to stop after this page, or None to go on."""
        dates = [row.gr_date for row in page.rows if row.gr_date]
        self.dates_seen.extend(dates)
        if dates and all(d < self.since for d in dates):
            return "older_than_window"
        keys = [make_record_key(r.unique_code, r.source_url, r.gr_date) for r in page.rows]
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


def _department_header(page) -> str:
    return page.locator("#SitePH_ddlDepartmentType option").first.inner_text()


def in_language(page, lang: str) -> bool:
    return bool(DEVANAGARI.search(_department_header(page))) == (lang == "mr")


def set_language(page, lang: str) -> None:
    """Switch the site to ``lang`` and check it switched. The button is clicked through the page's script: in
    Marathi the only English button is the mobile header's, hidden on a desktop-sized page."""
    if in_language(page, lang):
        return
    for i in range(page.locator(LANGUAGE_BUTTON).count()):
        button = page.locator(LANGUAGE_BUTTON).nth(i)
        if (button.get_attribute("value") or "").strip() == BUTTON_FOR[lang]:
            with page.expect_navigation(wait_until="networkidle", timeout=CLICK_TIMEOUT_MS):
                button.evaluate("b => b.click()")
            break
    if not in_language(page, lang):
        raise RuntimeError(f"the site did not switch to {lang}: stopping (SPEC.md §5.1)")


def to_english(page) -> None:
    set_language(page, "en")


DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")  # the Marathi pages number in Devanagari


def as_number(text: str | None) -> int:
    try:
        return int((text or "").strip().translate(DIGITS))
    except ValueError:
        return 0


def current_page(page) -> int:
    try:
        return as_number(page.locator(CURRENT_PAGE).inner_text())
    except Exception:
        return 0


def total_pages(page) -> int:
    try:
        return as_number(page.locator(TOTAL_PAGES).inner_text())
    except Exception:
        return 0


def run_id(job: str) -> str:
    return f"{datetime.now(timezone.utc):%Y-%m-%dT%H%M}-{job}"


def known_record_keys(infos_root: Path) -> set[str]:
    return set(InfoStore(infos_root).load(kinds=("urlinfos",)).rows["urlinfos"])


def crawl(out_root: Path, infos_root: Path, settings: Settings, since: str, stop_known: int = 0,
          max_pages: int = 0, budget_seconds: float = 0, job: str = "crawl", headed: bool = False,
          langs: tuple[str, ...] = ("en",), resume: Path | None = None, start_page: int = 0,
          from_date: str = "", to_date: str = "") -> Path:
    from playwright.sync_api import sync_playwright  # imported here: the rest of the package does not need it

    if resume:
        out = resume
        state = json.loads((out / "state.json").read_text(encoding="utf-8"))
        langs, since, stop_known = tuple(state["langs"]), state["since"], state["stop_known"]
        from_date, to_date = state.get("from_date", ""), state.get("to_date", "")
        start = max(1, state["last_page"])  # the last page finished, read again
        record = json.loads((out / "run.json").read_text(encoding="utf-8")) if (out / "run.json").exists() else {}
        record.setdefault("resumed", []).append({"at_utc": _now(), "from_page": start})
        record["stop_reason"] = None
    else:
        out = out_root / run_id(job)
        out.mkdir(parents=True, exist_ok=False)
        start = max(1, start_page)
        if (from_date or to_date) and not (from_date and to_date):
            raise SystemExit("crawl: a date window needs both --from-date and --to-date")
        if from_date:
            since = since or from_date
        state = {"langs": list(langs), "since": since, "stop_known": stop_known, "start_page": start, "last_page": 0,
                 "from_date": from_date, "to_date": to_date}
        record = {"listing_url": LISTING_URL, "since": since, "stop_known": stop_known, "langs": list(langs),
                  "started_utc": _now(), "start_page": start, "pages": 0, "rows": 0, "stop_reason": None,
                  "total_records": None, "dropdown": {}, "from_date": from_date, "to_date": to_date}
    for lang in langs:
        if lang not in LANGS:
            raise SystemExit(f"crawl: --langs: {lang!r} is not one of {', '.join(LANGS)}")
    lead = langs[0]  # its pages decide when to stop
    stopper = Stopper(since, stop_known, known_keys(infos_root) if stop_known else set())
    ours = known_record_keys(infos_root)
    seen: dict[str, set[str]] = {lang: set() for lang in langs}
    counts: Counter = Counter()
    deadline = time.monotonic() + budget_seconds if budget_seconds else None
    rows_file = (out / "rows.jsonl").open("a", encoding="utf-8")
    pages_read = 0
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=not headed)
            tabs = {}
            for lang in langs:
                tabs[lang] = browser.new_context().new_page()
                tabs[lang].goto(LISTING_URL, wait_until="networkidle", timeout=CLICK_TIMEOUT_MS)
                set_language(tabs[lang], lang)
                if from_date:
                    _apply_dates(tabs[lang], from_date, to_date, settings)
                if start > 1 and not _go_to(tabs[lang], start, settings):
                    raise RuntimeError(f"could not reach page {start} in {lang}")
            last = total_pages(tabs[lead])
            print(f"crawl: {'+'.join(langs)}{f', GR dates {from_date} to {to_date}' if from_date else ''}, "
                  f"from page {start} of {last}"
                  f"{' (resuming ' + out.name + ')' if resume else ''}; {out}", flush=True)
            progress = Progress("crawl", last, (), offset=start - 1)
            number = start
            while True:
                parsed_by_lang = {}
                for lang in langs:
                    tab = tabs[lang]
                    if number > start and not _next_page(tab, number, settings):
                        record["stop_reason"] = "page_failed"
                        break
                    if not in_language(tab, lang):
                        raise RuntimeError(f"page {number} is not in {lang}: stopping (resume the run)")
                    html = tab.content()
                    suffix = "" if langs == ("en",) else f"-{lang}"
                    (out / f"page-{number:04d}{suffix}.html").write_text(html, encoding="utf-8")
                    parsed = parse_page(html, tab.url, number)
                    outside = [r.gr_date for r in parsed.rows
                               if from_date and r.gr_date and not from_date <= r.gr_date <= to_date]
                    if outside:
                        record["stop_reason"] = "outside_window"
                        print(f"crawl: page {number} ({lang}) has GRs dated {outside[:3]} outside {from_date} .. "
                              f"{to_date}: stopping", flush=True)
                        break
                    fetched_at_utc = now_utc()  # the page's time, to the second (import.md 1.2 §I4a)
                    for row in parsed.rows:
                        line = row.to_dict()
                        line["lang"] = lang
                        line["fetched_at_utc"] = fetched_at_utc
                        rows_file.write(json.dumps(line, ensure_ascii=False) + "\n")
                        key = make_record_key(row.unique_code, row.source_url, row.gr_date)
                        if key not in seen[lang]:
                            seen[lang].add(key)
                            counts["new to us" if key not in ours else "known"] += lang == lead
                    rows_file.flush()
                    parsed_by_lang[lang] = parsed
                if record["stop_reason"] in ("page_failed", "outside_window"):
                    break
                parsed = parsed_by_lang[lead]
                if number == start and not record.get("total_records"):
                    record["total_records"] = parsed.total_records
                    record["dropdown"] = parsed.options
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
            browser.close()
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
    print(f"crawl: stopped ({record['stop_reason']}) at page {state['last_page']}, {record['pages']} pages, "
          f"{record['rows']} rows; {out}" + (f"\n  to go on: make {_target(langs, from_date)} RESUME={out}" if record["stop_reason"]
                                             in ("page_failed", "budget", "max_pages", "outside_window") or str(record["stop_reason"]).startswith("error") else ""),
          flush=True)
    return out


def _target(langs: tuple[str, ...], from_date: str) -> str:
    return "crawl_dates" if from_date else "crawl_both" if len(langs) > 1 else "crawl"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _write_json(path: Path, data: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


WAIT_PAGE_JS = """([cur, n, sel, code]) => {
  const digits = s => s.trim().replace(/[\u0966-\u096F]/g, d => String(d.charCodeAt(0) - 0x0966));
  const c = document.querySelector(cur), e = document.querySelector(sel);
  return c && digits(c.textContent) === String(n) && (code === null || (e && e.textContent.trim() !== code));
}"""


def _wait_page(page, number: int, old_code: str | None) -> None:
    """Until the page number is ``number`` (in either script) and the table's first code changed."""
    page.wait_for_function(WAIT_PAGE_JS, arg=[CURRENT_PAGE, number, FIRST_CODE, old_code], timeout=CLICK_TIMEOUT_MS)


def _first_code(page) -> str | None:
    loc = page.locator(FIRST_CODE)
    return loc.inner_text().strip() if loc.count() else None


def _dmy(iso: str) -> str:
    return f"{iso[8:10]}/{iso[5:7]}/{iso[0:4]}"


def _apply_dates(page, from_date: str, to_date: str, settings: Settings) -> None:
    """The date window without the captcha: on page 1, the dates typed, Next (they apply: page 2 of the window),
    Previous (page 1 of the window)."""
    if current_page(page) != 1:
        raise RuntimeError("the dates are set on page 1")
    page.check(BY_GR_DATE)
    page.fill(FROM_DATE, _dmy(from_date))  # the site copies it to To; To typed after
    page.fill(TO_DATE, _dmy(to_date))
    for link, number in ((NEXT, 2), (PREVIOUS, 1)):
        time.sleep(random.uniform(*settings.pause_seconds))
        old = _first_code(page)
        page.click(link, timeout=CLICK_TIMEOUT_MS)
        _wait_page(page, number, old)
    shown = (page.input_value(FROM_DATE), page.input_value(TO_DATE))
    if shown != (_dmy(from_date), _dmy(to_date)):
        raise RuntimeError(f"the dates did not hold: the site shows {shown}")


def _go_to(page, number: int, settings: Settings) -> bool:
    """Page ``number`` by the Page No. box and Go, after the pause; once more if it does not come. Never typed on
    page 1 (the site then asks for the captcha): from page 1, Next first, then the number."""
    now = current_page(page)
    if now == 0:  # the page did not load: its number does not read
        print("crawl: the page did not load (no page number on it)", flush=True)
        return False
    if now == 1 and number > 1:
        for _ in range(2):
            time.sleep(random.uniform(*settings.pause_seconds))
            try:
                old = _first_code(page)
                page.click(NEXT, timeout=CLICK_TIMEOUT_MS)
                _wait_page(page, 2, old)
                break
            except Exception as exc:
                print(f"crawl: Next from page 1 did not bring page 2 ({type(exc).__name__})", flush=True)
        else:
            return False
        if number == 2:
            return True
    for _ in range(2):
        time.sleep(random.uniform(*settings.pause_seconds))
        try:
            old = _first_code(page) if current_page(page) != number else None
            page.fill(PAGE_BOX, str(number))
            page.click(GO, timeout=CLICK_TIMEOUT_MS)
            _wait_page(page, number, old)
            return True
        except Exception as exc:
            print(f"crawl: page {number} by its number did not come ({type(exc).__name__}); trying once more",
                  flush=True)
    return False


def _next_page(page, number: int, settings: Settings) -> bool:
    """Page ``number`` by Next, after the pause: the page number must become it and the table change. Next failing
    twice: the page asked for by its number."""
    for _ in range(2):
        time.sleep(random.uniform(*settings.pause_seconds))
        try:
            old = _first_code(page)
            page.click(NEXT, timeout=CLICK_TIMEOUT_MS)
            _wait_page(page, number, old)
            return True
        except Exception as exc:  # a timeout, a postback that failed: once more, then by number
            print(f"crawl: Next did not bring page {number} ({type(exc).__name__}); trying once more", flush=True)
    return _go_to(page, number, settings)
