from mahgetGRs import download
from mahgetGRs.lib.infos import InfoStore, new_status_row

BASE = "https://gr.maharashtra.gov.in/Site/Upload/Government%20Resolutions/English/"


def test_candidate_urls():
    key = "202608041224397446"
    assert download.candidate_urls(f"{BASE}{key}.pdf", key) == [f"{BASE}{key}.pdf"]
    assert download.candidate_urls(f"{BASE}{key}....pdf", key) == [f"{BASE}{key}....pdf", f"{BASE}{key}.pdf"]
    assert download.candidate_urls(f"{BASE}{key}%E2%80%A6.pdf", key)[1] == f"{BASE}{key}.pdf"
    assert download.candidate_urls("", key) == [f"{BASE}{key}.pdf"]


def _gr(store, key, gr_date, hf="not_attempted", dl="not_attempted"):
    store.put("urlinfos", {"record_key": key, "department_code": "mahfin", "gr_date": gr_date,
                           "source_url": f"{BASE}{key}.pdf"}, "mahfin", gr_date[:4])
    store.put("hfinfos", new_status_row(key, hf))
    store.put("downloadinfos", new_status_row(key, dl))


def test_run_downloads_newest_first_and_records(tmp_path, monkeypatch):
    infos, pdfs = tmp_path / "infos", tmp_path / "pdfs"
    store = InfoStore(infos)
    _gr(store, "202601010000000001", "2026-01-01")
    _gr(store, "202602010000000002", "2026-02-01")
    _gr(store, "202603010000000003", "2026-03-01", hf="success")      # on HuggingFace: skipped
    _gr(store, "202401010000000004", "2024-01-01")                   # before --since: skipped
    store.save()
    fetched = []

    def fake_fetch(url):
        fetched.append(url)
        if url.endswith("0001.pdf"):
            return 404, None, "http 404"
        return 200, b"%PDF-1.4" + b"x" * 2000, ""

    monkeypatch.setattr(download, "_fetch", fake_fetch)
    counts = download.run(infos, pdfs, "2025-06-01")
    assert counts["selected"] == 2 and counts["downloaded"] == 1 and counts["failed"] == 1
    assert fetched[0].endswith("0002.pdf")  # newest first
    after = InfoStore(infos).load()
    ok = after.get("downloadinfos", "202602010000000002")
    assert ok["status"] == "success" and ok["size"] == 2008 and len(ok["sha256"]) == 64
    assert (pdfs / "mahfin" / "2026-02" / "202602010000000002.pdf").exists()
    bad = after.get("downloadinfos", "202601010000000001")
    assert bad["status"] == "failed" and bad["http_status"] == 404 and bad["next_attempt_after_utc"]
    # the failed one waits its back-off: a second run selects nothing
    assert download.run(infos, pdfs, "2025-06-01", dry_run=True)["selected"] == 0


def test_not_a_pdf_is_not_kept(tmp_path, monkeypatch):
    infos, pdfs = tmp_path / "infos", tmp_path / "pdfs"
    store = InfoStore(infos)
    _gr(store, "202602010000000002", "2026-02-01")
    store.save()
    monkeypatch.setattr(download, "_fetch", lambda url: (200, b"<html>error</html>" * 100, ""))
    download.run(infos, pdfs, "2025-06-01")
    assert not list(pdfs.rglob("*.pdf"))
    assert "not a PDF" in InfoStore(infos).load().get("downloadinfos", "202602010000000002")["error"]
