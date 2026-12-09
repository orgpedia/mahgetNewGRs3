"""mahgetGR's listing, Wayback and archive.org records → the six kinds (SPEC.md §2.1, §9).

Reads ``<mahgetGR>/import/documents/{merged_fetch,wayback,archive}.json`` (October 2020 to October 2, 2026). A GR
already in the infos gets its department added to ``listed_in`` and its ``last_seen_crawl_date``; a new GR gets a
line in every kind. Wayback and archive.org outcomes are taken where they say more than the infos. mahgetGR kept
no PDFs: a new GR's download is ``not_attempted``.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from mahgetgrs_import.lib.depts import Depts, normalize_name
from mahgetgrs_import.lib.infos import (
    UNKNOWN, InfoStore, new_status_row, now_utc, parse_gr_date, partition_year, record_key_from,
)

RUN = "mahgetGR"


def _crawl_date(row: dict) -> str | None:
    text = (row.get("download_time_utc") or "")[:10]
    return text if len(text) == 10 and text[4] == "-" else None


def run(mahgetgr: Path, infos_root: Path, depts: Depts) -> Counter:
    docs = mahgetgr / "import" / "documents"
    merged = json.loads((docs / "merged_fetch.json").read_text(encoding="utf-8"))
    wayback = {record_key_from(r.get("Unique Code"), r.get("url")): r
               for r in json.loads((docs / "wayback.json").read_text(encoding="utf-8"))}
    archive = {record_key_from(r.get("Unique Code"), r.get("url")): r
               for r in json.loads((docs / "archive.json").read_text(encoding="utf-8"))}

    store = InfoStore(infos_root).load()
    counts: Counter = Counter(rows=len(merged))
    ts = now_utc()

    # One GR per key: the first time seen and the last; the row of the last crawl gives title and department.
    by_key: dict[str, dict] = {}
    for row in merged:
        key = record_key_from(row.get("Unique Code"), row.get("Download"))
        if not key:
            counts["row without a code"] += 1
            continue
        seen = _crawl_date(row)
        entry = by_key.get(key)
        if entry is None:
            by_key[key] = {"row": row, "first": seen, "last": seen, "names": {row.get("Department Name", "")}}
            continue
        counts["row seen again"] += 1
        entry["names"].add(row.get("Department Name", ""))
        if seen and (entry["first"] is None or seen < entry["first"]):
            entry["first"] = seen
        if seen and (entry["last"] is None or seen >= entry["last"]):
            entry["last"] = seen
            entry["row"] = row
    counts["GRs"] = len(by_key)

    for key, entry in by_key.items():
        row = entry["row"]
        listed = normalize_name(row.get("Department Name"))
        codes = {c for c in (depts.code_for_name(n) for n in entry["names"]) if c}
        dept = depts.code_for_name(listed) or UNKNOWN
        if dept == UNKNOWN:
            counts[f"name not mapped: {listed} ({', '.join(depts.candidates(listed)) or 'none'})"] += 1

        url_row = store.get("urlinfos", key)
        if url_row is not None:
            counts["known"] += 1
            changed = False
            for code in sorted(codes):
                if code not in url_row["listed_in"]:
                    url_row["listed_in"].append(code)
                    counts["known: another department in listed_in"] += 1
                    changed = True
            if entry["last"] and (url_row.get("last_seen_crawl_date") or "") < entry["last"]:
                url_row["last_seen_crawl_date"] = entry["last"]
                changed = True
            if changed:
                url_row["updated_at_utc"] = ts
                store.put("urlinfos", url_row)
        else:
            counts["new"] += 1
            gr_date = parse_gr_date(row.get("G.R. Date"))
            year = partition_year(gr_date)
            counts[f"new {year}"] += 1
            store.put("urlinfos", {
                "record_key": key,
                "unique_code": key,
                "title": (row.get("Title") or "").strip(),
                "department_listed": listed,
                "department_code": dept,
                "listed_in": sorted(codes | {dept}) if dept != UNKNOWN else sorted(codes) or [UNKNOWN],
                "gr_date": gr_date,
                "source_url": row.get("Download", ""),
                "first_seen_crawl_date": entry["first"],
                "last_seen_crawl_date": entry["last"],
                "first_seen_run": RUN,
                "created_at_utc": ts,
                "updated_at_utc": ts,
            }, dept, year)
            dl = new_status_row(key, "not_attempted", ts)
            dl.update(http_status=None, size=None, sha256=None, downloaded_at_utc=None)
            store.put("downloadinfos", dl)
            pdf = new_status_row(key, "not_attempted", ts)
            store.put("pdfinfos", pdf)
            hf = new_status_row(key, "not_attempted", ts)
            hf.update(path=None, member=None, size=None, sha1=None, commit=None, pushed_at_utc=None, checked_at_utc=None)
            store.put("hfinfos", hf)
            wb = new_status_row(key, "not_attempted", ts)
            wb.update(url=None, content_url=None, archive_time=None, sha1=None, length=None, mimetype=None,
                      status_code=None, job_id=None, found_existing=None)
            store.put("waybackinfos", wb)
            ar = new_status_row(key, "not_attempted", ts)
            ar.update(identifier=None, url=None, wayback_url_added=None, uploaded_at_utc=None,
                      metadata_updated_at_utc=None, found_existing=None)
            store.put("archiveinfos", ar)

        # Wayback: mahgetGR's outcome where the infos have no success
        w = wayback.get(key)
        wb = store.get("waybackinfos", key)
        if w is not None and wb["status"] != "success":
            if w.get("link_success"):
                wb.update(status="success", error="", url=w.get("archive_url"), content_url=w.get("content_url"),
                          archive_time=(w.get("archive_time") or "").strip() or None, sha1=w.get("archive_sha1"),
                          length=w.get("archive_length"), mimetype=w.get("archive_mimetype"),
                          status_code=w.get("archive_status_code"), source=RUN, updated_at_utc=ts)
                counts["wayback success from mahgetGR"] += 1
            elif wb["status"] == "not_attempted":
                wb.update(status="failed", attempts=max(wb["attempts"], 1), error="mahgetGR: no Wayback link",
                          source=RUN, updated_at_utc=ts)
                counts["wayback failed in mahgetGR"] += 1
            store.put("waybackinfos", wb)

        # archive.org: likewise; and whether the item has its Wayback URL
        a = archive.get(key)
        ar = store.get("archiveinfos", key)
        if a is not None:
            if ar["status"] != "success" and a.get("upload_success"):
                ar.update(status="success", error="", identifier=a.get("identifier"), url=a.get("archive_url"),
                          source=RUN, updated_at_utc=ts)
                counts["archive success from mahgetGR"] += 1
            elif ar["status"] == "not_attempted" and not a.get("upload_success"):
                ar.update(status="failed", attempts=max(ar["attempts"], 1), error="mahgetGR: upload failed",
                          source=RUN, updated_at_utc=ts)
                counts["archive failed in mahgetGR"] += 1
            if ar["status"] == "success" and ar.get("wayback_url_added") is None and a.get("upload_success"):
                ar["wayback_url_added"] = bool(a.get("wayback_url"))
            store.put("archiveinfos", ar)

    counts["wayback rows not in the listing"] = len(set(wayback) - set(by_key))
    counts["archive rows not in the listing"] = len(set(archive) - set(by_key))
    counts["files written"] = store.save()
    return counts
