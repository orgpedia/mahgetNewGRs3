"""parse.py on pages saved from the new GR site, https://gr.maharashtra.gov.in/gr (tests/fixtures/, December 27, 2026)."""

from pathlib import Path

from mahgetgrs_import.parse import parse_page

FIXTURES = Path(__file__).parent / "fixtures"
URL = "https://gr.maharashtra.gov.in/gr?page=1"


def _page(name, number=1):
    return parse_page((FIXTURES / name).read_text(encoding="utf-8"), URL, page_number=number)


def test_page_one_in_english():
    page = _page("gr-page-1-en.html")
    assert len(page.rows) == 10 and page.has_next and page.lang == "en"
    assert page.total_records == 181218 and page.page_number == 1 and page.total_pages == 18122
    row = page.rows[0]
    assert row.unique_code == "202612242250046946" and row.gr_date == "2026-12-24" and row.gr_date_listed == "24-12-2026"
    assert row.department_listed == "Agriculture Department (From 24-June-2026)" and row.sn == "1"
    assert row.title.startswith("Regarding promotion") and row.size_kb == "274 KB" and row.position == 0 and row.page == 1
    # a GR since December 24, 2026: the Marathi PDF only
    assert row.pdf_mr == "https://gr.maharashtra.gov.in/gr/202612242250046946/mr" and row.pdf_en == ""
    assert row.source_url == row.pdf_mr
    assert len(page.options) == 55 and page.options["91"] == "General Administration Department (after 23-June-2026)"


def test_page_one_in_marathi():
    page = _page("gr-page-1-mr.html")
    assert page.lang == "mr" and page.total_records == 181218 and page.page_number == 1 and page.total_pages == 18122
    row = page.rows[0]
    assert row.unique_code == "202612242250046946" and row.department_listed == "कृषी विभाग (२४ जून २०२६ पासून)"
    assert "PDF" not in row.title and row.pdf_mr.endswith("/gr/202612242250046946/mr")
    assert page.options["29"] == "कृषी विभाग (२४ जून २०२६ पासून)"


def test_an_old_page_with_both_links_and_long_codes():
    row = _page("gr-page-16000-en.html", 16000).rows[0]
    assert row.unique_code == "2011052010585200119438" and row.gr_date == "2011-03-01" and row.sn == "159991"
    assert row.pdf_mr.endswith("/gr/2011052010585200119438/mr") and row.pdf_en.endswith("/gr/2011052010585200119438/en")


def test_the_last_page_has_no_next():
    page = _page("gr-page-last-en.html", 18122)
    assert not page.has_next and len(page.rows) == 8 and page.page_number == page.total_pages == 18122
    assert page.rows[-1].gr_date == "1874-04-10" and page.rows[-1].sn == "181218"
