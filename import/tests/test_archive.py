from mahgetgrs_import import push_archive as archive
from mahgetgrs_import.lib.infos import InfoStore, new_status_row
from pathlib import Path

from mahgetgrs_import.lib.settings import Settings

import pytest

CONFIG = Path(__file__).resolve().parents[1] / "config"


@pytest.fixture(autouse=True)
def _quiet_archive_org(monkeypatch):
    monkeypatch.setattr(archive, "_sleep", lambda s: None)


def _gr(store, pdfs, key, gr_date, pdf="valid", ar="not_attempted", wb=None):
    store.put("urlinfos", {"record_key": key, "unique_code": key, "gr_date": gr_date, "record_date": gr_date, "department_code": "mahfin",
                           "department_listed": "Finance Department", "title": "A GR", "source_url": f"u/{key}.pdf"},
              "mahfin", gr_date[:4])
    dl = new_status_row(key, "success" if pdf == "valid" else "failed")
    dl.update(pdf_check=pdf, sha1="OXNIHN3R6IOLFJXW2DCEV2AEH6NK63TT")
    store.put("downloadinfos", dl)
    store.put("hfinfos", new_status_row(key))
    w = new_status_row(key, "success" if wb else "not_attempted")
    w["url"] = wb
    store.put("waybackinfos", w)
    a = new_status_row(key, ar)
    store.put("archiveinfos", a)
    folder = pdfs / "mahfin" / gr_date[:7]
    folder.mkdir(parents=True, exist_ok=True)
    (folder / (f"{key}.pdf" if pdf == "valid" else f"{key}.invalid.pdf")).write_bytes(b"%PDF-1.4")


def test_upload_with_and_without_wayback_then_add(tmp_path, monkeypatch):
    infos, pdfs = tmp_path / "infos", tmp_path / "pdfs"
    store = InfoStore(infos)
    _gr(store, pdfs, "202612010000000001", "2026-12-01", wb="https://web.archive.org/web/1/x")
    _gr(store, pdfs, "202612020000000002", "2026-12-02")                      # no Wayback copy yet
    _gr(store, pdfs, "202612030000000003", "2026-12-03", pdf="corrupt")       # never sent: skipped
    store.put("urlinfos", {**store.get("urlinfos", "202612030000000003")})
    store.save()
    uploads, patches = [], []
    monkeypatch.setattr(archive, "ia_keys", lambda: ("a", "s"))
    monkeypatch.setattr(archive, "_upload", lambda ident, name, path, md, keys: uploads.append((ident, name, md)))
    monkeypatch.setattr(archive, "_modify", lambda ident, patch, keys: (patches.append((ident, patch)) or (True, "")))
    monkeypatch.setattr(archive, "_existing_files", lambda ident, keys: None)
    counts = archive.run(infos, pdfs, tmp_path / "lfs", Settings(), since="2025-06-01", config_dir=CONFIG)
    assert counts["uploaded"] == 2 and counts["empty or corrupt: skipped"] == 1
    names = {u[0]: u for u in uploads}
    ident = "in.gov.maharashtra.gr.202612010000000001"
    assert names[ident][1] == "202612010000000001.pdf" and names[ident][2]["wayback_url"].startswith("https://web")
    assert names[ident][2]["collection"] == "maharashtragr" and names[ident][2]["sha1"]
    assert "in.gov.maharashtra.gr.202612030000000003" not in names
    after = InfoStore(infos).load()
    assert after.get("archiveinfos", "202612030000000003")["status"] == "skipped"
    assert after.get("archiveinfos", "202612020000000002")["wayback_url_added"] is False
    # the Wayback copy comes later: --add-wayback writes only the URL
    wb = after.get("waybackinfos", "202612020000000002"); wb.update(status="success", url="https://web.archive.org/web/2/y")
    after.put("waybackinfos", wb); after.save()
    counts = archive.run(infos, pdfs, tmp_path / "lfs", Settings(), since="2025-06-01", add_wayback=True,
                         config_dir=CONFIG)
    assert counts["Wayback URL added"] == 1
    assert patches == [("in.gov.maharashtra.gr.202612020000000002", {"wayback_url": "https://web.archive.org/web/2/y"})]
    # a good PDF comes for the corrupt one: now it goes up
    final = InfoStore(infos).load()
    dl = final.get("downloadinfos", "202612030000000003"); dl.update(status="success", pdf_check="valid")
    final.put("downloadinfos", dl); final.save()
    (pdfs / "mahfin" / "2026-12" / "202612030000000003.pdf").write_bytes(b"%PDF-1.4 good")
    counts = archive.run(infos, pdfs, tmp_path / "lfs", Settings(), since="2025-06-01", config_dir=CONFIG)
    assert counts["uploaded"] == 1 and InfoStore(infos).load().get("archiveinfos", "202612030000000003")["status"] == "success"


def test_unknown_skipped_and_already_there_not_uploaded_twice(tmp_path, monkeypatch):
    infos, pdfs = tmp_path / "infos", tmp_path / "pdfs"
    store = InfoStore(infos)
    _gr(store, pdfs, "202612010000000001", "2026-12-01")
    _gr(store, pdfs, "202612020000000002", "2026-12-02")
    url = store.get("urlinfos", "202612020000000002")
    url.update(department_listed="वित्त विभाग (२३ जून २०२६ पर्यंत)", department_listed_mr="वित्त विभाग (२३ जून २०२६ पर्यंत)")
    store.put("urlinfos", url)
    store.put("urlinfos", {"record_key": "202612030000000003", "gr_date": "2026-12-03", "record_date": "2026-12-03", "department_code": "unknown",
                           "department_listed": "x"}, "unknown", "2026")
    store.save()
    uploads, patches = [], []
    monkeypatch.setattr(archive, "ia_keys", lambda: ("a", "s"))
    monkeypatch.setattr(archive, "_upload", lambda ident, name, path, md, keys: uploads.append(ident))
    monkeypatch.setattr(archive, "_modify", lambda ident, patch, keys: (patches.append((ident, patch)) or (True, "")))
    monkeypatch.setattr(archive, "_existing_files",
                        lambda ident, keys: {"202612020000000002.pdf"} if ident.endswith("0002") else None)
    counts = archive.run(infos, pdfs, tmp_path / "lfs", Settings(), since="2025-06-01", config_dir=CONFIG)
    assert counts["uploaded"] == 1 and counts["there already"] == 1 and counts["selected"] == 2
    assert uploads == ["in.gov.maharashtra.gr.202612010000000001"]
    ident, patch = patches[0]
    assert ident.endswith("0002") and patch["department"] == "Finance Department"
    assert patch["department_mr"].startswith("वित्त") and "collection" not in patch
    assert InfoStore(infos).load().get("archiveinfos", "202612020000000002")["status"] == "success"


class SlowDown(Exception):
    def __init__(self):
        super().__init__("error uploading x.pdf, Please reduce your request rate. - total_tasks_queued exceeds global_limit")
        self.response = type("R", (), {"status_code": 503, "headers": {"Retry-After": "120"}})()


def test_busy_archive_org_waited_out_not_a_try(tmp_path, monkeypatch):
    infos, pdfs = tmp_path / "infos", tmp_path / "pdfs"
    store = InfoStore(infos)
    _gr(store, pdfs, "202612010000000001", "2026-12-01")
    _gr(store, pdfs, "202612020000000002", "2026-12-02")
    ar = store.get("archiveinfos", "202612020000000002")  # failed so before the waiting existed
    ar.update(status="failed", attempts=1, next_attempt_after_utc="2099-01-01T00:00:00Z",
              error="error uploading, Please reduce your request rate. - total_tasks_queued exceeds global_limit")
    store.put("archiveinfos", ar)
    store.save()
    calls, waits = [], []
    def upload(ident, name, path, md, keys):
        calls.append(ident)
        if len(calls) == 1:
            raise SlowDown()
    monkeypatch.setattr(archive, "ia_keys", lambda: ("a", "s"))
    monkeypatch.setattr(archive, "_existing_files", lambda ident, keys: None)
    monkeypatch.setattr(archive, "_upload", upload)
    monkeypatch.setattr(archive, "_wait", lambda seconds, *a: waits.append(seconds) or True)
    counts = archive.run(infos, pdfs, tmp_path / "lfs", Settings(), since="2025-06-01", config_dir=CONFIG)
    assert counts["tries given back (archive.org was busy, not the GR)"] == 1
    assert counts["uploaded"] == 2 and counts["failed"] == 0 and waits == [120 + 3600]
    assert calls[0] == calls[1]  # the same GR again after the wait
    after = InfoStore(infos).load()
    assert after.get("archiveinfos", "202612020000000002")["attempts"] == 1  # the wait was not a try


class Refused(Exception):
    pass


def test_refused_is_final_and_moved_items_rewritten(tmp_path, monkeypatch):
    infos, pdfs = tmp_path / "infos", tmp_path / "pdfs"
    store = InfoStore(infos)
    _gr(store, pdfs, "202612010000000001", "2026-12-01")
    _gr(store, pdfs, "202612020000000002", "2026-12-02", ar="success")
    ar = store.get("archiveinfos", "202612020000000002")
    ar.update(identifier="in.gov.maharashtra.gr.202612020000000002", metadata_stale=True)
    store.put("archiveinfos", ar)
    store.save()
    calls, patches = [], []
    def upload(ident, name, path, md, keys):
        calls.append(ident)
        raise Refused("error uploading x.pdf, Uploaded content is unacceptable. - Syntax error detected in pdf data.")
    monkeypatch.setattr(archive, "ia_keys", lambda: ("a", "s"))
    monkeypatch.setattr(archive, "_upload", upload)
    monkeypatch.setattr(archive, "_existing_files", lambda ident, keys: None)
    monkeypatch.setattr(archive, "_modify", lambda ident, patch, keys: (patches.append((ident, patch)) or (True, "")))
    counts = archive.run(infos, pdfs, tmp_path / "lfs", Settings(), since="2025-06-01", config_dir=CONFIG)
    assert counts["rejected by archive.org (final)"] == 1 and counts["details written again"] == 1
    assert patches[0][0].endswith("0002") and patches[0][1]["department"] == "Finance Department"
    after = InfoStore(infos).load()
    assert after.get("archiveinfos", "202612010000000001")["status"] == "rejected"
    assert "metadata_stale" not in after.get("archiveinfos", "202612020000000002")
    assert archive.run(infos, pdfs, tmp_path / "lfs", Settings(), since="2025-06-01", config_dir=CONFIG)["selected"] == 0
