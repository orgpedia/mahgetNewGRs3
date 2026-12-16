import json
import base64
import hashlib

from mahgetgrs_import.lib.infos import InfoStore, new_status_row
from mahgetgrs_import.lib.zips import write_stored
from mahgetgrs_import.onetime import from_archive

from test_download import PDF


class Response:
    def __init__(self, status=200, body=b"", data=None):
        self.status_code, self.content, self._data, self.headers = status, body, data, {}

    def json(self):
        return self._data


class FakeArchive:
    """archive.org: each item's file list, and its files."""

    def __init__(self, items):
        self.items = items

    def get(self, url, timeout=None, allow_redirects=True):
        if "/metadata/" in url:
            ident = url.rsplit("/", 1)[1]
            files = [{"name": n, "source": "original", "size": len(b), "sha1": sha1}
                     for n, (b, sha1) in self.items.get(ident, {}).items()]
            return Response(200, data={"files": files})
        ident, name = url.split("/download/")[1].split("/", 1)
        body = self.items.get(ident, {}).get(name)
        return Response(200, body[0]) if body else Response(404)


def _gr(store, key, archived=True):
    store.put("urlinfos", {"record_key": key, "unique_code": key, "department_code": "mahfin",
                           "gr_date": "2023-05-11", "record_date": "2023-05-11"}, "mahfin", "2023")
    dl = new_status_row(key, "failed")
    dl.update(attempts=3, http_status=404, error="http 404")
    store.put("downloadinfos", dl)
    store.put("hfinfos", new_status_row(key))
    ar = new_status_row(key, "success" if archived else "not_attempted")
    ar["identifier"] = f"in.gov.maharashtra.gr.{key}" if archived else None
    store.put("archiveinfos", ar)


def test_fetch_then_record(tmp_path, monkeypatch):
    monkeypatch.setattr(from_archive, "_sleep", lambda s: None)
    infos, pdfs, stage = tmp_path / "infos", tmp_path / "pdfs", tmp_path / "stage"
    store = InfoStore(infos)
    for key, archived in (("202305111712523809", True), ("202305111712523810", True), ("202305111712523811", False)):
        _gr(store, key, archived)
    store.save()
    before = {p: p.read_bytes() for p in infos.rglob("*.jsonl")}
    good = hashlib.sha1(PDF).hexdigest()
    session = FakeArchive({
        "in.gov.maharashtra.gr.202305111712523809": {"202305111712523809.pdf": (PDF, good),
                                                     "202305111712523809_djvu.txt": (b"x", None)},
        "in.gov.maharashtra.gr.202305111712523810": {"other.pdf": (PDF, "0" * 40)},  # another name; not its SHA-1
    })
    assert from_archive.fetch(infos, pdfs, stage, dry_run=True)["selected"] == 2
    counts = from_archive.fetch(infos, pdfs, stage, session=session, workers=3)
    assert counts["copied"] == 1 and counts["not copied"] == 1
    # fetch wrote nothing in the infos or import/pdfs: only the stage
    assert {p: p.read_bytes() for p in infos.rglob("*.jsonl")} == before and not pdfs.exists()
    assert (stage / "mahfin/2023-05/202305111712523809.pdf").read_bytes() == PDF
    lines = [json.loads(x) for x in (stage / "results.jsonl").read_text().splitlines()]
    assert {x["record_key"]: x.get("checked") for x in lines}["202305111712523809"] == "length"  # one request
    assert from_archive.fetch(infos, pdfs, stage, dry_run=True)["selected"] == 1  # the one not copied: tried again
    counts = from_archive.record(infos, pdfs, stage)
    assert counts["recorded"] == 1 and counts["not copied (left as it was; see results.jsonl)"] == 1
    assert (pdfs / "mahfin/2023-05/202305111712523809.pdf").read_bytes() == PDF
    dl = InfoStore(infos).load().get("downloadinfos", "202305111712523809")
    assert dl["status"] == "success" and dl["source"] == "archive.org" and dl["pdf_check"] == "valid"
    assert dl["sha1"] == base64.b32encode(bytes.fromhex(good)).decode() and dl["attempts"] == 3
    assert InfoStore(infos).load().get("downloadinfos", "202305111712523810")["status"] == "failed"
    assert from_archive.record(infos, pdfs, stage)["recorded"] == 1  # again: nothing breaks


def test_stale_zips(tmp_path):
    lfs = tmp_path / "LFS"
    (lfs / "pdfs/mahfin").mkdir(parents=True)
    write_stored(lfs / "pdfs/mahfin/2023-05.zip", {"a.pdf": b"%PDF a"})
    write_stored(lfs / "pdfs/mahfin/2023-06.zip", {"b.pdf": b"%PDF b"})
    # the dataset's index: 2023-06 as here, 2023-05 with a member the CI job added since
    from mahgetgrs_import.lib.zips import members
    rows = ["zip\tmember\tstart\tend\tsize\tsha1"]
    for m in members(lfs / "pdfs/mahfin/2023-06.zip"):
        rows.append(f"pdfs/mahfin/2023-06.zip\t{m.name}\t{m.start}\t{m.end}\t{m.size}\tX")
    rows.append("pdfs/mahfin/2023-05.zip\tc.pdf\t1\t2\t2\tX")
    (lfs / "pdfs/mahfin/mahfin_index.tsv").write_text("\n".join(rows) + "\n")
    counts = from_archive.stale_zips(lfs)
    assert counts["zips older than the dataset's: renamed .stale"] == 1
    assert (lfs / "pdfs/mahfin/2023-05.zip.stale").exists() and (lfs / "pdfs/mahfin/2023-06.zip").exists()
