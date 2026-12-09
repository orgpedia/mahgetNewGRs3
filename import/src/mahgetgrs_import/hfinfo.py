"""hfinfos from the dataset's files lists (SPEC.md §5.4, §5.7).

``LFS/mahGRs/pdfs/<dept>/<dept>_files.txt`` (brought by ``make pull``) names every PDF in the department's month
zips, ``<YYYY-MM>/<record_key>.pdf`` a line. The files lists are the truth: a GR they name is on HuggingFace
(``path`` its month's zip, ``member`` the PDF), whatever its hfinfo said; a GR whose hfinfo said ``success`` and
that no files list names is set back to ``not_attempted``. A GR ``packed`` here (``make hf_zip``: in a zip in ``LFS/``
not pushed yet) is left as it is: the local files lists name it, the dataset does not yet; with ``--pushed``
(``make push_hf``, after the upload and the lists read back) it becomes ``success``. A GR ``to_remove`` (empty or
corrupt on the dataset) stays so until ``hf_zip`` and ``push_hf`` take it off. The loose files of ``pdfs/unknown/``
have no files list and are left as they are. It writes hfinfos only (import.md 1.2 §I3).
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from mahgetgrs_import.lib.infos import UNKNOWN, InfoStore, is_record_key, now_utc, partition_month

LINE_RE = re.compile(r"^(\d{4}-\d{2}|unknown)/([^/]+)\.pdf$")  # a few 2012 codes are not digits (rkvy, GR_19.11)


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


def run(lfs_root: Path, infos_root: Path, pdfs_root: Path | None = None, pushed: bool = False) -> Counter:
    listed, counts = read_files_lists(lfs_root)
    if not counts["files lists"]:
        raise SystemExit(f"no files lists under {lfs_root}/pdfs/: run `make pull` first")
    store = InfoStore(infos_root).load(kinds=("urlinfos", "hfinfos"))
    by_code = {u.get("unique_code"): k for k, u in store.rows["urlinfos"].items() if u.get("unique_code") != k}
    ts = now_utc()
    found: set[str] = set()
    for name, (dept, month) in listed.items():
        key = name if is_record_key(name) else by_code.get(name, name)
        if key != name:
            counts["member named by the portal's code, not the record_key"] += 1
        found.add(key)
        hf = store.get("hfinfos", key)
        if hf is None:
            counts["listed, not in the infos"] += 1
            continue
        path, member = f"pdfs/{dept}/{month}.zip", f"{name}.pdf"
        if hf["status"] == "to_remove":
            counts["listed, to be taken off (empty or corrupt there)"] += 1
            continue
        if hf["status"] == "packed":
            if pushed and hf.get("path") == path and hf.get("member") == member:
                hf.update(status="success", error="", pushed_at_utc=ts, checked_at_utc=ts, updated_at_utc=ts)
                store.put("hfinfos", hf)
                counts["packed, now on HuggingFace (pushed)"] += 1
            else:
                counts["packed here, not pushed yet: left as is"] += 1
            continue
        if dept != store.where[key][0]:
            counts["in another department's zip"] += 1
        if hf["status"] == "success" and hf.get("path") == path and hf.get("member") == member:
            counts["on HuggingFace: as recorded"] += 1
        else:
            counts["on HuggingFace: newly known" if hf["status"] != "success" else "on HuggingFace: path set right"] += 1
            hf.update(status="success", path=path, member=member, error="", checked_at_utc=ts, updated_at_utc=ts)
            hf.pop("note", None)
            store.put("hfinfos", hf)
    for key, hf in store.rows["hfinfos"].items():
        if hf["status"] == "to_remove" and key not in found:  # taken off the dataset by a push
            hf.update(status="not_attempted", path=None, member=None, checked_at_utc=ts, updated_at_utc=ts,
                      note="the empty or corrupt copy was taken off HuggingFace")
            store.put("hfinfos", hf)
            counts["empty or corrupt copy taken off HuggingFace"] += 1
            continue
        if hf["status"] == "success" and key not in found:
            if (hf.get("path") or "").startswith(f"pdfs/{UNKNOWN}/"):
                counts["loose in pdfs/unknown/: left as is"] += 1
                continue
            counts["marked on HuggingFace, in no files list: set to not_attempted"] += 1
            hf.update(status="not_attempted", path=None, member=None, checked_at_utc=ts, updated_at_utc=ts,
                      note="not in the dataset's files lists")
            store.put("hfinfos", hf)
    counts["files written"] = store.save()
    return counts
