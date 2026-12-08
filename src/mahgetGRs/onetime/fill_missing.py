"""``make fill_missing``, once: a GR missing a line in one of the kinds gets a fresh one (``not_attempted``).

On December 7, 2026 ``make register`` ran while ``make wayback`` was running; wayback, saving the waybackinfos it had
read before, dropped the 93 rows register had just added (``InfoStore.save`` keeps such rows since). Also: the
archiveinfos of GRs whose upload failed on that missing row (``'NoneType' object has no attribute 'get'``, a fault of
ours, not archive.org's) get their try back.

Not while another program writes the infos.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from mahgetGRs.lib.infos import KINDS, InfoStore, new_status_row, now_utc
from mahgetGRs.register import EXTRA

OUR_FAULT = "'NoneType' object has no attribute 'get'"


def run(infos_root: Path, dry_run: bool = False) -> Counter:
    store = InfoStore(infos_root).load()
    counts: Counter = Counter()
    ts = now_utc()
    for key in list(store.rows["urlinfos"]):
        for kind in KINDS[1:]:
            if store.get(kind, key) is not None:
                continue
            counts[f"{kind}: line added"] += 1
            if kind == "pdfinfos":
                row = {"record_key": key, "status": "not_attempted", "error": "", "updated_at_utc": ts}
            else:
                row = new_status_row(key, "not_attempted", ts)
                row.update(EXTRA.get(kind, {}))
            store.put(kind, row)
    for key, ar in store.rows["archiveinfos"].items():
        if ar.get("status") == "failed" and OUR_FAULT in (ar.get("error") or ""):
            ar.update(attempts=max(0, ar.get("attempts", 0) - 1), next_attempt_after_utc=None, error="",
                      updated_at_utc=ts)
            store.put("archiveinfos", ar)
            counts["archiveinfos: the try given back (our fault)"] += 1
    if not dry_run:
        counts["files written"] = store.save()
    return counts
