"""``make recon``: a visible browser on the GR site for the search-form recon (Part 2 of the two-language crawl).

You use the site by hand; every page that loads is saved here (``import/crawl/<run>-recon/NNN.html`` and ``.png``)
with a line in ``recon.jsonl``: its address, language, page number and total, the first GR on it, its dates, and the
form's fields (inputs, selects, the captcha image). Close the browser window to end.

What to do (each step once): in English, search a date range (type the captcha), go to page 2 by Next, jump to a page
by its number, switch to Marathi; then the same search in Marathi. Then a range with very many GRs (say 2010-2020),
and one far back (1950-1960).
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

from mahgetgrs_import.crawl import CURRENT_PAGE, DEVANAGARI, FIRST_CODE, LISTING_URL, TOTAL_PAGES

SNAPSHOT_JS = """([cur, tot, first]) => {
  const t = s => { const e = document.querySelector(s); return e ? e.textContent.trim() : null; };
  const dates = [...document.querySelectorAll('#SitePH_dgvDocuments tr td:nth-child(5)')].map(e => e.textContent.trim());
  const fields = [...document.querySelectorAll('input, select, textarea, img')]
    .filter(e => e.id && (e.tagName !== 'INPUT' || e.type !== 'hidden'))
    .map(e => ({tag: e.tagName.toLowerCase(), id: e.id, type: e.type || null, value: (e.value || '').slice(0, 40),
                src: e.tagName === 'IMG' ? (e.getAttribute('src') || '').slice(0, 80) : undefined}));
  return {current: t(cur), total_pages: t(tot), total_records: t('#SitePH_ucPaging_lblTotalRecords'),
          first_code: t(first), first_date: dates[0] || null, last_date: dates[dates.length - 1] || null,
          rows: dates.length, department_header: t('#SitePH_ddlDepartmentType option'), fields};
}"""


def run(crawl_root: Path) -> Path:
    from playwright.sync_api import sync_playwright

    out = crawl_root / f"{datetime.now(timezone.utc):%Y-%m-%dT%H%M}-recon"
    out.mkdir(parents=True)
    log = (out / "recon.jsonl").open("a", encoding="utf-8")
    print(f"recon: saving every page to {out}. Do the steps (see `make help` / recon.py), then close the window.",
          flush=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=False)
        page = browser.new_page(viewport={"width": 1300, "height": 900})
        page.goto(LISTING_URL, wait_until="networkidle")
        last, number = None, 0
        while not page.is_closed():
            try:
                snap = page.evaluate(SNAPSHOT_JS, [CURRENT_PAGE, TOTAL_PAGES, FIRST_CODE])
                key = (page.url, snap["current"], snap["first_code"], snap["total_records"], snap["department_header"])
                if key != last:
                    page.wait_for_load_state("networkidle", timeout=15_000)
                    number += 1
                    (out / f"{number:03d}.html").write_text(page.content(), encoding="utf-8")
                    page.screenshot(path=str(out / f"{number:03d}.png"), full_page=True)
                    snap.update(n=number, url=page.url, at_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                lang="mr" if DEVANAGARI.search(snap["department_header"] or "") else "en")
                    log.write(json.dumps(snap, ensure_ascii=False) + "\n")
                    log.flush()
                    print(f"recon {number:03d}: {snap['lang']} page {snap['current']}/{snap['total_pages']}, "
                          f"{snap['total_records']} records, {snap['rows']} rows {snap['last_date']} .. "
                          f"{snap['first_date']}", flush=True)
                    last = key
            except Exception:  # the page is navigating, or closed
                pass
            time.sleep(1)
        browser.close()
    log.close()
    print(f"recon: done, {number} pages in {out}", flush=True)
    return out
