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


def test_page_numbers_in_either_script():
    from mahgetgrs_import.crawl import as_number
    assert as_number("५४८९") == 5489 and as_number(" 12 ") == 12 and as_number("१") == 1 and as_number("") == 0


def test_dates_as_the_site_takes_them():
    from mahgetgrs_import.crawl import _dmy
    assert _dmy("1908-04-11") == "11/04/1908" and _dmy("2023-12-07") == "07/12/2023"
