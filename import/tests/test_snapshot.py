import gzip
import json
from pathlib import Path

import pytest

from mahgetgrs_import import snapshot
from mahgetgrs_import.lib.depts import Depts
from mahgetgrs_import.lib.infos import InfoStore

CONFIG = Path(__file__).resolve().parents[1] / "config"
EN = "https://gr.maharashtra.gov.in/Site/Upload/Government%20Resolutions/English/"
MR = "https://gr.maharashtra.gov.in/Site/Upload/Government%20Resolutions/Marathi/"


def _row(code, title, date, page, pos, lang="en", dept="Finance Department (Till 23-June-2026)"):
    return {"department_listed": dept if lang == "en" else "वित्त विभाग (२३ जून २०२६ पर्यंत)", "title": title,
            "unique_code": code, "gr_date": date, "gr_date_listed": "", "size_kb": "10",
            "source_url": (EN if lang == "en" else MR) + f"{code}.pdf", "page": page, "position": pos, "lang": lang}


def _run(root, name, rows):
    d = root / name
    d.mkdir(parents=True)
    (d / "rows.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")
    (d / "page-0001-en.html").write_text("x")
    return d


def test_snapshot_then_compare(tmp_path):
    infos = tmp_path / "infos"
    s = InfoStore(infos)
    for key, title, date in (("202312071111111105", "Old title", "2023-12-07"), ("202401011111111105", "Gone", "2024-01-01")):
        s.put("urlinfos", {"record_key": key, "unique_code": key, "gr_date": date, "record_date": date,
                           "department_code": "mahfin", "title": title, "title_en": title,
                           "source_url": EN + f"{key}.pdf", "source_url_en": EN + f"{key}.pdf"}, "mahfin", date[:4])
    s.save()
    crawl = tmp_path / "crawl"
    listing = _run(crawl, "2026-12-05T1315-both", [
        _row("202312071111111105", "New title", "2023-12-07", 1, 0),
        _row("202312071111111105", "मराठी शीर्षक", "2023-12-07", 1, 0, "mr"),
        _row("202612011111111105", "A new GR", "2026-12-01", 1, 1)])
    dates = _run(crawl, "2026-12-06T0712-dates", [_row("202312071111111105", "New title", "2023-12-07", 1, 0)])
    counts = snapshot.run([listing, dates], infos, Depts(CONFIG), tmp_path / "snapshots")
    assert counts["GRs"] == 2 and counts["in both languages"] == 1 and counts["rows"] == 4
    path = tmp_path / "snapshots/2026-12-06.jsonl.gz"
    lines = [json.loads(line) for line in gzip.open(path, "rt", encoding="utf-8")]
    assert [g["record_key"] for g in lines] == ["202312071111111105", "202612011111111105"]
    g = lines[0]
    assert g["title_mr"] == "मराठी शीर्षक" and g["listings"] == 3 and g["department_code"] == "mahfin"
    assert len(g["runs"]) == 2 and g["seen_utc"].endswith("Z")
    with pytest.raises(SystemExit):  # never written again
        snapshot.run([listing], infos, Depts(CONFIG), tmp_path / "snapshots", "2026-12-06")
    counts = snapshot.compare(path, infos, tmp_path / "logs")
    assert counts["on the site, not in the infos"] == 1 and counts["in the infos, not on the site"] == 1
    assert counts["title_en: different"] == 1 and counts["title_mr: the infos lack it"] == 1
    tsv = (tmp_path / "logs/snapshot-2026-12-06.tsv").read_text()
    assert "Old title\tNew title" in tsv
    assert InfoStore(infos).load().get("urlinfos", "202312071111111105")["title"] == "Old title"  # nothing changed
    assert "202401011111111105" in tsv  # within the snapshot's dates: reported as gone
    page = (tmp_path / "logs/snapshot-2026-12-06.html").read_text()
    assert "New title" in page and f"{EN}202312071111111105.pdf" in page and "site MR" in page
