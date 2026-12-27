from pathlib import Path

from mahgetgrs_import.crawl import Stopper
from mahgetgrs_import.parse import Page, Row


def _page(dates, codes=None, has_next=True):
    codes = codes or [f"2026{i:014d}" for i in range(len(dates))]
    return Page(rows=[Row("", "Finance Department", "t", c, d, "", "", f"x/{c}.pdf") for c, d in zip(codes, dates)],
                has_next=has_next)


def test_stops_when_a_whole_page_is_older_than_the_window():
    stop = Stopper(since="2026-10-01", stop_known=0, known=set())
    assert stop.after(_page(["2026-10-02", "2026-10-01"])) is None
    assert stop.after(_page(["2026-10-01", "2026-09-30"])) is None          # one row still in the window
    assert stop.after(_page(["2026-09-30", "2026-09-29"])) == "older_than_window"


def test_known_pages_in_a_row():
    known = {"2026" + "0" * 13 + "1", "2026" + "0" * 13 + "2"}
    stop = Stopper(since="2026-01-01", stop_known=2, known=known)
    codes = sorted(known)
    assert stop.after(_page(["2026-10-02"] * 2, codes)) is None
    assert stop.after(_page(["2026-10-02"], ["202600000000000099"])) is None   # an unknown GR resets the count
    assert stop.after(_page(["2026-10-02"] * 2, codes)) is None
    assert stop.after(_page(["2026-10-02"] * 2, codes)) == "known_pages"


def test_last_page():
    assert Stopper("2026-01-01", 0, set()).after(_page(["2026-10-02"], has_next=False)) == "last_page"


def test_progress_eta_leaves_out_pages_before_a_resume():
    from mahgetgrs_import.lib.progress import Progress
    p = Progress("crawl", 1000, (), offset=500)
    assert "ETA" not in p.line(500, {}) and "ETA" in p.line(510, {})


def test_a_longer_code_is_the_gr_we_hold():
    from mahgetgrs_import.crawl import row_key
    ours = {"20110520105852001", "202612101742331124"}
    row = lambda code: Row("", "Finance Department", "t", code, "2011-03-01", "", "", f"https://x/gr/{code}/mr")  # noqa: E731
    assert row_key(row("2011052010585200119438"), ours) == "20110520105852001"
    assert row_key(row("202612101742331124"), ours) == "202612101742331124"
    assert row_key(row("202612242250046946"), ours) == "202612242250046946"  # 18 digits: never by its first digits
    assert row_key(row("2011052010585200119438"), set()) == "2011052010585200119438"


def test_a_failed_crawl_fails():
    from mahgetgrs_import.crawl import failed
    assert failed("error: RuntimeError: page 3 came in 'mr', not en") and failed("no_table_on_first_page")
    assert not any(failed(r) for r in ("older_than_window", "known_pages", "last_page", "budget", "max_pages", None))


def test_a_crawl_on_saved_pages(tmp_path, monkeypatch):
    """The crawl, its Listing replaced by the saved pages: pages and rows written, both languages, the stop rules."""
    import json

    from mahgetgrs_import import crawl
    from mahgetgrs_import.lib.settings import Settings
    from mahgetgrs_import.parse import parse_page

    fixtures = Path(__file__).parent / "fixtures"

    class Saved:
        def __init__(self, lang, settings):
            self.lang = lang

        def page(self, number):
            html = (fixtures / f"gr-page-1-{self.lang}.html").read_text(encoding="utf-8")
            parsed = parse_page(html, f"https://gr.maharashtra.gov.in/gr?page={number}", number)
            return html, parsed

    monkeypatch.setattr(crawl, "Listing", Saved)
    out, record = crawl.crawl(tmp_path / "crawl", tmp_path / "infos", Settings(), since="2026-12-25",
                              langs=("en", "mr"), job="test")
    assert record["stop_reason"] == "older_than_window" and record["pages"] == 1 and record["rows"] == 20
    assert (out / "page-00001-en.html").exists() and (out / "page-00001-mr.html").exists()
    rows = [json.loads(line) for line in (out / "rows.jsonl").read_text(encoding="utf-8").splitlines()]
    assert {r["lang"] for r in rows} == {"en", "mr"} and all(r["pdf_mr"] and r["fetched_at_utc"] for r in rows)
    assert record["total_records"] == 181218 and record["total_pages"] == 18122 and len(record["dropdown"]["mr"]) == 55
