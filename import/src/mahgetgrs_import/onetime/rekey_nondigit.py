"""Give the GRs whose record_key is not all digits a digits-only one (SPEC.md §5.2), once.

Six GRs of 2012 have portal codes that are names (``rkvy``, ``GR_19.11``, ``ucode_422fd103b2e591a71fa8``...). Each
gets ``make_record_key``'s 18 digits; ``unique_code`` keeps the portal's code, and ``former_record_key`` the old
key, so the PDF already on HuggingFace (a zip member named ``<old>.pdf``) is still found: ``hfinfo`` maps a member
that is not digits through ``unique_code``.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from mahgetgrs_import.lib.infos import InfoStore, is_record_key, make_record_key, now_utc


def run(infos_root: Path) -> Counter:
    store = InfoStore(infos_root).load(strict=False)
    counts: Counter = Counter()
    for old in [k for k in store.keys() if not is_record_key(k)]:
        url = store.get("urlinfos", old)
        new = make_record_key(url.get("unique_code") or old, None, url.get("gr_date"))
        store.rename(old, new)
        url = store.get("urlinfos", new)
        url.update(former_record_key=old, updated_at_utc=now_utc())
        url.setdefault("unique_code", old)
        store.put("urlinfos", url)
        counts["renamed"] += 1
        print(f"{old} → {new} ({url.get('gr_date')}, {url['department_code']})")
    counts["files written"] = store.save()
    return counts
