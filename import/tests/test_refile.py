import json
from pathlib import Path

from mahgetgrs_import.lib.infos import KINDS, InfoStore, new_status_row
from mahgetgrs_import.onetime import marathi_names, refile_unknown
from mahgetgrs_import.register import add_language

MR = "https://gr.maharashtra.gov.in/Site/Upload/Government%20Resolutions/Marathi/"
PAGE = """<select id="SitePH_ddlDepartmentType"><option selected="selected" value="">-- सर्व विभाग --</option>
<option value="05">वित्त विभाग (२३ जून २०२६ पर्यंत)</option><option value="36">वस्&#8205;त्रोद्योग विभाग (२४ जून २०२६ पासून)</option>
<option value="56">पणन विभाग (२४ जून २०२६ पासून)</option></select>"""
DEPTS = """# comment kept
mahfin:
  name_en: Finance Department
  names_listed: ["Finance Department"]
  form_option: "05"
"""
NEW = """mahmkt2026:
  name_en: Marketing Department
  names_listed: ["Marketing Department"]
  form_option: "56"
mahtex2026:
  name_en: Textiles Department
  names_listed: ["Textiles Department"]
  form_option: "36"
"""


def _config(tmp_path: Path) -> Path:
    config = tmp_path / "config"
    config.mkdir()
    (config / "depts.yml").write_text(DEPTS, encoding="utf-8")
    (config / "depts-new.yml").write_text(NEW, encoding="utf-8")
    return config


def test_marathi_names_then_refile(tmp_path):
    config = _config(tmp_path)
    page = tmp_path / "page-0001.html"
    page.write_text(PAGE, encoding="utf-8")
    counts = marathi_names.run(config, tmp_path, page)
    assert counts["added"] == 3
    text = (config / "depts.yml").read_text(encoding="utf-8")
    assert text.startswith("# comment kept") and "वित्त विभाग (२३ जून २०२६ पर्यंत)" in text
    new = (config / "depts-new.yml").read_text(encoding="utf-8")
    assert new.index("पणन") < new.index("mahtex2026")  # option 56: Marketing (the Marathi list is right)
    assert marathi_names.run(config, tmp_path, page)["there already"] == 3

    infos, pdfs = tmp_path / "infos", tmp_path / "pdfs"
    store = InfoStore(infos)
    for key, listed in (("202610011111111111", "वित्त विभाग (२३ जून २०२६ पर्यंत)"),
                        ("202610022222222222", "वस्त्रोद्योग विभाग (२४ जून २०२६ पासून)"),
                        ("202610033333333333", "कोणता तरी विभाग")):
        store.put("urlinfos", {"record_key": key, "gr_date": key[:4] + "-" + key[4:6] + "-" + key[6:8], "record_date": key[:4] + "-" + key[4:6] + "-" + key[6:8],
                               "title": "शीर्षक", "department_listed": listed, "department_code": "unknown",
                               "listed_in": ["unknown"], "source_url": f"{MR}{key}.pdf"}, "unknown", "2026")
        for kind in KINDS[1:]:
            store.put(kind, new_status_row(key))
    store.save()
    folder = pdfs / "unknown" / "2026-10"
    folder.mkdir(parents=True)
    (folder / "202610011111111111.pdf").write_bytes(b"%PDF")

    counts = refile_unknown.run(infos, pdfs, config, force=True)
    assert counts["moved"] == 2 and counts["PDFs moved"] == 1 and counts["to mahtex2026"] == 1
    assert (pdfs / "mahfin" / "2026-10" / "202610011111111111.pdf").exists()
    after = InfoStore(infos).load()
    url = after.get("urlinfos", "202610011111111111")
    assert after.where["202610011111111111"] == ("mahfin", "2026") and url["listed_in"] == ["mahfin"]
    assert url["title_mr"] == "शीर्षक" and url["source_url_mr"].endswith("1111.pdf") and "title_en" not in url
    assert after.where["202610033333333333"] == ("unknown", "2026")  # no department has its name: left
    for kind in KINDS:
        rows = [json.loads(line) for line in (infos / "mahfin" / kind / "2026.jsonl").read_text().splitlines()]
        assert [r["record_key"] for r in rows] == ["202610011111111111"]


def test_both_languages():
    url = {"title": "शीर्षक", "department_listed": "वित्त विभाग", "source_url": f"{MR}1.pdf"}
    mr = {"source_url_mr": f"{MR}1.pdf"}
    assert add_language(url, "mr", "शीर्षक", "वित्त विभाग", mr)
    assert add_language(url, "en", "A title", "Finance Department", {"source_url_en": "https://x/English/1.pdf"})
    assert url["title"] == "A title" and url["title_mr"] == "शीर्षक" and url["department_listed_en"] == "Finance Department"
    assert not add_language(url, "mr", "शीर्षक", "वित्त विभाग", mr)  # nothing new
    assert add_language(url, "mr", "नवे शीर्षक", "वित्त विभाग", mr) and url["title"] == "A title"
