from mahgetgrs_import import hfinfo
from mahgetgrs_import.lib.infos import InfoStore, new_status_row
from mahgetgrs_import.lib.zips import write_stored


def _record(store, key, dept, year, hf_status, path=None):
    store.put("urlinfos", {"record_key": key, "department_code": dept, "gr_date": f"{year}-03-01", "record_date": f"{year}-03-01"}, dept, year)
    hf = new_status_row(key, hf_status)
    hf["path"] = path
    store.put("hfinfos", hf)
    store.put("downloadinfos", new_status_row(key, "not_attempted"))


def test_files_lists_are_the_truth(tmp_path):
    infos, lfs = tmp_path / "infos", tmp_path / "lfs"
    store = InfoStore(infos)
    _record(store, "111", "mahfin", "2026", "not_attempted")                 # listed: now on HF
    _record(store, "222", "mahfin", "2026", "success", "pdfs/mahfin/2026-01.zip")  # listed elsewhere: path set right
    _record(store, "333", "mahfin", "2026", "success", "pdfs/mahfin/2026-03.zip")  # in no list: not on HF
    _record(store, "444", "unknown", "2025", "success", "pdfs/unknown/2025-05/444.pdf")  # loose: left
    _record(store, "555", "mahfin", "2023", "success", "pdfs/mahfin/2023-03.zip")  # in no list, PDF not here
    dl = store.get("downloadinfos", "555"); dl["status"] = "success"; store.put("downloadinfos", dl)
    _record(store, "201211190000000001", "mahfin", "2012", "not_attempted")              # portal code GR_19.11
    url = store.get("urlinfos", "201211190000000001"); url["unique_code"] = "GR_19.11"; store.put("urlinfos", url)
    store.save()
    (lfs / "pdfs" / "mahfin").mkdir(parents=True)
    (lfs / "pdfs" / "mahfin" / "mahfin_files.txt").write_text("2026-03/111.pdf\n2026-03/222.pdf\n2026-03/999.pdf\n2012-11/GR_19.11.pdf\n")

    counts = hfinfo.run(lfs, infos, tmp_path / "pdfs")

    after = InfoStore(infos).load()
    assert after.get("hfinfos", "111")["status"] == "success"
    assert after.get("hfinfos", "111")["path"] == "pdfs/mahfin/2026-03.zip"
    assert after.get("hfinfos", "111")["member"] == "111.pdf"
    assert after.get("downloadinfos", "111")["status"] == "not_attempted"  # hfinfo writes hfinfos only (§I3)
    assert after.get("hfinfos", "222")["path"] == "pdfs/mahfin/2026-03.zip"
    assert after.get("hfinfos", "333")["status"] == "not_attempted"
    assert after.get("hfinfos", "444")["status"] == "success"
    assert counts["listed, not in the infos"] == 1
    named = after.get("hfinfos", "201211190000000001")
    assert named["status"] == "success" and named["member"] == "GR_19.11.pdf" and named["path"] == "pdfs/mahfin/2012-11.zip"
    assert after.get("downloadinfos", "555")["status"] == "success"  # left: download takes it again (no file here)
    assert after.get("hfinfos", "555")["status"] == "not_attempted"


def test_packed_becomes_success_after_a_push_and_to_remove_taken_off(tmp_path):
    infos, lfs = tmp_path / "infos", tmp_path / "lfs"
    store = InfoStore(infos)
    _record(store, "111", "mahfin", "2026", "packed", "pdfs/mahfin/2026-03.zip")
    hf = store.get("hfinfos", "111"); hf["member"] = "111.pdf"; store.put("hfinfos", hf)
    _record(store, "222", "mahfin", "2026", "to_remove", "pdfs/mahfin/2026-03.zip")
    store.save()
    (lfs / "pdfs" / "mahfin").mkdir(parents=True)
    (lfs / "pdfs" / "mahfin" / "mahfin_files.txt").write_text("2026-03/111.pdf\n")
    write_stored(lfs / "pdfs/mahfin/2026-03.zip", {"111.pdf": b"%PDF-1.4 111"})  # packed here: the zip holds it
    hfinfo.run(lfs, infos)
    assert InfoStore(infos).load().get("hfinfos", "111")["status"] == "packed"  # not pushed yet
    hfinfo.run(lfs, infos, pushed=True)
    after = InfoStore(infos).load()
    assert after.get("hfinfos", "111")["status"] == "success"
    assert after.get("hfinfos", "222")["status"] == "not_attempted"  # its bad copy is no longer listed


def test_packed_somewhere_else_and_never_pushed_goes_back(tmp_path):
    """A job packed these on its runner and its push stopped (December 19, 2026): no zip here holds them."""
    infos, lfs = tmp_path / "infos", tmp_path / "lfs"
    store = InfoStore(infos)
    for key, path in [("111", "pdfs/mahfin/2026-12.zip"),    # zip here holds it: waiting for its push
                      ("222", "pdfs/mahfin/2026-12.zip"),    # zip here, not holding it
                      ("333", "pdfs/mahdis/2026-12.zip"),    # no zip here, in no files list
                      ("444", "pdfs/mahhome/2026-12.zip")]:  # moved, never pushed: still where the lists say
        _record(store, key, "mahhome" if key == "444" else "mahfin", "2026", "packed", path)
        hf = store.get("hfinfos", key); hf["member"] = f"{key}.pdf"; hf["size"] = 12; store.put("hfinfos", hf)
    store.save()
    for dept, lines in [("mahfin", "2026-12/111.pdf\n2026-12/222.pdf\n"), ("unknown", "2026-12/444.pdf\n")]:
        (lfs / "pdfs" / dept).mkdir(parents=True)
        (lfs / "pdfs" / dept / f"{dept}_files.txt").write_text(lines)
    write_stored(lfs / "pdfs/mahfin/2026-12.zip", {"111.pdf": b"%PDF-1.4 111"})

    counts = hfinfo.run(lfs, infos)

    after = InfoStore(infos).load()
    assert after.get("hfinfos", "111")["status"] == "packed"
    assert after.get("hfinfos", "222")["status"] == "success"   # the local list names it, no zip here holds it
    assert after.get("hfinfos", "333")["status"] == "not_attempted"
    assert after.get("hfinfos", "333")["path"] is None
    moved = after.get("hfinfos", "444")
    assert moved["status"] == "success" and moved["path"] == "pdfs/unknown/2026-12.zip"  # hf_zip moves it again
    assert counts["packed elsewhere, never pushed: as the files lists have it"] == 2
    assert counts["packed elsewhere, never pushed, in no files list: set to not_attempted"] == 1
