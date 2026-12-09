"""mahgetNewGRs's infos (up to February 5, 2026) → the six kinds (SPEC.md §9).

Reads ``<old repo>/import/{urlinfos,uploadinfos,pdfinfos}/<YYYY>.jsonl`` (the same records as the dataset's
``infos/<dept>/``), splits uploadinfo into downloadinfos, hfinfos, waybackinfos and archiveinfos, drops ``state``,
and writes ``<infos>/<dept>/<kind>/<YYYY>.jsonl``. hfinfos says where the old records put each PDF; ``make pull``
and ``hfinfo`` later check it against the dataset's files lists, the truth (SPEC.md §5.7).
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

from mahgetgrs_import.lib.depts import Depts
from mahgetgrs_import.lib.infos import (
    UNKNOWN, InfoError, InfoStore, is_record_key, make_record_key, new_status_row, partition_year,
)

OLD_HF_PATH_RE = re.compile(r"pdfs/([A-Za-z0-9_]+)/(\d{4}-\d{2}|unknown)/(\d+)\.pdf$")


def _read(path_dir: Path) -> dict[str, dict]:
    rows: dict[str, dict] = {}
    for path in sorted(path_dir.glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                rows[row["record_key"]] = row
    return rows


def _status(value: str | None) -> str:
    return value if value in ("success", "failed", "not_attempted") else "failed"


def run(old_repo: Path, infos_root: Path, depts: Depts, force: bool = False) -> Counter:
    store = InfoStore(infos_root)
    if store.exists() and not force:
        raise InfoError(f"{infos_root} already holds infos; pass --force to write over them")
    old = old_repo / "import"
    urls, uploads, pdfs = _read(old / "urlinfos"), _read(old / "uploadinfos"), _read(old / "pdfinfos")
    counts: Counter = Counter(records=len(urls))

    for old_key, u in urls.items():
        up = uploads.get(old_key, {})
        key = old_key if is_record_key(old_key) else make_record_key(old_key, u.get("source_url"), u.get("gr_date"))
        updated = up.get("updated_at_utc") or u.get("updated_at_utc")
        dept = u.get("department_code") or UNKNOWN
        if dept not in depts.entries:
            mapped = depts.code_for_name(u.get("department_name"))
            if mapped:
                counts[f"department {dept} → {mapped}"] += 1
                dept = mapped
            else:
                dept = UNKNOWN
        year = partition_year(u.get("gr_date"))
        counts[f"dept {dept}"] += 1

        store.put("urlinfos", {
            "record_key": key,
            "unique_code": u.get("unique_code") or old_key,
            **({"former_record_key": old_key} if key != old_key else {}),
            "title": u.get("title", ""),
            "department_listed": u.get("department_name", ""),
            "department_code": dept,
            "listed_in": [dept],
            "gr_date": u.get("gr_date", ""),
            "source_url": u.get("source_url", ""),
            "first_seen_crawl_date": u.get("first_seen_crawl_date"),
            "last_seen_crawl_date": u.get("last_seen_crawl_date"),
            "first_seen_run": u.get("first_seen_run_type"),
            "created_at_utc": u.get("created_at_utc"),
            "updated_at_utc": u.get("updated_at_utc"),
        }, dept, year)

        hf_old = up.get("hf") or {}
        dl_old = up.get("download") or {}

        # downloadinfos
        dl = new_status_row(key, _status(dl_old.get("status")), updated)
        dl.update(attempts=dl_old.get("attempts") or 0, error=dl_old.get("error") or "",
                  http_status=None, size=None, sha256=None, downloaded_at_utc=None)
        if dl_old.get("status") == "attempted":
            dl["error"] = "attempted; no outcome recorded"
        if hf_old.get("status") == "success" and dl["status"] != "success":
            counts["download set to success: on HuggingFace"] += 1
            dl.update(status="success", error="", note="set from hf: the PDF is on HuggingFace")
        elif dl["status"] == "success" and hf_old.get("status") != "success":
            counts["download set to not_attempted: PDF not kept, not on HuggingFace"] += 1
            dl.update(status="not_attempted", error="",
                      note="downloaded by mahgetNewGRs, never uploaded, the PDF not kept: to download again")
        store.put("downloadinfos", dl)

        # hfinfos
        hf = new_status_row(key, "success" if hf_old.get("status") == "success" else "not_attempted", updated)
        hf.update(attempts=hf_old.get("attempts") or 0, error=hf_old.get("error") or "",
                  path=None, member=None, size=None, sha1=hf_old.get("hash"), commit=hf_old.get("commit_hash"),
                  pushed_at_utc=hf_old.get("synced_at_utc"), checked_at_utc=None)
        if hf["status"] == "success":
            match = OLD_HF_PATH_RE.search(hf_old.get("path") or "")
            if match and match.group(1) == UNKNOWN:
                hf.update(path=f"pdfs/{UNKNOWN}/{match.group(2)}/{key}.pdf", member=None)
                counts["hf loose file (pdfs/unknown/)"] += 1
            elif match:
                hf.update(path=f"pdfs/{match.group(1)}/{match.group(2)}.zip", member=f"{key}.pdf")
            else:
                counts["hf success without a path"] += 1
        store.put("hfinfos", hf)

        # waybackinfos
        wb_old = up.get("wayback") or {}
        wb = new_status_row(key, _status(wb_old.get("status")), updated)
        wb.update(attempts=wb_old.get("attempts") or 0, error=wb_old.get("error") or "",
                  url=wb_old.get("url") or None, content_url=wb_old.get("content_url") or None,
                  archive_time=wb_old.get("archive_time") or None, sha1=wb_old.get("archive_sha1") or None,
                  length=wb_old.get("archive_length"), mimetype=wb_old.get("archive_mimetype") or None,
                  status_code=wb_old.get("archive_status_code") or None, job_id=None, found_existing=None)
        store.put("waybackinfos", wb)

        # archiveinfos
        ar_old = up.get("archive") or {}
        ar = new_status_row(key, _status(ar_old.get("status")), updated)
        ar.update(attempts=ar_old.get("attempts") or 0, error=ar_old.get("error") or "",
                  identifier=ar_old.get("identifier") or None, url=ar_old.get("url") or None,
                  wayback_url_added=None, uploaded_at_utc=None, metadata_updated_at_utc=None, found_existing=None)
        store.put("archiveinfos", ar)

        # pdfinfos: as they were, with the fields every kind has
        pdf = dict(pdfs.get(old_key) or new_status_row(key, "not_attempted", updated))
        pdf["record_key"] = key
        pdf.setdefault("attempts", 0)
        pdf.setdefault("error", "")
        pdf.setdefault("next_attempt_after_utc", None)
        pdf.setdefault("updated_at_utc", updated)
        store.put("pdfinfos", pdf)

        for kind, value in (("download", dl["status"]), ("hf", hf["status"]), ("wayback", wb["status"]),
                            ("archive", ar["status"]), ("pdf", pdf["status"])):
            counts[f"{kind} {value}"] += 1

    counts["uploadinfos without urlinfo"] = len(set(uploads) - set(urls))
    counts["pdfinfos without urlinfo"] = len(set(pdfs) - set(urls))
    counts["files written"] = store.save()
    return counts
