"""``make check_lfs``: the dataset as ``LFS/mahGRs`` holds it, checked before a push, independently of ``hf_zip``.

Reads only: the files lists and byte indexes of every department, every month zip in ``LFS/`` (the ones not here
are on HuggingFace as they were), ``to_upload.txt``, ``to_delete.txt``, and the infos. A problem is any of:

* a files list and the department's index naming different members;
* a zip here whose members, ranges or sizes are not its index's rows, or a member whose bytes (read by its range)
  are not its index's SHA-1;
* a member in two zips;
* a GR the infos say is on HuggingFace or packed that no files list names at its ``path``/``member``; a packed GR
  whose zip is not here, or whose bytes are not its downloadinfo's SHA-1;
* a member of a files list that no GR's hfinfo places there (the name-codes of 2012 are matched by their code);
* an empty or corrupt PDF in a zip (pdfinfo, or ``to_remove``);
* a zip, files list or index changed for a packed GR and not in ``to_upload.txt``; a line of ``to_upload.txt`` that
  is not here; a path in ``to_delete.txt`` that a files list still names.

The report goes to ``logs/check-lfs.md``; the run fails if there is any problem.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path

from mahgetgrs_import.lib.hashes import sha1_b32_bytes
from mahgetgrs_import.lib.infos import InfoStore, on_hf
from mahgetgrs_import.lib.progress import Progress
from mahgetgrs_import.lib.zips import members

SHOWN = 15


def _lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8").split() if path.exists() else []


def run(infos_root: Path, lfs_root: Path, report_path: Path, hashes: bool = True) -> tuple[list[str], Counter]:
    problems: dict[str, list[str]] = defaultdict(list)
    counts: Counter = Counter()
    pdfs = lfs_root / "pdfs"
    listed: dict[str, set[str]] = {}            # zip path -> members, by the files lists
    index: dict[str, dict[str, list[str]]] = {}  # zip path -> member -> [start, end, size, sha1]
    for dept_dir in sorted(p for p in pdfs.iterdir() if p.is_dir()):
        dept = dept_dir.name
        for line in _lines(dept_dir / f"{dept}_files.txt"):
            month, member = line.split("/", 1)
            listed.setdefault(f"pdfs/{dept}/{month}.zip", set()).add(member)
            counts["members in the files lists"] += 1
        idx = dept_dir / f"{dept}_index.tsv"
        if idx.exists():
            for row in idx.read_text(encoding="utf-8").splitlines()[1:]:
                z, m, *rest = row.split("\t")
                index.setdefault(z, {})[m] = rest
    for z in sorted(set(listed) | set(index)):
        a, b = listed.get(z, set()), set(index.get(z, {}))
        if a != b:
            problems["files list and index differ"].append(
                f"{z}: only in the files list {sorted(a - b)[:3]}, only in the index {sorted(b - a)[:3]}")
    seen: dict[str, str] = {}
    for z, ms in listed.items():
        for m in ms:
            if m in seen:
                problems["a member in two zips"].append(f"{m}: {seen[m]} and {z}")
            seen[m] = z
    local = sorted(str(p.relative_to(lfs_root)) for p in pdfs.glob("*/*.zip"))
    counts["zips here"] = len(local)
    counts["zips in the files lists"] = len(listed)
    progress = Progress("check_lfs", len(local), ())
    for n, z in enumerate(local, 1):
        rows = index.get(z, {})
        found = {m.name: m for m in members(lfs_root / z)}
        if set(found) != set(rows):
            problems["a zip here and its index differ"].append(
                f"{z}: not in the index {sorted(set(found) - set(rows))[:3]}, not in the zip {sorted(set(rows) - set(found))[:3]}")
        with (lfs_root / z).open("rb") as raw:
            for name, m in found.items():
                row = rows.get(name)
                if row is None:
                    continue
                if [str(m.start), str(m.end), str(m.size)] != row[:3] or not m.stored:
                    problems["a member's range is not its index row"].append(f"{z} {name}")
                elif hashes:
                    raw.seek(m.start)
                    if sha1_b32_bytes(raw.read(m.end - m.start + 1)) != row[3]:
                        problems["a member's bytes are not its index SHA-1"].append(f"{z} {name}")
                counts["members read"] += 1
        if n % 50 == 0 or n == len(local):
            progress.say(n, counts)

    store = InfoStore(infos_root).load(kinds=("urlinfos", "downloadinfos", "hfinfos"))
    placed: dict[tuple[str, str], str] = {}
    upload = set(_lines(lfs_root / "to_upload.txt"))
    for key, hf in store.rows["hfinfos"].items():
        dl = store.get("downloadinfos", key) or {}
        status = hf.get("status")
        if status == "to_remove" or (status == "success" and hf.get("to_remove")):
            counts["to come off HuggingFace (empty or corrupt)"] += 1
            if hf.get("member") in listed.get(hf.get("path"), set()):
                problems["an empty or corrupt PDF still in a files list"].append(f"{key} {hf.get('path')}")
            continue
        if not (on_hf(hf) or status == "packed"):
            continue
        counts["packed" if status == "packed" else "on HuggingFace"] += 1
        path, member = hf.get("path") or "", hf.get("member") or ""
        placed[(path, member)] = key
        if not path.endswith(".zip"):
            counts["on HuggingFace as a loose file"] += 1
            continue
        if member not in listed.get(path, set()):
            problems["on HuggingFace or packed, not in its files list"].append(f"{key} {status} {path} {member}")
        if dl.get("pdf_check") in ("empty", "corrupt"):
            problems["an empty or corrupt PDF in a zip"].append(f"{key} {path}")
        url = store.get("urlinfos", key)
        if url and f"pdfs/{url['department_code']}/" not in path:
            problems["in another department's zip than its own"].append(f"{key} {url['department_code']} {path}")
        if status == "packed":
            dept = path.split("/")[1]
            for item in (path, f"pdfs/{dept}/{dept}_files.txt", f"pdfs/{dept}/{dept}_index.tsv"):
                if item not in upload:
                    problems["changed for a packed GR, not in to_upload.txt"].append(f"{item} ({key})")
            if not (lfs_root / path).exists():
                problems["packed, its zip not here"].append(f"{key} {path}")
            elif dl.get("sha1") and (index.get(path, {}).get(member) or [None] * 4)[3] != dl["sha1"]:
                problems["packed, not the SHA-1 downloaded"].append(f"{key} {path}")
    by_code = {u.get("unique_code"): k for k, u in store.rows["urlinfos"].items() if u.get("unique_code") not in (None, k)}
    for z, ms in listed.items():
        for m in ms:
            if (z, m) not in placed:
                code = m[:-4]
                key = code if code in store.rows["hfinfos"] else by_code.get(code)
                hf = store.get("hfinfos", key) if key else None
                if hf and (hf.get("status") == "to_remove" or hf.get("to_remove")):
                    continue
                problems["in a files list, no GR placed there"].append(f"{z} {m}")
    for item in upload:
        if not (lfs_root / item).exists():
            problems["in to_upload.txt, not here"].append(item)
    for item in _lines(lfs_root / "to_delete.txt"):
        if item.endswith(".zip") and item in listed:
            problems["in to_delete.txt, still in a files list"].append(item)
    counts["to upload"] = len(upload)
    counts["to delete"] = len(_lines(lfs_root / "to_delete.txt"))

    lines = ["# LFS/mahGRs checked before a push", "", "| | count |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in counts.items()]
    lines += ["", f"## Problems: {sum(len(v) for v in problems.values())}", ""]
    for kind, items in problems.items():
        lines += [f"### {kind}: {len(items)}", ""] + [f"- {i}" for i in items[:SHOWN]]
        lines += ([f"- … and {len(items) - SHOWN} more"] if len(items) > SHOWN else []) + [""]
    if not problems:
        lines.append("None.")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return [f"{k}: {len(v)}" for k, v in problems.items()], counts
