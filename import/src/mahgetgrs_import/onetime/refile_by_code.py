"""``make refile_by_code``, once: GRs filed under the wrong one of two departments whose English labels the site
swaps (Marketing and Textiles, December 7, 2026), moved to the department their code names (SPEC.md §5.2).

A code ends in its department's portal option (36 Textiles, 56 Marketing). The GRs that mahgetGR filed from the English
listing went by the swapped label; for each of the given departments, a GR whose 18-digit code ends in the other's
option is moved: its rows in every kind to that department's files, its PDF from ``import/pdfs/<from>/`` to
``import/pdfs/<to>/``; ``moved_from_department`` says where it was (``make hf_zip`` then moves it between the departments'
zips; its archive.org item's department is written again: ``archiveinfos.metadata_stale``). Keys never change.

Not while another program writes the infos.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from mahgetgrs_import.lib.depts import Depts
from mahgetgrs_import.lib.infos import InfoStore, now_utc, partition_month

DEFAULT = ("mahtex2026", "mahmkt2026")


def run(infos_root: Path, pdfs_root: Path, config_dir: Path, among: tuple[str, ...] = DEFAULT,
        dry_run: bool = False) -> Counter:
    depts = Depts(config_dir)
    by_option = {depts.option_of(code): code for code in among}
    store = InfoStore(infos_root).load(depts=set(among))
    counts: Counter = Counter()
    ts = now_utc()
    for key, (dept, _) in list(store.where.items()):
        url = store.get("urlinfos", key)
        digits = re.sub(r"\D", "", url.get("unique_code") or key)
        to = by_option.get(digits[-2:]) if len(digits) == 18 else None
        if dept not in among or not to or to == dept:
            counts["in the right department"] += 1
            continue
        counts[f"moved {dept} -> {to}"] += 1
        print(f"refile_by_code: {key} {url.get('gr_date')} {dept} -> {to}: {(url.get('title_en') or url.get('title') or '')[:70]}",
              flush=True)
        if dry_run:
            continue
        url.update(department_code=to, listed_in=[to if d == dept else d for d in url.get("listed_in") or [dept]],
                   moved_from_department=dept, updated_at_utc=ts)
        store.put("urlinfos", url)
        ar = store.get("archiveinfos", key)
        if ar and ar.get("status") == "success":
            ar["metadata_stale"] = True
            store.put("archiveinfos", ar)
        store.move(key, to)
        month = partition_month(url["gr_date"])
        for name in (f"{key}.pdf", f"{key}.invalid.pdf"):
            src = pdfs_root / dept / month / name
            if src.exists():
                dst = pdfs_root / to / month / name
                dst.parent.mkdir(parents=True, exist_ok=True)
                src.rename(dst)
                counts["PDFs moved"] += 1
    if not dry_run:
        counts["files written"] = store.save()
    return counts
