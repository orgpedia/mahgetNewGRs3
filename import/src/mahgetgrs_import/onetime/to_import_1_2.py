"""``make to_import_1_2`` (once): the infos and files of SPEC 0.25 brought to import.md 1.2.

* **urlinfos** (§I4): ``record_date`` = ``gr_date`` as it is now (the date that filed the GR, so its files stay
  where they are); where the site showed another date (``gr_date_site``), ``gr_date`` takes it and
  ``gr_date_site`` goes. ``first_seen_crawl_date`` and ``last_seen_crawl_date`` become ``first_seen_utc`` and
  ``last_seen_utc``, kept as the day alone (no time was recorded, §I4a); ``listed: true``.
* **hfinfos** (§I3): the ``to_remove`` flag beside ``success`` becomes the status ``to_remove``.
* **downloadinfos** (§I7 rule 4): a download ``success`` whose ``pdf_check`` was never set (``pdfinfo`` used to set
  it) gets it from its file here, opened now; an empty or corrupt one becomes ``failed`` and its file is deleted.
* **The other kinds**: a line that says only ``not_attempted`` (no try, no error, nothing else known) is dropped: no
  line means ``not_attempted``.
* **Empty and corrupt files**: the ``.invalid.pdf`` files in ``import/pdfs/`` are deleted; their size, SHA-1 and
  ``pdf_check`` are in downloadinfos already.

Reads and writes the files directly, a file at a time, so it runs on all 184,000 GRs in minutes. Run again, it finds
nothing to do.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from mahgetgrs_import.lib.filecheck import check as check_file
from mahgetgrs_import.lib.infos import STATUS_KINDS, _write_jsonl_atomic, partition_month

BASE = {"record_key", "status", "attempts", "error", "next_attempt_after_utc", "updated_at_utc"}


def _rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def convert_urlinfo(row: dict) -> dict:
    row = dict(row)
    if "record_date" not in row:
        row["record_date"] = row.get("gr_date") or ""
    if "gr_date_site" in row:
        row["gr_date"] = row.pop("gr_date_site")
    if "first_seen_crawl_date" in row:
        row["first_seen_utc"] = row.pop("first_seen_crawl_date")
    if "last_seen_crawl_date" in row:
        row["last_seen_utc"] = row.pop("last_seen_crawl_date")
    row.setdefault("listed", True)
    return row


def only_not_attempted(row: dict) -> bool:
    if row.get("status") != "not_attempted" or row.get("attempts") or row.get("error"):
        return False
    return all(value in (None, "", [], {}) for key, value in row.items() if key not in BASE)


def run(infos_root: Path, pdfs_root: Path) -> Counter:
    counts: Counter = Counter()
    where: dict[str, tuple[str, str]] = {}  # record_key -> (department, record_date)
    for path in sorted(infos_root.glob("*/urlinfos/*.jsonl")):
        rows = _rows(path)
        new = [convert_urlinfo(r) for r in rows]
        for r in new:
            where[r["record_key"]] = (path.parent.parent.name, r["record_date"])
        changed = sum(a != b for a, b in zip(rows, new))
        if changed:
            _write_jsonl_atomic(path, new)
            counts["urlinfos converted"] += changed
    for kind in STATUS_KINDS:
        for path in sorted(infos_root.glob(f"*/{kind}/*.jsonl")):
            rows = _rows(path)
            kept, edited = [], 0
            for row in rows:
                if only_not_attempted(row):
                    counts[f"{kind}: not_attempted lines dropped"] += 1
                    continue
                if kind == "hfinfos" and row.get("to_remove"):
                    row = dict(row, status="to_remove", error=row["to_remove"])
                    row.pop("to_remove")
                    counts["hfinfos: to_remove flag made the status"] += 1
                    edited += 1
                if kind == "downloadinfos" and row.get("status") == "success" and not row.get("pdf_check"):
                    dept, record_date = where.get(row["record_key"], ("", ""))
                    file = pdfs_root / dept / partition_month(record_date) / f"{row['record_key']}.pdf"
                    if dept and file.exists():
                        pdf_check, _ = check_file(file.read_bytes())
                        row = dict(row, pdf_check=pdf_check)
                        edited += 1
                        counts[f"downloadinfos: pdf_check set from the file here: {pdf_check}"] += 1
                        if pdf_check != "valid":
                            row.update(status="failed", error=pdf_check)
                            file.unlink()
                kept.append(row)
            if len(kept) != len(rows) or edited:
                if kept:
                    _write_jsonl_atomic(path, kept)
                else:
                    path.unlink()
    for path in sorted(pdfs_root.rglob("*.invalid.pdf")) if pdfs_root.exists() else []:
        path.unlink()
        counts["empty or corrupt files deleted"] += 1
    if not counts:
        counts["nothing to do"] = 1
    return counts
