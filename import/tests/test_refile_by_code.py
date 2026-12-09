from pathlib import Path

from mahgetgrs_import.lib.infos import KINDS, InfoStore, new_status_row
from mahgetgrs_import.onetime import refile_by_code

CONFIG = Path(__file__).resolve().parents[1] / "config"


def test_marketing_and_textiles_moved_by_their_code(tmp_path):
    infos, pdfs = tmp_path / "infos", tmp_path / "pdfs"
    store = InfoStore(infos)
    for key, dept in (("202607011111111136", "mahmkt2026"), ("202607012222222256", "mahtex2026"),
                      ("202607013333333356", "mahmkt2026")):
        store.put("urlinfos", {"record_key": key, "unique_code": key, "gr_date": "2026-07-01", "record_date": "2026-07-01", "department_code": dept,
                               "listed_in": [dept], "title": "x"}, dept, "2026")
        for kind in KINDS[1:]:
            store.put(kind, new_status_row(key, "success" if kind == "archiveinfos" else "not_attempted"))
    store.save()
    (pdfs / "mahmkt2026" / "2026-07").mkdir(parents=True)
    (pdfs / "mahmkt2026" / "2026-07" / "202607011111111136.pdf").write_bytes(b"%PDF")
    counts = refile_by_code.run(infos, pdfs, CONFIG)
    assert counts["moved mahmkt2026 -> mahtex2026"] == 1 and counts["moved mahtex2026 -> mahmkt2026"] == 1
    after = InfoStore(infos).load()
    assert after.where["202607011111111136"][0] == "mahtex2026" and after.where["202607012222222256"][0] == "mahmkt2026"
    assert after.where["202607013333333356"][0] == "mahmkt2026"  # right already
    url = after.get("urlinfos", "202607011111111136")
    assert url["moved_from_department"] == "mahmkt2026" and after.get("archiveinfos", "202607011111111136")["metadata_stale"]
    assert (pdfs / "mahtex2026" / "2026-07" / "202607011111111136.pdf").exists()
