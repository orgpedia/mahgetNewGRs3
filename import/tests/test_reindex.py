from mahgetgrs_import.lib.zips import members, write_stored
from mahgetgrs_import.onetime import reindex


def test_rebuild_from_the_zip(tmp_path):
    lfs = tmp_path / "LFS"
    (lfs / "pdfs/mahurb").mkdir(parents=True)
    # the dataset's zip, as the other push wrote it: three members
    write_stored(lfs / "pdfs/mahurb/2026-12.zip", {"a.pdf": b"%PDF a", "b.pdf": b"%PDF bb", "c.pdf": b"%PDF ccc"})
    # the index and files list as the later push left them: only a.pdf, at an older offset; another month untouched
    (lfs / "pdfs/mahurb/mahurb_index.tsv").write_text(
        reindex.HEADER + "\npdfs/mahurb/2026-11.zip\tz.pdf\t30\t40\t11\tZZ\npdfs/mahurb/2026-12.zip\ta.pdf\t1\t2\t6\tOLD\n")
    (lfs / "pdfs/mahurb/mahurb_files.txt").write_text("2026-11/z.pdf\n2026-12/a.pdf\n")
    assert reindex.rebuild(lfs, ["pdfs/mahurb/2026-12.zip"], dry_run=True)["index rows new or corrected"] == 3
    counts = reindex.rebuild(lfs, ["pdfs/mahurb/2026-12.zip"])
    assert counts["files-list lines added"] == 2 and counts["index rows that were wrong, gone"] == 1
    rows = (lfs / "pdfs/mahurb/mahurb_index.tsv").read_text().splitlines()
    assert rows[0] == reindex.HEADER and rows[1].startswith("pdfs/mahurb/2026-11.zip\tz.pdf")  # left as it was
    raw = (lfs / "pdfs/mahurb/2026-12.zip").read_bytes()
    got = {r.split("\t")[1]: raw[int(r.split("\t")[2]):int(r.split("\t")[3]) + 1] for r in rows[2:]}
    assert got == {"a.pdf": b"%PDF a", "b.pdf": b"%PDF bb", "c.pdf": b"%PDF ccc"}  # every range gives its bytes
    assert (lfs / "pdfs/mahurb/mahurb_files.txt").read_text().split() == \
        ["2026-11/z.pdf", "2026-12/a.pdf", "2026-12/b.pdf", "2026-12/c.pdf"]
    assert set((lfs / "to_upload.txt").read_text().split()) == {"pdfs/mahurb/mahurb_index.tsv",
                                                               "pdfs/mahurb/mahurb_files.txt"}
    assert reindex.rebuild(lfs, ["pdfs/mahurb/2026-12.zip"])["index rows new or corrected"] == 0  # again: nothing
