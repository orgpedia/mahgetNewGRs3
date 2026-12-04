"""pdfinfo on PDFs written byte by byte here: no PDF file is kept in the repository."""

from pathlib import Path

import pytest

from mahgetGRs import pdfinfo
from mahgetGRs.lib.infos import InfoStore, new_status_row


def make_pdf(path: Path, pages: list[dict]) -> Path:
    """A small PDF: each page {'text': str, 'image': fraction of the page width and height, or 0}."""
    objects: list[bytes] = []

    def add(body: bytes) -> int:
        objects.append(body)
        return len(objects)

    font = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    image = add(b"<< /Type /XObject /Subtype /Image /Width 1 /Height 1 /ColorSpace /DeviceGray "
                b"/BitsPerComponent 8 /Length 1 >>\nstream\n\x80\nendstream")
    pages_id = len(objects) + 2 * len(pages) + 1
    kids = []
    for spec in pages:
        ops = b""
        if spec.get("text"):
            ops += b"BT /F1 12 Tf 50 700 Td (" + spec["text"].encode("latin-1") + b") Tj ET\n"
        if spec.get("image"):
            w, h = 612 * spec["image"], 792 * spec["image"]
            ops += f"q {w:.1f} 0 0 {h:.1f} 0 0 cm /Im1 Do Q\n".encode()
        content = add(b"<< /Length %d >>\nstream\n" % len(ops) + ops + b"endstream")
        kids.append(add(b"<< /Type /Page /Parent %d 0 R /MediaBox [0 0 612 792] /Contents %d 0 R "
                        b"/Resources << /Font << /F1 %d 0 R >> /XObject << /Im1 %d 0 R >> >> >>"
                        % (pages_id, content, font, image)))
    assert add(b"<< /Type /Pages /Kids [" + b" ".join(b"%d 0 R" % k for k in kids) + b"] /Count %d >>" % len(kids)) == pages_id
    catalog = add(b"<< /Type /Catalog /Pages %d 0 R >>" % pages_id)
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % number + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % o for o in offsets)
    out += b"trailer\n<< /Size %d /Root %d 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, catalog, xref)
    path.write_bytes(bytes(out))
    return path


def test_measure_text_and_images(tmp_path):
    pdf = make_pdf(tmp_path / "a.pdf", [
        {"text": "Government resolution of the State", "image": 0},
        {"text": "Annexure", "image": 0.9},   # a page-sized image: needs OCR
        {"text": "", "image": 0.3},           # a small image: a logo
    ])
    info = pdfinfo.measure(pdf)
    assert info["page_count"] == 3
    assert info["word_count"] == 6
    assert info["pages_with_images"] == 2
    assert info["pages_with_large_images"] == 1
    assert info["fonts"] == [{"name": "Helvetica", "word_count": 6, "script_word_counts": {"Latin": 6}}]


def test_empty_and_corrupt(tmp_path):
    (tmp_path / "zero.pdf").write_bytes(b"")
    with pytest.raises(pdfinfo.PdfProblem) as problem:
        pdfinfo.measure(tmp_path / "zero.pdf")
    assert problem.value.kind == "empty"
    with pytest.raises(pdfinfo.PdfProblem) as problem:   # pdfium does not open a PDF with no pages
        pdfinfo.measure(make_pdf(tmp_path / "nopages.pdf", []))
    assert problem.value.kind == "corrupt"
    (tmp_path / "222.pdf").write_bytes(b"%PDF-1.4\n" + b"\x00garbage" * 200)
    with pytest.raises(pdfinfo.PdfProblem) as problem:
        pdfinfo.measure(tmp_path / "222.pdf")
    assert problem.value.kind == "corrupt"


def test_word_script():
    assert pdfinfo.word_script("शासन") == "Devanagari"
    assert pdfinfo.word_script("GR") == "Latin"
    assert pdfinfo.word_script("2026") == "Other"
    assert pdfinfo.word_script("क्र.52") == "Devanagari"


def _gr(store, pdfs, key, make):
    store.put("urlinfos", {"record_key": key, "department_code": "mahfin", "gr_date": "2026-03-01"}, "mahfin", "2026")
    dl = new_status_row(key, "success")
    dl["downloaded_at_utc"] = "2026-12-01T00:00:00Z"
    store.put("downloadinfos", dl)
    store.put("hfinfos", new_status_row(key))
    store.put("pdfinfos", new_status_row(key))
    folder = pdfs / "mahfin" / "2026-03"
    folder.mkdir(parents=True, exist_ok=True)
    make(folder / f"{key}.pdf")


def test_run_marks_valid_and_invalid(tmp_path):
    infos, pdfs = tmp_path / "infos", tmp_path / "pdfs"
    store = InfoStore(infos)
    _gr(store, pdfs, "111", lambda p: make_pdf(p, [{"text": "one two", "image": 0}]))
    _gr(store, pdfs, "222", lambda p: p.write_bytes(b"%PDF-1.4 not really"))
    store.save()
    counts = pdfinfo.run(infos, pdfs)
    assert counts["valid"] == 1 and counts["invalid: corrupt"] == 1
    after = InfoStore(infos).load()
    assert after.get("downloadinfos", "111")["pdf_check"] == "valid"
    assert after.get("pdfinfos", "111")["word_count"] == 2
    assert after.get("downloadinfos", "222")["status"] == "failed"
    assert after.get("pdfinfos", "222")["status"] == "failed"
    assert (pdfs / "mahfin" / "2026-03" / "222.invalid.pdf").exists()
    assert not (pdfs / "mahfin" / "2026-03" / "222.pdf").exists()
    assert pdfinfo.run(infos, pdfs)["selected"] == 0   # nothing measured twice
