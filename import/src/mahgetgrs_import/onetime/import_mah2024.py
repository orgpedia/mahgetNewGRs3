"""PDFs already downloaded in mah2024 → import/pdfs/<dept>/<YYYY-MM>/<record_key>.pdf (SPEC.md §9).

``<mah2024>/<dept>2024/import/documents/<code>.pdf``, one repository a department, holds PDFs of GRs from January
2024 on. A PDF is copied here only for a GR in the infos that is neither on HuggingFace (hfinfo ``success``) nor
downloaded here already, and only if it is a PDF (``%PDF-``). Its downloadinfo becomes ``success`` with its size
and SHA-256. Run again as more of mah2024 is downloaded: what is done is skipped.
"""

from __future__ import annotations

import hashlib
import shutil
import time
from collections import Counter
from pathlib import Path

from mahgetgrs_import.lib.infos import InfoStore, now_utc, partition_month

SOURCE = "mah2024"
MIN_PDF_BYTES = 1024


def pdf_path(pdfs_root: Path, dept: str, gr_date: str, key: str) -> Path:
    return pdfs_root / dept / partition_month(gr_date) / f"{key}.pdf"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def run(mah2024: Path, infos_root: Path, pdfs_root: Path, budget_seconds: float = 0) -> Counter:
    """Copy what is missing; with a budget, stop starting copies once it is spent (run again to go on)."""
    deadline = time.monotonic() + budget_seconds if budget_seconds else None
    store = InfoStore(infos_root).load(kinds=("urlinfos", "downloadinfos", "hfinfos"))
    counts: Counter = Counter()
    ts = now_utc()
    for src in sorted(mah2024.glob("*/import/documents/*.pdf")):
        counts["PDFs in mah2024"] += 1
        if deadline is not None and time.monotonic() > deadline:
            counts["left for the next run (budget spent)"] += 1
            continue
        key = src.stem
        url = store.get("urlinfos", key)
        if url is None:
            counts["not in the infos"] += 1
            continue
        if store.get("hfinfos", key)["status"] == "success":
            counts["on HuggingFace already"] += 1
            continue
        dl = store.get("downloadinfos", key)
        dest = pdf_path(pdfs_root, url["department_code"], url["gr_date"], key)
        if dl["status"] == "success" and dest.exists():
            counts["here already"] += 1
            continue
        with src.open("rb") as handle:
            head = handle.read(5)
        size = src.stat().st_size
        if head != b"%PDF-" or size < MIN_PDF_BYTES:
            counts["not a PDF, skipped"] += 1
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        part = dest.with_name(dest.name + ".part")
        shutil.copyfile(src, part)
        part.replace(dest)
        dl.update(status="success", error="", size=size, sha256=_sha256(dest), downloaded_at_utc=ts,
                  source=f"{SOURCE}/{src.parent.parent.parent.name}", updated_at_utc=ts)
        store.put("downloadinfos", dl)
        counts["copied"] += 1
        counts[f"copied {url['department_code']}"] += 1
    counts["files written"] = store.save()
    return counts
