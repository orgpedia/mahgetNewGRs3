import sys
import zipfile
from pathlib import Path

from mahgetgrs_import import hfscan
from mahgetgrs_import.lib import zips
from mahgetgrs_import.lib.infos import InfoStore, new_status_row

sys.path.insert(0, str(Path(__file__).parent))
from test_pdfinfo import make_pdf  # noqa: E402


def _gr(store, key, dept, gr_date, unique_code=None):
    year = gr_date[:4]
    store.put("urlinfos", {"record_key": key, "unique_code": unique_code or key, "department_code": dept,
                           "gr_date": gr_date, "record_date": gr_date}, dept, year)
    hf = new_status_row(key, "success")
    hf.update(path=f"pdfs/{dept}/{gr_date[:7]}.zip", member=f"{unique_code or key}.pdf", sha1=None)
    store.put("hfinfos", hf)
    dl = new_status_row(key, "success")
    store.put("downloadinfos", dl)
    store.put("pdfinfos", new_status_row(key))


def test_a_department_measured_indexed_and_corrected(tmp_path):
    lfs, infos, pdfs = tmp_path / "lfs", tmp_path / "infos", tmp_path / "pdfs"
    folder = lfs / "pdfs" / "mahplan"
    folder.mkdir(parents=True)
    good = make_pdf(tmp_path / "good.pdf", [{"text": "one two three"}]).read_bytes()
    named = make_pdf(tmp_path / "named.pdf", [{"text": "guidelines"}]).read_bytes()
    store = InfoStore(infos)
    _gr(store, "201211090000000001", "mahplan", "2012-11-09")
    _gr(store, "201211090000000002", "mahplan", "2012-11-09")                       # corrupt on HF
    _gr(store, "201211091876595657", "mahplan", "2012-11-09", unique_code="Gr_13")  # named by its code
    _gr(store, "201205150000000003", "mahplan", "2012-05-15")
    store.save()
    with zipfile.ZipFile(folder / "2012-11.zip", "w", compression=zipfile.ZIP_DEFLATED) as z:   # compressed: stored again
        z.writestr("201211090000000001.pdf", good)
        z.writestr("201211090000000002.pdf", b"%PDF-1.4 broken")
        z.writestr("Gr_13.pdf", named)
    zips.write_stored(folder / "2012-05.zip", {"201205150000000003.pdf": good})
    (folder / "mahplan_files.txt").write_text("2012-05/201205150000000003.pdf\n2012-11/201211090000000001.pdf\n"
                                              "2012-11/201211090000000002.pdf\n2012-11/Gr_13.pdf\n")

    counts = hfscan.scan_department("mahplan", lfs, infos, pdfs)

    assert counts["valid"] == 3 and counts["to come off HuggingFace: corrupt"] == 1
    assert counts["renamed to <record_key>.pdf"] == 1
    assert not (folder / "2012-05.zip").exists()                 # nothing to correct: deleted once read
    corrected = folder / "2012-11.zip"
    assert sorted(m.name for m in zips.members(corrected)) == ["201211090000000001.pdf", "201211091876595657.pdf"]
    assert all(m.stored for m in zips.members(corrected))
    # each index line's range holds exactly that PDF
    raw = corrected.read_bytes()
    lines = (folder / "mahplan_index.tsv").read_text().splitlines()
    assert lines[0] == hfscan.INDEX_HEADER and len(lines) == 4
    for line in lines[1:]:
        zip_name, member, start, end, size, sha1 = line.split("\t")
        if zip_name.endswith("2012-11.zip"):
            assert raw[int(start):int(end) + 1] == zipfile.ZipFile(corrected).read(member)
    assert (folder / "mahplan_files.txt").read_text().splitlines() == [
        "2012-05/201205150000000003.pdf", "2012-11/201211090000000001.pdf", "2012-11/201211091876595657.pdf"]
    assert (lfs / "to_upload.txt").read_text().split() == ["pdfs/mahplan/2012-11.zip", "pdfs/mahplan/mahplan_files.txt"]
    after = InfoStore(infos).load()
    bad_dl = after.get("downloadinfos", "201211090000000002")
    assert bad_dl["status"] == "failed" and bad_dl["pdf_check"] == "corrupt"
    bad = after.get("hfinfos", "201211090000000002")
    assert bad["status"] == "to_remove" and bad["error"] == "corrupt" and "to_remove" not in bad
    assert not list(pdfs.rglob("201211090000000002*"))  # its bytes are not kept (import.md 1.2 §I7 rule 4)
    renamed = after.get("hfinfos", "201211091876595657")
    assert renamed["member"] == "201211091876595657.pdf" and len(renamed["sha1"]) == 32
    assert after.get("pdfinfos", "201211090000000001")["word_count"] == 3
    assert after.get("downloadinfos", "201205150000000003")["pdf_check"] == "valid"
