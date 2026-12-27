from datetime import datetime, timezone

from mahgetgrs_import import download
from mahgetgrs_import.lib.infos import InfoStore, new_status_row
from mahgetgrs_import.lib.settings import Settings

BASE = "https://gr.maharashtra.gov.in/Site/Upload/Government%20Resolutions/English/"  # the old site's links
NEW = download.SITE
QUICK = Settings(pause_seconds=(1.0, 1.0), second_go_pause_seconds=0)


def _pdf_bytes() -> bytes:
    """A real one-page PDF: download opens every file as it comes (import.md 1.2 §I7 rule 4)."""
    import io

    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument.new()
    doc.new_page(595, 842)
    out = io.BytesIO()
    doc.save(out)
    doc.close()
    return out.getvalue()


PDF = _pdf_bytes()


def _no_sleep(monkeypatch):
    monkeypatch.setattr(download.time, "sleep", lambda s: None)


def test_candidate_urls():
    key = "202608041224397446"
    assert download.candidate_urls(f"{BASE}{key}.pdf", key) == [f"{BASE}{key}.pdf", f"{NEW}{key}/mr", f"{NEW}{key}/en"]
    assert download.candidate_urls(f"{NEW}{key}/mr", key) == [f"{NEW}{key}/mr", f"{NEW}{key}/en"]
    assert download.candidate_urls("", key) == [f"{NEW}{key}/mr", f"{NEW}{key}/en"]


def test_an_old_link_sent_to_the_listing_goes_on_to_the_new_links(monkeypatch):
    """The new site sends an old link it cannot match (a code with dots) to its listing page: not a file."""
    _no_sleep(monkeypatch)
    key = "202201131518486420"
    answers = {f"{BASE}{key}......pdf": (200, b"<!DOCTYPE html><html>listing</html>", ""),
               f"{NEW}{key}/mr": (200, PDF, "")}
    monkeypatch.setattr(download, "_fetch", lambda url, s: answers.get(url, (404, None, "http 404")))
    status, content, error, fetched = download._one_go(f"{BASE}{key}......pdf", key, QUICK)
    assert status == 200 and content == PDF and fetched == f"{NEW}{key}/mr"
    status, content, error, fetched = download._one_go(f"{BASE}1{key}.pdf", "1" + key, QUICK)
    assert status == 404 and content is None and fetched.endswith("/en")


def test_next_day_is_midnight_in_india():
    # 21:47 IST on December 3 → 00:00 IST December 4 = 18:30 UTC December 3
    now = datetime(2026, 12, 3, 16, 17, tzinfo=timezone.utc)
    assert download.next_day_utc(now) == "2026-12-03T18:30:00Z"


def _gr(store, key, gr_date, hf="not_attempted", dl="not_attempted", attempts=0):
    store.put("urlinfos", {"record_key": key, "department_code": "mahfin", "gr_date": gr_date, "record_date": gr_date,
                           "source_url": f"{BASE}{key}.pdf"}, "mahfin", gr_date[:4])
    store.put("hfinfos", new_status_row(key, hf))
    row = new_status_row(key, dl)
    row["attempts"] = attempts
    store.put("downloadinfos", row)


def test_a_try_a_day_newest_first(tmp_path, monkeypatch):
    _no_sleep(monkeypatch)
    infos, pdfs = tmp_path / "infos", tmp_path / "pdfs"
    store = InfoStore(infos)
    _gr(store, "202601010000000001", "2026-01-01")                    # 404 twice: one failed try
    _gr(store, "202602010000000002", "2026-02-01")                    # a PDF
    _gr(store, "202603010000000003", "2026-03-01", hf="success")      # on HuggingFace: skipped
    _gr(store, "202401010000000004", "2024-01-01")                    # before --since: skipped
    _gr(store, "202605010000000005", "2026-05-01", attempts=10)       # past the limit: skipped
    store.save()
    fetched = []

    def fake_fetch(url, settings):
        fetched.append(url)
        if "0001" in url:
            return 404, None, "http 404"
        return 200, PDF, ""

    monkeypatch.setattr(download, "_fetch", fake_fetch)
    counts = download.run(infos, pdfs, QUICK, "2025-06-01")
    assert counts["selected"] == 2 and counts["downloaded"] == 1 and counts["failed"] == 1
    assert fetched[0].endswith("0002.pdf")                              # newest first
    assert sum(u.endswith("0001.pdf") for u in fetched) == 2           # the second go
    assert sum("0001/mr" in u for u in fetched) == 2                   # each go: the new site's links too
    after = InfoStore(infos).load()
    ok = after.get("downloadinfos", "202602010000000002")
    assert ok["status"] == "success" and ok["size"] == len(PDF) and len(ok["sha1"]) == 32 and ok["attempts"] == 1
    assert ok["pdf_check"] == "valid" and "format" not in ok
    assert (pdfs / "mahfin" / "2026-02" / "202602010000000002.pdf").exists()
    bad = after.get("downloadinfos", "202601010000000001")
    assert bad["status"] == "failed" and bad["http_status"] == 404 and bad["attempts"] == 1
    assert download.run(infos, pdfs, QUICK, "2025-06-01", dry_run=True)["selected"] == 0   # tried today
    assert download.run(infos, pdfs, QUICK, "2025-06-01", max_attempts=13, dry_run=True)["selected"] == 1
    # MAX_ATTEMPTS brings back the GR past the limit, but not before tomorrow for those tried today
    store = InfoStore(infos).load()
    assert download.select(store, pdfs, "2025-06-01", 13) == ["202605010000000005"]


def test_empty_and_corrupt_not_kept(tmp_path, monkeypatch):
    _no_sleep(monkeypatch)
    infos, pdfs = tmp_path / "infos", tmp_path / "pdfs"
    store = InfoStore(infos)
    _gr(store, "202602010000000002", "2026-02-01")
    _gr(store, "202602020000000003", "2026-02-02")
    store.save()
    answers = {"0002.pdf": b"", "0003.pdf": b"%PDF-1.4\nnot really a pdf\n" * 50}
    monkeypatch.setattr(download, "_fetch", lambda url, s: (200, answers[url[-8:]], ""))
    download.run(infos, pdfs, QUICK, "2025-06-01")
    after = InfoStore(infos).load()
    assert after.get("downloadinfos", "202602010000000002")["pdf_check"] == "empty"
    assert after.get("downloadinfos", "202602020000000003")["error"] == "corrupt"
    assert not list(pdfs.rglob("*0003*")) and not list(pdfs.rglob("*0002*"))  # nothing kept (§I7 rule 4)


def test_until_and_to_remove(tmp_path, monkeypatch):
    _no_sleep(monkeypatch)
    infos, pdfs = tmp_path / "infos", tmp_path / "pdfs"
    store = InfoStore(infos)
    _gr(store, "201001010000000001", "2010-01-01")                       # old, nowhere: the backfill's
    _gr(store, "201002010000000002", "2010-02-01", hf="success")         # on HuggingFace but corrupt: to come off
    hf = store.get("hfinfos", "201002010000000002"); hf.update(status="to_remove", error="corrupt"); store.put("hfinfos", hf)
    _gr(store, "201003010000000003", "2010-03-01", hf="success")         # on HuggingFace: skipped
    _gr(store, "202612010000000004", "2026-12-01")                       # recent: the daily job's
    store.save()
    store = InfoStore(infos).load()
    assert download.select(store, pdfs, "", 10, until="2026-11-13") == ["201002010000000002", "201001010000000001"]


def test_backfill_window():
    from datetime import date
    from mahgetgrs_import import backfill
    assert backfill.window_start(Settings(weekly_days=21), date(2026, 12, 4)) == "2026-11-13"


def test_three_404s_are_enough(tmp_path):
    infos, pdfs = tmp_path / "infos", tmp_path / "pdfs"
    store = InfoStore(infos)
    answers = {"201001010000000001": (3, 404, "http 404"), "201001020000000002": (3, None, "http_404"),  # no such file
               "201001030000000003": (2, 404, "http 404"),                                             # one try more
               "201001040000000004": (3, None, "timeout"), "201001050000000005": (3, 200, "empty")}     # up to 10
    for key, (tries, status, error) in answers.items():
        _gr(store, key, f"2010-01-0{key[-1]}", attempts=tries)
        row = store.get("downloadinfos", key)
        row.update(status="failed", http_status=status, error=error)
        store.put("downloadinfos", row)
    store.save()
    tried = lambda over=0: {k[-1] for k in download.select(  # noqa: E731
        InfoStore(infos).load(), pdfs, "", QUICK.attempts("download", over), limit_404=QUICK.attempts_404(over))}
    assert tried() == {"3", "4", "5"}
    assert tried(13) == {"1", "2", "3", "4", "5"}  # MAX_ATTEMPTS for one run brings them back
