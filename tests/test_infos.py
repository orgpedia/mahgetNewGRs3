import json

import pytest

from mahgetGRs.lib.infos import (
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
    store.put("downloadinfos", new_status_row("k1"), "mahfin", "2026")
    store.put("downloadinfos", new_status_row("k0"), "mahfin", "2026")
    assert store.save() == 1
    path = tmp_path / "mahfin" / "downloadinfos" / "2026.jsonl"
    keys = [json.loads(line)["record_key"] for line in path.read_text().splitlines()]
    assert keys == ["k0", "k1"]
    again = InfoStore(tmp_path).load()
    assert again.get("downloadinfos", "k1")["status"] == "not_attempted"
    assert again.where["k1"] == ("mahfin", "2026")


def test_partial_load_keeps_other_lines(tmp_path):
    store = InfoStore(tmp_path)
    store.put("hfinfos", new_status_row("a"), "mahfin", "2025")
    store.put("hfinfos", new_status_row("b"), "mahfin", "2025")
    store.save()
    partial = InfoStore(tmp_path)  # nothing loaded
    partial.put("hfinfos", new_status_row("c"), "mahfin", "2025")
    partial.save()
    assert sorted(InfoStore(tmp_path).load().rows["hfinfos"]) == ["a", "b", "c"]


def test_a_record_stays_in_its_department_and_year(tmp_path):
    store = InfoStore(tmp_path)
    store.put("urlinfos", {"record_key": "a"}, "mahfin", "2025")
    with pytest.raises(InfoError):
        store.put("hfinfos", new_status_row("a"), "mahpwd", "2025")
    with pytest.raises(InfoError):
        store.put("hfinfos", new_status_row("z"))
