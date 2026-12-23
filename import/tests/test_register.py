import json
from pathlib import Path

from mahgetgrs_import import register
from mahgetgrs_import.lib.depts import Depts
from mahgetgrs_import.lib.infos import KINDS, InfoStore

CONFIG = Path(__file__).parent.parent / "config"
BASE = "https://gr.maharashtra.gov.in/Site/Upload/Government%20Resolutions/English/"


def _row(code, dept, date):
    return {"sn": "1", "department_listed": dept, "title": "A GR", "unique_code": code, "gr_date": date,
            "gr_date_listed": "", "size_kb": "100", "source_url": f"{BASE}{code}.pdf", "page": 1, "position": 0}


def test_new_known_and_undecided(tmp_path):
    infos = tmp_path / "infos"
    run_dir = tmp_path / "crawl" / "2026-12-04T1500-stage2"
    run_dir.mkdir(parents=True)
    rows = [
        _row("202612011200000001", "Agriculture Department (Since 24-June-2026)", "2026-12-01"),
        _row("202612011200000001", "Agriculture Department (Since 24-June-2026)", "2026-12-01"),   # twice
        _row("202612011200000002", "A Department Never Seen", "2026-12-01"),
    ]
    (run_dir / "rows.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    counts = register.run(run_dir, infos, Depts(CONFIG))
    assert counts["new"] == 2 and counts["the same GR twice in this crawl"] == 1
    store = InfoStore(infos).load()
    url = store.get("urlinfos", "202612011200000001")
    assert url["department_code"] == "mahagri2026" and url["first_seen_utc"] == "2026-12-04"  # rows with no time
    assert url["record_date"] == url["gr_date"] and url["listed"] is True
    assert store.where["202612011200000001"] == ("mahagri2026", "2026")
    for kind in KINDS[1:]:  # register writes urlinfos only; no line means not_attempted (import.md 1.2 §I3)
        assert not store.has(kind, "202612011200000001")
        assert store.get(kind, "202612011200000001")["status"] == "not_attempted"
    assert store.where["202612011200000002"][0] == "unknown"
    # a later crawl: known, seen again, now listed under another department too
    later = tmp_path / "crawl" / "2026-12-05T1500-daily"
    later.mkdir()
    (later / "rows.jsonl").write_text(json.dumps(_row("202612011200000001", "Agriculture, Dairy Development, Animal Husbandry and Fisheries Department", "2026-12-01")) + "\n")
    assert register.latest_run(tmp_path / "crawl") == later
    counts = register.run(later, infos, Depts(CONFIG))
    # listed under another department now: a GR of its own, the code plus that department's portal option (01)
    assert counts["new, a second GR under a code (suffixed key)"] == 1
    store = InfoStore(infos).load()
    other = store.get("urlinfos", "20261201120000000101")
    assert other["department_code"] == "mahagri" and other["suffix_of"] == "202612011200000001"
    assert store.get("urlinfos", "202612011200000001")["listed_in"] == ["mahagri2026"]


def test_both_languages_joined(tmp_path):
    en = "https://gr.maharashtra.gov.in/Site/Upload/Government%20Resolutions/English/"
    mr = "https://gr.maharashtra.gov.in/Site/Upload/Government%20Resolutions/Marathi/"
    rows = [  # the Marathi rows come first in the file: English is taken first all the same
        {**_row("202612011200000001", "वित्त विभाग (२३ जून २०२६ पर्यंत)", "2026-12-01"), "title": "मराठी शीर्षक",
         "source_url": f"{mr}202612011200000001.pdf", "lang": "mr"},
        {**_row("202612011200000001", "Finance Department", "2026-12-01"), "title": "English title",
         "source_url": f"{en}202612011200000001.pdf", "lang": "en"},
        {**_row("202612021200000002", "Finance Department", "2026-12-02"), "lang": "en"},
    ]
    run_dir = tmp_path / "crawl" / "2026-12-05T1200-both"
    run_dir.mkdir(parents=True)
    (run_dir / "rows.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")
    infos = tmp_path / "infos"
    counts = register.run(run_dir, infos, Depts(CONFIG))
    assert counts["new"] == 2 and counts["GRs seen in both languages"] == 1 and counts["GRs seen in English only"] == 1
    url = InfoStore(infos).load().get("urlinfos", "202612011200000001")
    assert url["department_code"] == "mahfin" and url["title"] == "English title" and url["title_mr"] == "मराठी शीर्षक"
    assert url["source_url"].startswith(en) and url["source_url_mr"].startswith(mr)
    assert url["department_listed_mr"].startswith("वित्त")


def test_english_only_gr_gets_its_marathi_from_a_later_crawl(tmp_path):
    """The jobs read English only from December 11 to 22 (SPEC.md §5.1): a GR they found is given its Marathi title,
    department and link when a crawl in both languages lists it again; its English fields and its filing stay."""
    en = "https://gr.maharashtra.gov.in/Site/Upload/Government%20Resolutions/English/"
    mr = "https://gr.maharashtra.gov.in/Site/Upload/Government%20Resolutions/Marathi/"
    key = "202612151200000001"
    english = {**_row(key, "Finance Department", "2026-12-15"), "title": "English title",
               "source_url": f"{en}{key}.pdf", "lang": "en", "fetched_at_utc": "2026-12-15T18:00:00Z"}
    infos = tmp_path / "infos"
    first = tmp_path / "crawl" / "2026-12-15T1800-crawl"
    first.mkdir(parents=True)
    (first / "rows.jsonl").write_text(json.dumps(english) + "\n")
    assert register.run(first, infos, Depts(CONFIG))["new"] == 1
    url = InfoStore(infos).load().get("urlinfos", key)
    assert url["title_en"] == "English title" and "title_mr" not in url

    later = tmp_path / "crawl" / "2026-12-26T0400-crawl"
    later.mkdir()
    marathi = {**_row(key, "वित्त विभाग (२३ जून २०२६ पर्यंत)", "2026-12-15"), "title": "मराठी शीर्षक",
               "source_url": f"{mr}{key}.pdf", "lang": "mr", "fetched_at_utc": "2026-12-26T04:00:01Z"}
    rows = [{**english, "fetched_at_utc": "2026-12-26T04:00:00Z"}, marathi]
    (later / "rows.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")
    counts = register.run(later, infos, Depts(CONFIG))
    assert counts["known"] == 1 and counts["new"] == 0
    assert counts["Marathi title, department and link recorded or updated"] == 1
    store = InfoStore(infos).load()
    url = store.get("urlinfos", key)
    assert url["title_mr"] == "मराठी शीर्षक" and url["source_url_mr"] == f"{mr}{key}.pdf"
    assert url["department_listed_mr"].startswith("वित्त")
    assert url["title"] == "English title" and url["source_url"] == f"{en}{key}.pdf"
    assert url["department_code"] == "mahfin" and url["listed_in"] == ["mahfin"]
    assert store.where[key] == ("mahfin", "2026") and url["last_seen_utc"] == "2026-12-26T04:00:01Z"


def test_one_code_two_grs_get_their_own_keys(tmp_path):
    infos = tmp_path / "infos"
    first = tmp_path / "crawl" / "2026-12-01T1200-crawl"
    first.mkdir(parents=True)
    code = "202305111712523809"
    (first / "rows.jsonl").write_text(json.dumps({**_row(code, "Finance Department", "2023-05-11"),
                                                  "unique_code": code + "...."}) + "\n")
    register.run(first, infos, Depts(CONFIG))
    later = tmp_path / "crawl" / "2026-12-06T1200-dates"
    later.mkdir()
    rows = [
        {**_row(code, "Finance Department", "2023-05-11"), "unique_code": code + "....", "lang": "en"},
        {**_row(code, "Housing Department", "2023-05-11"), "unique_code": code + "......", "title": "Dharavi",
         "source_url": f"{BASE}{code}.......pdf", "lang": "en"},
        {**_row(code, "Finance Department", "2023-05-11"), "unique_code": code + ".........", "title": "Another",
         "source_url": f"{BASE}{code}..........pdf", "lang": "en"},
    ]
    (later / "rows.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    counts = register.run(later, infos, Depts(CONFIG))
    assert counts["new, a second GR under a code (suffixed key)"] == 2 and counts["known"] == 1
    store = InfoStore(infos).load()
    housing = store.get("urlinfos", code + "09")  # Housing's portal option
    assert housing["department_code"] == "mahhouse" and housing["suffix_of"] == code and housing["title"] == "Dharavi"
    assert housing["unique_code"] == code + "......" and all(store.get(k, code + "09") for k in KINDS)
    dotted = store.get("urlinfos", code + "0009")  # Finance again, nine dots
    assert dotted["department_code"] == "mahfin" and dotted["key_suffix"] == "0009" and dotted["title"] == "Another"
    assert store.get("urlinfos", code)["department_code"] == "mahfin"  # the GR we had keeps its key
    again = register.run(later, infos, Depts(CONFIG))  # the same run again: nothing new
    assert again["new"] == 0 and again["known"] == 3


def test_a_real_code_equal_to_a_suffixed_key_stops(tmp_path):
    import pytest
    infos = tmp_path / "infos"
    run_dir = tmp_path / "crawl" / "2026-12-06T1200-dates"
    run_dir.mkdir(parents=True)
    code = "202305111712523809"
    rows = [_row(code, "Finance Department", "2023-05-12"), _row(code, "Housing Department", "2023-05-11"),
            _row(code + "09", "Finance Department", "2023-05-11")]
    (run_dir / "rows.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    with pytest.raises(register.KeyCollision):
        register.run(run_dir, infos, Depts(CONFIG))


def _write(run_dir, rows):
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "rows.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")


def test_tail_numbers():
    assert register.tail_number("202303292145018217") == 0
    assert register.tail_number("202303292145018217.........") == 9
    assert register.tail_number("202311021332441019‍...") == 3
    assert register.tail_number("202208291531400606…") == 50 and register.tail_number("202112221158346404-") == 50


def test_marketing_and_textiles_by_the_code(tmp_path):
    # the site's English labels for these two are swapped: the code's last two digits decide
    rows = [{**_row("202612041224295536", "Marketing Department (From 24-June-2026)", "2026-12-04"), "lang": "en"},
            {**_row("202612041540388856", "Textiles Department (From 24-June-2026)", "2026-12-04"), "lang": "en"}]
    _write(tmp_path / "crawl" / "2026-12-07T1200-both", rows)
    register.run(tmp_path / "crawl" / "2026-12-07T1200-both", tmp_path / "infos", Depts(CONFIG))
    store = InfoStore(tmp_path / "infos").load()
    assert store.get("urlinfos", "202612041224295536")["department_code"] == "mahtex2026"
    assert store.get("urlinfos", "202612041540388856")["department_code"] == "mahmkt2026"


def test_marathi_wins_and_site_dates_and_name_codes(tmp_path):
    infos = tmp_path / "infos"
    _write(tmp_path / "crawl" / "2026-12-01T1200-crawl", [_row("202612011200000005", "Finance Department", "2026-12-01")])
    register.run(tmp_path / "crawl" / "2026-12-01T1200-crawl", infos, Depts(CONFIG))
    rows = [  # the same GR, page 1 place 0, in both languages; English says Housing, Marathi says Finance
        {**_row("202612021200000005", "Housing Department", "2026-12-02"), "lang": "en"},
        {**_row("202612021200000005", "वित्त विभाग (२३ जून २०२६ पर्यंत)", "2026-12-02"), "lang": "mr"},
        {**_row("202612011200000005", "Finance Department", "2026-11-30"), "position": 1, "lang": "en"},
        {**_row("", "Planning Department", "2012-05-15"), "unique_code": "Mregs-clerk in Panchat Samiti",
         "source_url": f"{BASE}Mregs-clerk%20in%20Panchat%20Samiti.pdf", "position": 2, "lang": "en"},
    ]
    run_dir = tmp_path / "crawl" / "2026-12-07T1200-both"
    _write(run_dir, rows)
    counts = register.run(run_dir, infos, Depts(CONFIG))
    store = InfoStore(infos).load()
    assert store.get("urlinfos", "202612021200000005")["department_code"] == "mahfin"
    assert any(k.startswith("English and Marathi rows disagree") for k in counts)
    known = store.get("urlinfos", "202612011200000005")
    assert known["record_date"] == "2026-12-01" and known["gr_date"] == "2026-11-30"  # the site's; ours kept
    assert "gr_date_site" not in known and store.where["201205154727041526"]
    assert store.get("urlinfos", "201205154727041526") is not None  # the name-code table's key, not a new one
