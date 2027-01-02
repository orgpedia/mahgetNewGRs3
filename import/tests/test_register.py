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
    # a later crawl: known, seen again, now listed under another department's name: the same GR (the new site
    # relabels departments), ours kept, the difference written to the run's differs.tsv
    later = tmp_path / "crawl" / "2026-12-05T1500-daily"
    later.mkdir()
    (later / "rows.jsonl").write_text(json.dumps(_row("202612011200000001", "Agriculture, Dairy Development, Animal Husbandry and Fisheries Department", "2026-12-01")) + "\n")
    assert register.latest_run(tmp_path / "crawl") == later
    counts = register.run(later, infos, Depts(CONFIG))
    assert counts["known"] == 1 and counts["new"] == 0
    assert counts["known, the site lists it under another department (ours kept)"] == 1
    store = InfoStore(infos).load()
    assert store.get("urlinfos", "20261201120000000101") is None
    url = store.get("urlinfos", "202612011200000001")
    assert url["listed_in"] == ["mahagri2026"] and url["department_listed"] == "Agriculture Department (Since 24-June-2026)"
    assert "department_code\tmahagri2026\tmahagri" in (later / "differs.tsv").read_text(encoding="utf-8")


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
    assert counts["Marathi title, department or link recorded (we had none)"] == 1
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


NEW = "https://gr.maharashtra.gov.in/gr/"


def _new_row(code, dept, date, title, lang, en_link=True):
    """A row of the new site: both listings give both links (the English one for most GRs before December 24, 2026)."""
    return {"sn": "1", "department_listed": dept, "title": title, "unique_code": code, "gr_date": date,
            "gr_date_listed": "", "size_kb": "100 KB", "source_url": f"{NEW}{code}/mr", "page": 1, "position": 0,
            "pdf_mr": f"{NEW}{code}/mr", "pdf_en": f"{NEW}{code}/en" if en_link else "", "lang": lang,
            "fetched_at_utc": "2026-12-27T10:00:00Z"}


def test_a_new_gr_from_the_new_site(tmp_path):
    code = "202612242250046946"
    _write(tmp_path / "crawl" / "2026-12-27T1000-crawl", [
        _new_row(code, "General Administration Department (after 23-June-2026)", "2026-12-24", "English title", "en", False),
        _new_row(code, "सामान्य प्रशासन विभाग (२३ जून २०२६ नंतर)", "2026-12-24", "मराठी शीर्षक", "mr", False)])
    counts = register.run(tmp_path / "crawl" / "2026-12-27T1000-crawl", tmp_path / "infos", Depts(CONFIG))
    assert counts["new"] == 1 and counts["GRs seen in both languages"] == 1
    assert not any(k.startswith("department not decided") for k in counts)
    url = InfoStore(tmp_path / "infos").load().get("urlinfos", code)
    assert url["department_code"] == "mahadmin" and url["title"] == "English title" and url["title_mr"] == "मराठी शीर्षक"
    assert url["source_url"] == url["source_url_mr"] == f"{NEW}{code}/mr" and "source_url_en" not in url


def test_a_known_gr_keeps_ours(tmp_path):
    """December 27, 2026: the new site's titles and department names are not always right; ours stay, the
    differences go to the run's differs.tsv; a field we lack is taken."""
    en = "https://gr.maharashtra.gov.in/Site/Upload/Government%20Resolutions/English/"
    code = "202608061326119826"
    infos = tmp_path / "infos"
    first = {**_row(code, "Water Conservation Department (Till 23-June-2026)", "2026-08-06"), "lang": "en",
             "title": "Fund distribution for projects of 0 to 100 hectares"}
    _write(tmp_path / "crawl" / "2026-12-07T1200-both", [first])
    register.run(tmp_path / "crawl" / "2026-12-07T1200-both", infos, Depts(CONFIG))
    run_dir = tmp_path / "crawl" / "2026-12-27T1000-crawl"
    _write(run_dir, [
        _new_row(code, "Water Conservation Department(Till 23-June-2026)", "2026-08-06",
                 "Fund distribution for projects of 0 to 100 hectares,0", "en"),
        _new_row(code, "जलसंधारण विभाग (२३ जून २०२६ पर्यंत)", "2026-08-06", "ते 100 हे. प्रकल्पांसाठी", "mr")])
    counts = register.run(run_dir, infos, Depts(CONFIG))
    url = InfoStore(infos).load().get("urlinfos", code)
    assert url["title"] == url["title_en"] == "Fund distribution for projects of 0 to 100 hectares"
    assert url["department_listed_en"] == "Water Conservation Department (Till 23-June-2026)"
    assert url["source_url"] == url["source_url_en"] == f"{en}{code}.pdf"  # our links stay
    assert url["title_mr"] == "ते 100 हे. प्रकल्पांसाठी" and url["source_url_mr"] == f"{NEW}{code}/mr"  # we had none
    assert url["last_seen_utc"] == "2026-12-27T10:00:00Z"
    assert counts["known, the site's title_en differs (ours kept)"] == 1
    assert counts["known, the site's department_listed_en differs (ours kept)"] == 1
    differs = (run_dir / "differs.tsv").read_text(encoding="utf-8")
    assert "title_en\tFund distribution for projects of 0 to 100 hectares\tFund distribution for projects of 0 to 100 hectares,0" in differs


def test_a_longer_code_is_the_gr_we_hold(tmp_path):
    """The new site adds 4 or 5 digits to many older GRs' codes: such a code is the GR we hold, never a new one."""
    infos = tmp_path / "infos"
    ours = "20110520105852001"
    _write(tmp_path / "crawl" / "2026-12-01T1200-crawl", [{**_row(ours, "Finance Department", "2011-03-01"), "lang": "en"}])
    register.run(tmp_path / "crawl" / "2026-12-01T1200-crawl", infos, Depts(CONFIG))
    run_dir = tmp_path / "crawl" / "2026-12-27T1000-crawl"
    _write(run_dir, [_new_row(ours + "19438", "Finance Department", "2011-03-01", "A GR", "en"),
                     _new_row(ours + "19438", "वित्त विभाग", "2011-03-01", "एक शासन निर्णय", "mr")])
    counts = register.run(run_dir, infos, Depts(CONFIG))
    assert counts["new"] == 0 and counts["known"] == 1
    assert counts["known, the site shows another code for it (unique_code_site)"] == 1
    store = InfoStore(infos).load()
    url = store.get("urlinfos", ours)
    assert url["unique_code"] == ours and url["unique_code_site"] == ours + "19438" and url["title_mr"] == "एक शासन निर्णय"
    assert store.get("urlinfos", ours + "19438") is None


def test_2027_grs_go_to_one_folder(tmp_path):
    """settings.yml year_folders: by the listing's date, the department kept; 2026 and unknown departments as before."""
    from mahgetgrs_import.download import pdf_path
    from mahgetgrs_import.lib.infos import folder_of
    infos = tmp_path / "infos"
    _write(tmp_path / "crawl" / "2027-01-02T1000-crawl", [
        _row("202701011530105102", "Agriculture, Dairy Development, Animal Husbandry and Fisheries Department", "2027-01-01"),
        _row("202612311530105102", "General Administration Department", "2026-12-31"),
        _row("202701011530105203", "No Such Department", "2027-01-01")])
    run = tmp_path / "crawl" / "2027-01-02T1000-crawl"
    counts = register.run(run, infos, Depts(CONFIG))
    assert counts["new, filed under mahgr2027"] == 1
    store = InfoStore(infos).load()
    one, old, lost = (store.get("urlinfos", k) for k in ("202701011530105102", "202612311530105102", "202701011530105203"))
    assert store.where["202701011530105102"] == ("mahgr2027", "2027")
    assert (one["department_code"], folder_of(one)) == ("mahagri", "mahgr2027")
    assert pdf_path(tmp_path, one, one["record_key"]).parent == tmp_path / "mahgr2027" / "2027-01"
    assert store.where["202612311530105102"] == ("mahadmin", "2026") and "filed_under" not in old
    assert store.where["202701011530105203"] == ("unknown", "2027") and "filed_under" not in lost
    again = register.run(run, infos, Depts(CONFIG))  # the same run again: nothing new, nothing moved
    assert again["new"] == 0


def test_marketing_and_textiles_codes_exchanged_since_the_new_site(tmp_path):
    rows = [{**_row("202612281720088136", "Marketing Department (From 24-June-2026)", "2026-12-28"), "lang": "en"},
            {**_row("202612241714585256", "Textiles Department (From 24-June-2026)", "2026-12-24"), "lang": "en"},
            {**_row("202612231224458436", "Marketing Department (From 24-June-2026)", "2026-12-23"), "lang": "en"}]
    _write(tmp_path / "crawl" / "2026-12-29T1200-crawl", rows)
    register.run(tmp_path / "crawl" / "2026-12-29T1200-crawl", tmp_path / "infos", Depts(CONFIG))
    store = InfoStore(tmp_path / "infos").load()
    assert [store.get("urlinfos", r["unique_code"])["department_code"] for r in rows] == ["mahmkt2026", "mahtex2026", "mahtex2026"]
