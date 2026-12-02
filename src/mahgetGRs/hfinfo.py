"""hfinfos from the dataset's files lists (SPEC.md §5.4, §5.7).

``LFS/mahGRs/pdfs/<dept>/<dept>_files.txt`` (brought by ``make pull``) names every PDF in the department's month
zips, ``<YYYY-MM>/<record_key>.pdf`` a line. The files lists are the truth: a GR they name is on HuggingFace
(``path`` its month's zip, ``member`` the PDF), whatever its hfinfo said; a GR whose hfinfo said ``success`` and
that no files list names is set back to ``not_attempted``. The loose files of ``pdfs/unknown/`` have no files list
and are left as they are.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from mahgetGRs.lib.infos import UNKNOWN, InfoStore, now_utc

LINE_RE = re.compile(r"^(\d{4}-\d{2}|unknown)/(\d+)\.pdf$")


def read_files_lists(lfs_root: Path) -> tuple[dict[str, tuple[str, str]], Counter]:
    """record_key → (dept, month) for every PDF the files lists name."""
    found: dict[str, tuple[str, str]] = {}
    counts: Counter = Counter()
    for path in sorted((lfs_root / "pdfs").glob("*/*_files.txt")):
        dept = path.parent.name
        counts["files lists"] += 1
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            match = LINE_RE.match(line)
            if not match:
                counts["lines not understood"] += 1
                continue
            key = match.group(2)
            if key in found and found[key] != (dept, match.group(1)):
                counts["a PDF in two places"] += 1
            found[key] = (dept, match.group(1))
    counts["PDFs listed"] = len(found)
    return found, counts


def run(lfs_root: Path, infos_root: Path) -> Counter:
    listed, counts = read_files_lists(lfs_root)
    if not counts["files lists"]:
        raise SystemExit(f"no files lists under {lfs_root}/pdfs/: run `make pull` first")
    store = InfoStore(infos_root).load(kinds=("urlinfos", "hfinfos", "downloadinfos"))
    ts = now_utc()
    for key, (dept, month) in listed.items():
        hf = store.get("hfinfos", key)
        if hf is None:
            counts["listed, not in the infos"] += 1
            continue
        path, member = f"pdfs/{dept}/{month}.zip", f"{key}.pdf"
        if hf["status"] != "success":
            counts["on HuggingFace: newly known"] += 1
        elif hf.get("path") != path:
            counts["on HuggingFace: path set right"] += 1
        else:
            counts["on HuggingFace: as recorded"] += 1
        if dept != store.where[key][0]:
            counts["in another department's zip"] += 1
        hf.update(status="success", path=path, member=member, error="", checked_at_utc=ts, updated_at_utc=ts)
        store.put("hfinfos", hf)
        dl = store.get("downloadinfos", key)
        if dl["status"] != "success":
            dl.update(status="success", error="", note="set from hf: the PDF is on HuggingFace", updated_at_utc=ts)
            store.put("downloadinfos", dl)
    for key, hf in store.rows["hfinfos"].items():
        if hf["status"] == "success" and key not in listed:
            if (hf.get("path") or "").startswith(f"pdfs/{UNKNOWN}/"):
                counts["loose in pdfs/unknown/: left as is"] += 1
                continue
            counts["marked on HuggingFace, in no files list: set to not_attempted"] += 1
            hf.update(status="not_attempted", path=None, member=None, checked_at_utc=ts, updated_at_utc=ts,
                      note="not in the dataset's files lists")
            store.put("hfinfos", hf)
    counts["files written"] = store.save()
    return counts
