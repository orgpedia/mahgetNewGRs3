"""parse.py on pages saved by mahgetGR from the GR site (tests/fixtures/)."""

from pathlib import Path

from mahgetgrs_import.parse import parse_page

FIXTURES = Path(__file__).parent / "fixtures"
URL = "https://gr.maharashtra.gov.in/1145/Government-Resolutions"


def _page(name):
    return parse_page((FIXTURES / name).read_text(encoding="utf-8"), URL, page_number=3)


def test_a_full_page():
    page = _page("listing-2026.html")
    assert len(page.rows) == 10 and page.has_next and page.total_records
    row = page.rows[0]
    assert row.unique_code.isdigit() and len(row.unique_code) >= 16
    assert row.gr_date == "2026-09-29" and row.department_listed == "Public Works Department"
    assert row.source_url.startswith("https://gr.maharashtra.gov.in/Site/Upload/Government%20Resolutions/")
    assert row.source_url.endswith(".pdf") and row.page == 3 and row.position == 0
    assert all(r.title for r in page.rows)


def test_the_last_page_has_no_next():
    page = _page("listing-last.html")
    assert not page.has_next and len(page.rows) == 1 and page.total_records == 181


def test_the_dropdown_by_code():
    options = _page("listing-middle.html").options
    assert options["46"].startswith("Agriculture Department")
    assert options["01"].startswith("Agriculture, Dairy Development")
    assert len(options) >= 53
