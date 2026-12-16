from mahgetgrs_import import hfinfo, hf_zip
from mahgetgrs_import.lib.hashes import sha1_b32_bytes
from mahgetgrs_import.lib.infos import InfoStore, new_status_row, on_hf
from mahgetgrs_import.lib.zips import members, write_stored


def _gr(store, key, dept, gr_date, pdf=None, hf=None):
    store.put("urlinfos", {"record_key": key, "unique_code": key, "gr_date": gr_date, "record_date": gr_date, "department_code": dept,
                           "listed_in": [dept], "title": "x"}, dept, gr_date[:4])
    dl = new_status_row(key, "success" if pdf else "not_attempted")
    if pdf:
        dl.update(pdf_check="valid", sha1=sha1_b32_bytes(pdf))
    store.put("downloadinfos", dl)
    h = new_status_row(key, "success" if hf else "not_attempted")
    if hf:
        h.update(path=hf[0], member=hf[1])
    store.put("hfinfos", h)


def test_pack_new_and_moved(tmp_path):
    infos, pdfs, lfs = tmp_path / "infos", tmp_path / "pdfs", tmp_path / "LFS"
    old, moving = b"%PDF-1.4 old", b"%PDF-1.4 moving"
    # the dataset: mahfin 2026-07 holds one GR of its own and one that belongs to mahtex2026
    (lfs / "pdfs/mahfin").mkdir(parents=True)
    write_stored(lfs / "pdfs/mahfin/2026-07.zip", {"202607010000000005.pdf": old, "202607010000000036.pdf": moving})
    (lfs / "pdfs/mahfin/mahfin_files.txt").write_text("2026-07/202607010000000005.pdf\n2026-07/202607010000000036.pdf\n")
    (lfs / "pdfs/mahfin/mahfin_index.tsv").write_text(hf_zip.INDEX_HEADER + "\n")
    store = InfoStore(infos)
    _gr(store, "202607010000000005", "mahfin", "2026-07-01", old, ("pdfs/mahfin/2026-07.zip", "202607010000000005.pdf"))
    _gr(store, "202607010000000036", "mahtex2026", "2026-07-01", moving,
        ("pdfs/mahfin/2026-07.zip", "202607010000000036.pdf"))
    new = b"%PDF-1.4 new one"
    _gr(store, "202607020000000005", "mahfin", "2026-07-02", new)
    store.save()
    (pdfs / "mahfin/2026-07").mkdir(parents=True)
    (pdfs / "mahfin/2026-07/202607020000000005.pdf").write_bytes(new)
    (pdfs / "mahfin/2026-07/202607030000000005.invalid.pdf").write_bytes(b"")  # never packed

    assert hf_zip.run(infos, pdfs, lfs, dry_run=True)["zips to write"] == 2
    counts = hf_zip.run(infos, pdfs, lfs)
    assert counts["PDFs packed"] == 2 and counts["zips written"] == 2
    fin = {m.name for m in members(lfs / "pdfs/mahfin/2026-07.zip")}
    assert fin == {"202607010000000005.pdf", "202607020000000005.pdf"}
    assert {m.name for m in members(lfs / "pdfs/mahtex2026/2026-07.zip")} == {"202607010000000036.pdf"}
    assert (lfs / "pdfs/mahtex2026/mahtex2026_files.txt").read_text() == "2026-07/202607010000000036.pdf\n"
    assert "202607010000000036" not in (lfs / "pdfs/mahfin/mahfin_files.txt").read_text()
    rows = (lfs / "pdfs/mahfin/mahfin_index.tsv").read_text().splitlines()[1:]
    raw = (lfs / "pdfs/mahfin/2026-07.zip").read_bytes()
    for row in rows:  # every range gives the member's bytes
        z, m, start, end, size, sha1 = row.split("\t")
        assert sha1_b32_bytes(raw[int(start):int(end) + 1]) == sha1
    upload = (lfs / "to_upload.txt").read_text().split()
    assert "pdfs/mahtex2026/2026-07.zip" in upload and "pdfs/mahfin/mahfin_index.tsv" in upload
    after = InfoStore(infos).load()
    hf = after.get("hfinfos", "202607020000000005")
    assert hf["status"] == "packed" and hf["path"] == "pdfs/mahfin/2026-07.zip" and not on_hf(hf)
    assert hf_zip.run(infos, pdfs, lfs, dry_run=True)["zips to write"] == 0  # nothing left
    # hfinfo, reading the local files lists, leaves packed as packed
    counts = hfinfo.run(lfs, infos)
    assert counts["packed here, not pushed yet: left as is"] == 2
    assert InfoStore(infos).load().get("hfinfos", "202607020000000005")["status"] == "packed"


def test_missing_zips_listed(tmp_path):
    infos, pdfs, lfs = tmp_path / "infos", tmp_path / "pdfs", tmp_path / "LFS"
    (lfs / "pdfs/mahfin").mkdir(parents=True)
    (lfs / "pdfs/mahfin/mahfin_files.txt").write_text("2026-07/202607010000000005.pdf\n")  # on the dataset, not here
    store = InfoStore(infos)
    _gr(store, "202607020000000005", "mahfin", "2026-07-02", b"%PDF new")
    store.save()
    (pdfs / "mahfin/2026-07").mkdir(parents=True)
    (pdfs / "mahfin/2026-07/202607020000000005.pdf").write_bytes(b"%PDF new")
    assert hf_zip.missing_zips(hf_zip.plan(InfoStore(infos).load(), pdfs)[0], lfs) == ["pdfs/mahfin/2026-07.zip"]


def test_a_loose_file_into_its_zip(tmp_path):
    infos, pdfs, lfs = tmp_path / "infos", tmp_path / "pdfs", tmp_path / "LFS"
    data = b"%PDF-1.4 loose"
    (lfs / "pdfs/unknown/2025-05").mkdir(parents=True)
    (lfs / "pdfs/unknown/2025-05/202505010000000029.pdf").write_bytes(data)
    store = InfoStore(infos)
    _gr(store, "202505010000000029", "mahhome", "2025-05-01", data, ("pdfs/unknown/2025-05/202505010000000029.pdf", None))
    store.save()
    counts = hf_zip.run(infos, pdfs, lfs)
    assert counts["on HuggingFace as a loose file: into its zip"] == 1 and counts["PDFs packed"] == 1
    assert {m.name for m in members(lfs / "pdfs/mahhome/2025-05.zip")} == {"202505010000000029.pdf"}
    assert (lfs / "to_delete.txt").read_text().split() == ["pdfs/unknown/2025-05/202505010000000029.pdf"]


def test_check_lfs_after_hf_zip(tmp_path):
    from mahgetgrs_import import check_lfs
    infos, pdfs, lfs = tmp_path / "infos", tmp_path / "pdfs", tmp_path / "LFS"
    old = b"%PDF-1.4 old"
    (lfs / "pdfs/mahfin").mkdir(parents=True)
    write_stored(lfs / "pdfs/mahfin/2026-07.zip", {"202607010000000005.pdf": old})
    (lfs / "pdfs/mahfin/mahfin_files.txt").write_text("2026-07/202607010000000005.pdf\n")
    (lfs / "pdfs/mahfin/mahfin_index.tsv").write_text(hf_zip.INDEX_HEADER + "\n")
    store = InfoStore(infos)
    _gr(store, "202607010000000005", "mahfin", "2026-07-01", old, ("pdfs/mahfin/2026-07.zip", "202607010000000005.pdf"))
    new = b"%PDF-1.4 new"
    _gr(store, "202607020000000005", "mahfin", "2026-07-02", new)
    store.save()
    (pdfs / "mahfin/2026-07").mkdir(parents=True)
    (pdfs / "mahfin/2026-07/202607020000000005.pdf").write_bytes(new)
    hf_zip.run(infos, pdfs, lfs)
    problems, counts = check_lfs.run(infos, lfs, tmp_path / "check.md")
    assert problems == [] and counts["packed"] == 1 and counts["members read"] == 2
    # a files list that lost a line, and a zip whose bytes changed: both found
    (lfs / "pdfs/mahfin/mahfin_files.txt").write_text("2026-07/202607020000000005.pdf\n")
    raw = bytearray((lfs / "pdfs/mahfin/2026-07.zip").read_bytes())
    at = raw.find(b"new")
    raw[at] = ord("N")
    (lfs / "pdfs/mahfin/2026-07.zip").write_bytes(bytes(raw))
    problems, _ = check_lfs.run(infos, lfs, tmp_path / "check.md")
    kinds = " | ".join(problems)
    assert "files list and index differ" in kinds and "not its index SHA-1" in kinds
    assert "on HuggingFace or packed, not in its files list" in kinds


def test_no_index_no_packing(tmp_path):
    """A fresh job that fetched the files lists but not the indexes: hf_zip stops before writing anything, so the
    dataset's index is never replaced by one of the changed zip alone."""
    import pytest

    infos, pdfs, lfs = tmp_path / "infos", tmp_path / "pdfs", tmp_path / "LFS"
    (lfs / "pdfs/mahfin").mkdir(parents=True)
    write_stored(lfs / "pdfs/mahfin/2026-07.zip", {"202607010000000005.pdf": b"%PDF-1.4 old"})
    (lfs / "pdfs/mahfin/mahfin_files.txt").write_text("2026-06/202606010000000005.pdf\n2026-07/202607010000000005.pdf\n")
    store = InfoStore(infos)
    _gr(store, "202607020000000005", "mahfin", "2026-07-02", b"%PDF-1.4 new")
    store.save()
    (pdfs / "mahfin/2026-07").mkdir(parents=True)
    (pdfs / "mahfin/2026-07/202607020000000005.pdf").write_bytes(b"%PDF-1.4 new")
    with pytest.raises(SystemExit, match="make import"):
        hf_zip.run(infos, pdfs, lfs)
    assert not (lfs / "pdfs/mahfin/mahfin_index.tsv").exists() and not (lfs / "to_upload.txt").exists()


def test_one_writer_manifest(tmp_path):
    from mahgetgrs_import import check_lfs
    lfs, fresh = tmp_path / "LFS", tmp_path / "fresh"
    for root in (lfs, fresh):
        (root / "pdfs/mahfin").mkdir(parents=True)
        (root / "pdfs/mahfin/mahfin_files.txt").write_text("2026-12/a.pdf\n")
        (root / "pdfs/mahfin/mahfin_index.tsv").write_text("zip\tmember\tstart\tend\tsize\tsha1\n")
    assert check_lfs.manifest_compare(lfs, fresh)[0].endswith("run `make import` first")
    check_lfs.manifest_write(lfs)
    (lfs / "pdfs/mahfin/mahfin_files.txt").write_text("2026-12/a.pdf\n2023-06/b.pdf\n")  # our hf_zip: no matter
    assert check_lfs.manifest_compare(lfs, fresh) == []
    (fresh / "pdfs/mahfin/mahfin_index.tsv").write_text("zip\tmember\tstart\tend\tsize\tsha1\nx\ty\t1\t2\t2\tZ\n")
    assert check_lfs.manifest_compare(lfs, fresh) == [
        "changed on the dataset since `make import`: pdfs/mahfin/mahfin_index.tsv"]  # another push came between
