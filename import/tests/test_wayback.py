from mahgetgrs_import import push_wayback as wayback
from mahgetgrs_import.lib.infos import InfoStore, new_status_row
from mahgetgrs_import.lib.settings import Settings

BASE = "https://gr.maharashtra.gov.in/Site/Upload/Government%20Resolutions/English/"


class FakeResponse:
    def __init__(self, body, status=200):
        self.body, self.status_code = body, status
        self.text = "x"

    def json(self):
        return self.body


class FakeSession:
    """Save Page Now: each submit gets a job; each job is done when first asked about."""

    def __init__(self):
        self.submitted = []

    def request(self, method, url, **kwargs):
        if method == "POST":
            self.submitted.append(kwargs["data"]["url"])
            if "0003" in kwargs["data"]["url"]:
                return FakeResponse({"status": "error", "status_ext": "error:not-found", "message": "404"})
            return FakeResponse({"job_id": f"job-{len(self.submitted)}"})
        return FakeResponse({"status": "success", "timestamp": "20261204101112"})

    def get(self, url, params=None, timeout=None):
        return FakeResponse([["timestamp", "digest"]])


def _gr(store, key, gr_date, wb_status="not_attempted"):
    store.put("urlinfos", {"record_key": key, "gr_date": gr_date, "record_date": gr_date, "source_url": f"{BASE}{key}.pdf",
                           "department_code": "mahfin"}, "mahfin", gr_date[:4])
    store.put("downloadinfos", new_status_row(key, "success"))
    store.put("waybackinfos", new_status_row(key, wb_status))


def test_submit_track_and_record(tmp_path):
    infos = tmp_path / "infos"
    store = InfoStore(infos)
    _gr(store, "202612010000000001", "2026-12-01")
    _gr(store, "202612020000000002", "2026-12-02")
    _gr(store, "202612030000000003", "2026-12-03")           # Save Page Now refuses it
    _gr(store, "202612040000000004", "2026-12-04", "success")  # captured already: not sent
    _gr(store, "202401010000000005", "2024-01-01")           # before the window
    store.save()
    session = FakeSession()
    counts = wayback.run(infos, Settings(), since="2025-06-01", session=session, sleep=lambda s: None)
    assert counts["selected"] == 3 and counts["captured"] == 2 and counts["failed"] == 1
    assert session.submitted[0].endswith("0003.pdf")          # newest first
    after = InfoStore(infos).load()
    wb = after.get("waybackinfos", "202612020000000002")
    assert wb["status"] == "success" and wb["job_id"] is None and wb["attempts"] == 1
    assert wb["url"] == f"https://web.archive.org/web/20261204101112/{BASE}202612020000000002.pdf"
    assert wb["archive_time"] == "2026-12-04 10:11:12"
    bad = after.get("waybackinfos", "202612030000000003")
    assert bad["status"] == "failed" and bad["next_attempt_after_utc"] and "not-found" in bad["error"]
