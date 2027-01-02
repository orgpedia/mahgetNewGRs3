"""``make copy_hdd``: the PDFs downloaded here, copied to the attached drive, in the dataset's folder layout.

Every valid PDF of ``import/pdfs/<dept>/<YYYY-MM>/<key>.pdf`` (pdfinfo: ``valid``) goes to
``<HDD>/pdfs/<dept>/<YYYY-MM>/<key>.pdf`` (``HDD`` defaults to ``/Volumes/4TB/orgpedia/LFS/mahGRs``). A file already
there with the same bytes is left; one there with other bytes is reported and never written over. Each copy is
written to ``<key>.pdf.part``, its SHA-1 checked against the one recorded when it was downloaded, then renamed.
Empty and corrupt PDFs (``.invalid.pdf``) are not copied. The infos are only read.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from mahgetgrs_import.lib.hashes import sha1_b32_bytes
from mahgetgrs_import.lib.infos import folder_of, InfoStore, partition_month
from mahgetgrs_import.lib.progress import Progress

DEFAULT_HDD = Path("/Volumes/4TB/orgpedia/LFS/mahGRs")


def run(infos_root: Path, pdfs_root: Path, hdd: Path, dry_run: bool = False) -> Counter:
    if not (hdd / "pdfs").is_dir():
        raise SystemExit(f"copy_hdd: {hdd}/pdfs is not there: is the drive attached?")
    store = InfoStore(infos_root).load(kinds=("urlinfos", "downloadinfos"))
    todo, counts = [], Counter()
    for key, url in store.rows["urlinfos"].items():
        if not url.get("record_date"):
            continue
        rel = Path(folder_of(url)) / partition_month(url["record_date"]) / f"{key}.pdf"
        src = pdfs_root / rel
        if not src.exists():
            continue
        if store.get("downloadinfos", key).get("pdf_check") != "valid":
            counts["here, not checked valid by pdfinfo: left"] += 1
            continue
        dst = hdd / "pdfs" / rel
        if dst.exists():
            if dst.stat().st_size == src.stat().st_size and dst.read_bytes() == src.read_bytes():
                counts["on the drive already"] += 1
            else:
                counts["on the drive with other bytes: left, see the list"] += 1
                print(f"copy_hdd: {dst} differs from {src}: not written over", flush=True)
            continue
        todo.append((key, src, dst))
    counts["to copy"] = len(todo)
    print(f"copy_hdd: {len(todo)} PDFs to copy to {hdd}/pdfs ({counts['on the drive already']} there already)",
          flush=True)
    if dry_run:
        return counts
    progress = Progress("copy_hdd", len(todo), ("copied", "failed"))
    for done, (key, src, dst) in enumerate(todo, 1):
        data = src.read_bytes()
        want = store.get("downloadinfos", key).get("sha1")
        if want and sha1_b32_bytes(data) != want:
            counts["failed"] += 1
            progress.say(done, counts, f"{key}: the file here is not the SHA-1 recorded: not copied")
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        part = dst.with_name(dst.name + ".part")
        part.write_bytes(data)
        if part.read_bytes() != data:
            part.unlink()
            counts["failed"] += 1
            progress.say(done, counts, f"{key}: the copy read back differs: not kept")
            continue
        part.replace(dst)
        counts["copied"] += 1
        if done % 100 == 0 or done == len(todo):
            progress.say(done, counts, f"{dst.parent.relative_to(hdd)}")
    return counts
