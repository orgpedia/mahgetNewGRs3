"""SHA-1 in base32 everywhere (SPEC.md §6), once.

* downloadinfos: every PDF here gets ``sha1`` computed from the file (and ``size`` if missing); ``sha256`` goes.
* hfinfos and waybackinfos: a SHA-1 in hex (the old records) becomes base32; one that is neither is dropped.
Run again safely: what is already in base32 is left as it is.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from mahgetgrs_import.lib.hashes import B32_SHA1_RE, sha1_b32_file, to_b32
from mahgetgrs_import.lib.infos import InfoStore, partition_month


def run(infos_root: Path, pdfs_root: Path, depts: set[str] | None = None) -> Counter:
    store = InfoStore(infos_root).load(kinds=("urlinfos", "downloadinfos", "hfinfos", "waybackinfos"), depts=depts)
    counts: Counter = Counter()
    for key, dl in store.rows["downloadinfos"].items():
        url = store.get("urlinfos", key)
        changed = False
        for name in (f"{key}.pdf", f"{key}.invalid.pdf"):
            path = pdfs_root / url["department_code"] / partition_month(url["gr_date"]) / name
            if path.exists():
                sha1 = sha1_b32_file(path)
                if dl.get("sha1") != sha1:
                    dl["sha1"] = sha1
                    counts["downloadinfos: sha1 from the file here"] += 1
                    changed = True
                if not dl.get("size"):
                    dl["size"] = path.stat().st_size
                    changed = True
                break
        if "sha256" in dl:
            del dl["sha256"]
            counts["downloadinfos: sha256 dropped"] += 1
            changed = True
        if changed:
            store.put("downloadinfos", dl)
    for kind in ("hfinfos", "waybackinfos"):
        for row in store.rows[kind].values():
            value = row.get("sha1")
            if not value or B32_SHA1_RE.match(value):
                continue
            converted = to_b32(value)
            counts[f"{kind}: sha1 hex → base32" if converted else f"{kind}: sha1 not a SHA-1, dropped"] += 1
            row["sha1"] = converted
            store.put(kind, row)
    counts["files written"] = store.save()
    return counts
