from mahgetgrs_import import copy_hdd
from mahgetgrs_import.lib.hashes import sha1_b32_bytes
from mahgetgrs_import.lib.infos import InfoStore, new_status_row


def _gr(store, key, dept, gr_date, data, check="valid"):
    store.put("urlinfos", {"record_key": key, "gr_date": gr_date, "record_date": gr_date, "department_code": dept}, dept, gr_date[:4])
    dl = new_status_row(key, "success")
    dl.update(pdf_check=check, sha1=sha1_b32_bytes(data))
    store.put("downloadinfos", dl)


def test_copies_the_new_ones_only(tmp_path):
    infos, pdfs, hdd = tmp_path / "infos", tmp_path / "pdfs", tmp_path / "hdd"
    (hdd / "pdfs/mahfin/2021-10").mkdir(parents=True)
    store = InfoStore(infos)
    files = {"202110011651479305": b"%PDF new", "202110041510011005": b"%PDF there", "202110071153313805": b"%PDF ours"}
    for key, data in files.items():
        _gr(store, key, "mahfin", "2021-10-01", data)
        (pdfs / "mahfin/2021-10").mkdir(parents=True, exist_ok=True)
        (pdfs / "mahfin/2021-10" / f"{key}.pdf").write_bytes(data)
    store.save()
    (hdd / "pdfs/mahfin/2021-10/202110041510011005.pdf").write_bytes(b"%PDF there")
    (hdd / "pdfs/mahfin/2021-10/202110071153313805.pdf").write_bytes(b"%PDF other")  # never written over
    assert copy_hdd.run(infos, pdfs, hdd, dry_run=True)["to copy"] == 1
    counts = copy_hdd.run(infos, pdfs, hdd)
    assert counts["copied"] == 1 and counts["on the drive already"] == 1
    assert counts["on the drive with other bytes: left, see the list"] == 1
    assert (hdd / "pdfs/mahfin/2021-10/202110011651479305.pdf").read_bytes() == b"%PDF new"
    assert (hdd / "pdfs/mahfin/2021-10/202110071153313805.pdf").read_bytes() == b"%PDF other"
    assert copy_hdd.run(infos, pdfs, hdd)["to copy"] == 0


def test_no_drive(tmp_path):
    import pytest
    with pytest.raises(SystemExit):
        copy_hdd.run(tmp_path / "infos", tmp_path / "pdfs", tmp_path / "not-attached")
