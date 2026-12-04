"""``make hfscan``: stage 1b, every PDF on HuggingFace put in order, a department at a time (SPEC.md §10).

Downloads only; uploads nothing. For each department:

1. Its zips downloaded together into ``LFS/mahGRs/pdfs/<dept>/`` with the ``hf`` command line.
2. Every member read: its SHA-1 (base32), its byte range, its pdfinfo (pypdfium2). The infos updated: hfinfos
   (``sha1``, ``size``), downloadinfos (``pdf_check``, ``sha1``, ``size``), pdfinfos in the new shape.
3. A member ``pdfinfo`` finds empty or corrupt is to come off HuggingFace: its bytes kept as
   ``import/pdfs/<dept>/<YYYY-MM>/<record_key>.invalid.pdf`` for archive.org, its download ``failed`` (to fetch again
   from the site), its hfinfo marked ``to_remove``. A member not named ``<record_key>.pdf`` (the six of §5.2) is
   renamed. A member compressed (not stored) is stored.
4. A zip needing any of these is written again, corrected, kept in ``LFS/mahGRs/``, and listed in
   ``LFS/mahGRs/to_upload.txt``; a zip needing nothing is deleted once read.
5. ``<dept>_index.tsv`` written whole from the department's zips as they will be; ``<dept>_files.txt`` rewritten if a
   member was removed or renamed (and listed in ``to_upload.txt``).
6. The department recorded as done in ``import/logs/hfscan-done.txt``, so a stopped run goes on with the next.
"""

from __future__ import annotations

import subprocess
import time
import zipfile
from collections import Counter
from pathlib import Path

from mahgetGRs import pdfinfo
from mahgetGRs.lib import zips
from mahgetGRs.lib.hashes import sha1_b32_bytes, to_b32
from mahgetGRs.lib.infos import InfoStore, is_record_key, now_utc

DATASET = "Orgpedia/mahGRs"
INDEX_HEADER = "zip\tmember\tstart\tend\tsize\tsha1"


def download_department(lfs_root: Path, dept: str) -> None:
    """The department's zips, with the hf command line (SPEC.md §4: no Python program talks to HuggingFace)."""
    subprocess.run(["hf", "download", DATASET, "--repo-type", "dataset", "--local-dir", str(lfs_root),
                    "--include", f"pdfs/{dept}/*.zip"], check=True)


def scan_department(dept: str, lfs_root: Path, infos_root: Path, pdfs_root: Path, keep_zips: bool = False) -> Counter:
    counts: Counter = Counter()
    folder = lfs_root / "pdfs" / dept
    zip_paths = sorted(folder.glob("*.zip"))
    if not zip_paths:
        raise SystemExit(f"hfscan: no zips in {folder}")
    store = InfoStore(infos_root).load(kinds=("urlinfos", "downloadinfos", "pdfinfos", "hfinfos"), depts={dept})
    by_code = {u.get("unique_code"): k for k, u in store.rows["urlinfos"].items() if u.get("unique_code") != k}
    ts = now_utc()
    index_lines: list[str] = []
    files_lines: list[str] = []
    changed_files: list[Path] = []
    files_list_changed = False

    for zip_path in zip_paths:
        month = zip_path.stem
        dataset_zip = f"pdfs/{dept}/{zip_path.name}"
        kept: dict[str, bytes] = {}
        sha1_of: dict[str, str] = {}
        rewrite = False
        with zipfile.ZipFile(zip_path) as archive:
            for member in zips.members(zip_path):
                counts["members"] += 1
                data = archive.read(member.name)
                stem = member.name[:-4] if member.name.endswith(".pdf") else member.name
                key = stem if is_record_key(stem) else by_code.get(stem)
                sha1 = sha1_b32_bytes(data)
                if not member.stored:
                    rewrite = True
                    counts["member compressed: stored again"] += 1
                if key is None or store.get("hfinfos", key) is None:
                    counts["member not in the infos: kept as it is"] += 1
                    kept[member.name] = data
                    sha1_of[member.name] = sha1
                    continue
                hf, dl = store.get("hfinfos", key), store.get("downloadinfos", key)
                old = to_b32(hf.get("sha1"))
                if old and old != sha1:
                    counts["SHA-1 differs from the old records"] += 1
                    hf["sha1_old"] = old
                elif old:
                    counts["SHA-1 as the old records"] += 1
                try:
                    measured = pdfinfo.measure(data)
                except pdfinfo.PdfProblem as problem:
                    counts[f"to come off HuggingFace: {problem.kind}"] += 1
                    url = store.get("urlinfos", key)
                    invalid = pdfs_root / url["department_code"] / month / f"{key}.invalid.pdf"
                    invalid.parent.mkdir(parents=True, exist_ok=True)
                    invalid.write_bytes(data)
                    store.put("pdfinfos", {"record_key": key, "status": "failed", "error": str(problem),
                                           "updated_at_utc": ts})
                    dl.update(status="failed", error=problem.kind, pdf_check=problem.kind, sha1=sha1, size=len(data),
                              next_attempt_after_utc=None, updated_at_utc=ts,
                              note="the copy on HuggingFace is " + problem.kind + ": to download again from the site")
                    store.put("downloadinfos", dl)
                    hf.update(sha1=sha1, size=len(data), to_remove=problem.kind, updated_at_utc=ts)
                    store.put("hfinfos", hf)
                    rewrite = True
                    files_list_changed = True
                    continue
                name = f"{key}.pdf"
                if member.name != name:
                    counts["renamed to <record_key>.pdf"] += 1
                    rewrite = True
                    files_list_changed = True
                kept[name] = data
                sha1_of[name] = sha1
                store.put("pdfinfos", {"record_key": key, "status": "success", "error": "", "updated_at_utc": ts,
                                       **measured})
                hf.update(sha1=sha1, size=len(data), path=dataset_zip, member=name, updated_at_utc=ts)
                store.put("hfinfos", hf)
                dl.update(pdf_check="valid", sha1=sha1, size=len(data), updated_at_utc=ts)
                if dl["status"] != "success":
                    dl.update(status="success", error="")
                store.put("downloadinfos", dl)
                counts["valid"] += 1
        if rewrite:
            if kept:
                zips.write_stored(zip_path, kept)
            else:
                zip_path.unlink()
                counts["zip emptied: to delete on HuggingFace"] += 1
            changed_files.append(zip_path)
            counts["zips corrected, kept to upload"] += 1
        if kept:
            for m in sorted(zips.members(zip_path), key=lambda m: m.name):
                index_lines.append(f"{dataset_zip}\t{m.name}\t{m.start}\t{m.end}\t{m.size}\t{sha1_of[m.name]}")
                files_lines.append(f"{month}/{m.name}")
        if not rewrite and not keep_zips:
            zip_path.unlink()

    (folder / f"{dept}_index.tsv").write_text(INDEX_HEADER + "\n" + "\n".join(index_lines) + "\n", encoding="utf-8")
    counts["index lines"] = len(index_lines)
    if files_list_changed:
        files_list = folder / f"{dept}_files.txt"
        files_list.write_text("\n".join(sorted(files_lines)) + "\n", encoding="utf-8")
        changed_files.append(files_list)
    if changed_files:
        with (lfs_root / "to_upload.txt").open("a", encoding="utf-8") as handle:
            for path in changed_files:
                handle.write(f"{path.relative_to(lfs_root).as_posix()}\n")
    counts["files written"] = store.save()
    return counts


def run(lfs_root: Path, infos_root: Path, pdfs_root: Path, depts: list[str], download: bool = True,
        keep_zips: bool = False, budget_seconds: float = 0, done_file: Path = Path("logs/hfscan-done.txt")) -> Counter:
    done = set(done_file.read_text().split()) if done_file.exists() else set()
    todo = [d for d in depts if d not in done]
    print(f"hfscan: {len(todo)} departments to do ({len(done)} done)", flush=True)
    deadline = time.monotonic() + budget_seconds if budget_seconds else None
    total: Counter = Counter()
    for dept in todo:
        if deadline is not None and time.monotonic() > deadline:
            total["departments left (budget spent)"] = len(todo) - total["departments done"]
            break
        started = time.monotonic()
        if download:
            download_department(lfs_root, dept)
        counts = scan_department(dept, lfs_root, infos_root, pdfs_root, keep_zips)
        done_file.parent.mkdir(parents=True, exist_ok=True)
        with done_file.open("a") as handle:
            handle.write(dept + "\n")
        total.update(counts)
        total["departments done"] += 1
        summary = ", ".join(f"{k} {v}" for k, v in sorted(counts.items()) if k != "files written")
        print(f"hfscan: {dept} done in {(time.monotonic() - started) / 60:.1f} min: {summary}", flush=True)
    return total
