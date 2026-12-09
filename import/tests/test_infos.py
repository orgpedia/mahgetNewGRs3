import json

import pytest

from mahgetgrs_import.lib.infos import (
    InfoError, InfoStore, new_status_row, parse_gr_date, partition_month, partition_year, record_key_from,
)


def test_record_key():
    assert record_key_from("202609291449261318") == "202609291449261318"
    assert record_key_from("", "../Site/Upload/Government%20Resolutions/English/202609291449261318.pdf") == "202609291449261318"
    assert record_key_from("abc") == ""


def test_dates():
    assert parse_gr_date("29-09-2026") == "2026-09-29"
    assert parse_gr_date("29/09/2026") == "2026-09-29"
    assert parse_gr_date("2026-09-29") == "2026-09-29"
    assert parse_gr_date("") == ""
    assert partition_year("2026-09-29") == "2026"
    assert partition_month("2026-09-29") == "2026-09"
    assert partition_year("") == "unknown"


def test_put_save_load(tmp_path):
    store = InfoStore(tmp_path)
    store.put("downloadinfos", new_status_row("101"), "mahfin", "2026")
    store.put("downloadinfos", new_status_row("100"), "mahfin", "2026")
    assert store.save() == 1
    path = tmp_path / "mahfin" / "downloadinfos" / "2026.jsonl"
    keys = [json.loads(line)["record_key"] for line in path.read_text().splitlines()]
    assert keys == ["100", "101"]
    again = InfoStore(tmp_path).load()
    assert again.get("downloadinfos", "101")["status"] == "not_attempted"
    assert again.where["101"] == ("mahfin", "2026")


def test_partial_load_keeps_other_lines(tmp_path):
    store = InfoStore(tmp_path)
    store.put("hfinfos", new_status_row("1"), "mahfin", "2025")
    store.put("hfinfos", new_status_row("2"), "mahfin", "2025")
    store.save()
    partial = InfoStore(tmp_path)  # nothing loaded
    partial.put("hfinfos", new_status_row("3"), "mahfin", "2025")
    partial.save()
    assert sorted(InfoStore(tmp_path).load().rows["hfinfos"]) == ["1", "2", "3"]


def test_a_record_stays_in_its_department_and_year(tmp_path):
    store = InfoStore(tmp_path)
    store.put("urlinfos", {"record_key": "1"}, "mahfin", "2025")
    with pytest.raises(InfoError):
        store.put("hfinfos", new_status_row("1"), "mahpwd", "2025")
    with pytest.raises(InfoError):
        store.put("hfinfos", new_status_row("9"))


def test_record_keys_are_digits():
    from mahgetgrs_import.lib.infos import is_record_key, make_record_key
    assert make_record_key("202609291449261318") == "202609291449261318"
    assert make_record_key("", "../English/202608171557169146............pdf") == "202608171557169146"
    assert make_record_key("19690821") == "19690821"                       # an old 8-digit code, kept
    key = make_record_key("rkvy", "../English/rkvy.pdf", "2012-11-20")       # a name: 18 digits from it
    assert is_record_key(key) and len(key) == 18 and key.startswith("20121120")
    assert make_record_key("rkvy", None, "2012-11-20") == key                # always the same
    assert make_record_key("GR_19.11", None, "2012-11-19") != make_record_key("Gr_13", None, "2012-11-19")
    assert not is_record_key("GR_19.11") and not is_record_key("") and is_record_key("123")


def test_put_refuses_a_key_not_all_digits(tmp_path):
    store = InfoStore(tmp_path)
    with pytest.raises(InfoError):
        store.put("urlinfos", {"record_key": "rkvy"}, "mahagri", "2012")


def test_rename_moves_every_kind(tmp_path):
    store = InfoStore(tmp_path)
    store.put("urlinfos", {"record_key": "111"}, "mahagri", "2012")
    store.put("hfinfos", new_status_row("111"))
    store.rename("111", "222")
    store.save()
    after = InfoStore(tmp_path).load()
    assert after.get("urlinfos", "222") and after.get("hfinfos", "222") and after.get("urlinfos", "111") is None
