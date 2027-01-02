"""``make refile_unknown``, once: the GRs filed under ``unknown`` moved to their departments (SPEC.md §5.2).

Stage 2's crawl read the listing in Marathi, so no department name matched and every new GR went to ``unknown``.
With the Marathi names in ``names_listed`` (``make marathi_names``) each is filed by its listed name:
its rows in every kind move to the department's files, its PDF from ``import/pdfs/unknown/<YYYY-MM>/`` to the
department's folder, and its Marathi title, department name and link are kept as ``title_mr``,
``department_listed_mr``, ``source_url_mr`` (the English ones come with the next crawl in English).

Not while ``download`` or ``pdfinfo`` runs: they write the same files.
"""

from __future__ import annotations

import time
from collections import Counter
from pathlib import Path

from mahgetgrs_import.lib.depts import Depts
from mahgetgrs_import.lib.infos import UNKNOWN, InfoStore, now_utc, partition_month
from mahgetgrs_import.lib.settings import load_settings
from mahgetgrs_import.register import add_language

QUIET_SECONDS = 120


def _recently_written(folder: Path) -> list[Path]:
    if not folder.exists():
        return []
    cutoff = time.time() - QUIET_SECONDS
    return [p for p in folder.rglob("*") if p.is_file() and p.stat().st_mtime > cutoff]


def run(infos_root: Path, pdfs_root: Path, config_dir: Path, dry_run: bool = False, force: bool = False) -> Counter:
    busy = _recently_written(pdfs_root / UNKNOWN) + _recently_written(infos_root / UNKNOWN)
    if busy and not force and not dry_run:
        raise SystemExit(f"refile_unknown: {len(busy)} files under unknown/ written in the last {QUIET_SECONDS} s "
                         f"(e.g. {busy[0]}): is download or pdfinfo still running? Wait, or --force")
    depts = Depts(config_dir)
    settings = load_settings(config_dir)
    store = InfoStore(infos_root).load()
    keys = [k for k, (dept, _) in store.where.items() if dept == UNKNOWN]
    counts: Counter = Counter({"found under unknown (before)": len(keys)})
    print(f"refile_unknown: {len(keys)} GRs under unknown{' (dry run)' if dry_run else ''}", flush=True)
    ts = now_utc()
    for done, key in enumerate(sorted(keys), 1):
        url = store.get("urlinfos", key)
        listed = url.get("department_listed_mr") or url.get("department_listed")
        code = depts.code_for_name(listed)
        if not code:
            counts[f"still no department: {listed}"] += 1
            continue
        lang = "mr" if "/Marathi/" in (url.get("source_url") or "") else "en"
        add_language(url, lang, url.get("title", ""), listed, {f"source_url_{lang}": url.get("source_url", "")})
        url["department_code"] = code
        url["listed_in"] = [code if d == UNKNOWN else d for d in url.get("listed_in", [])] or [code]
        url["updated_at_utc"] = ts
        store.put("urlinfos", url)
        folder = settings.folder_for(code, store.where[key][1])
        if folder != code:
            url["filed_under"] = folder
        store.move(key, folder)
        counts["moved"] += 1
        counts[f"to {code}"] += 1
        month = partition_month(url["gr_date"])
        for name in (f"{key}.pdf", f"{key}.invalid.pdf"):
            src = pdfs_root / UNKNOWN / month / name
            if src.exists():
                dst = pdfs_root / folder / month / name
                if dst.exists():
                    counts["PDF already in the department's folder (left in unknown/)"] += 1
                    continue
                if not dry_run:
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    src.rename(dst)
                counts["PDFs moved"] += 1
        if done % 500 == 0:
            print(f"refile_unknown [{done}/{len(keys)} | moved {counts['moved']} | PDFs {counts['PDFs moved']}]",
                  flush=True)
    if not dry_run:
        counts["files written"] = store.save()
        for folder in sorted((pdfs_root / UNKNOWN).glob("*"), reverse=True):  # emptied month folders
            if folder.is_dir() and not any(folder.iterdir()):
                folder.rmdir()
    print(f"refile_unknown: done, {counts['moved']} GRs and {counts['PDFs moved']} PDFs moved", flush=True)
    return counts
