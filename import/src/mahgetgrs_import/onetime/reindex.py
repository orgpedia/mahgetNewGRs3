"""Once, by hand (December 16, 2026): the files lists and indexes the late CI run wrote, put back.

The CI run of December 15's 21:07 IST slot started 20 hours late and pushed the day's PDFs to the dataset at 07:29 UTC
on December 16. At 07:53 UTC a `make push_hf` from a Mac, made from files lists and indexes fetched before 07:29,
uploaded every department's index (and its own departments' files lists) over the CI run's. The PDFs are all there
(the two wrote different month zips); the bookkeeping of the CI run's zips is not. This puts it back from the zips
themselves:

    uv run python -m mahgetgrs_import.onetime.reindex find     [--date 2026-12-16]
        Before `make import`: the month zips of the GRs whose hfinfos say they were pushed on that day, less the
        zips of the Mac's own push (LFS/mahGRs/pushed-<that day>T*.txt), written to import/logs/reindex-zips.txt.

    uv run python -m mahgetgrs_import.onetime.reindex fetch
        After `make import`: each of those zips here set aside (`.stale`) and fetched again as the dataset has it now,
        with the `hf` command line.

    uv run python -m mahgetgrs_import.onetime.reindex rebuild  [--dry-run]
        For each of those zips: its members, their byte ranges and SHA-1s, read from the zip; its rows in its
        department's index replaced by them, and its month's lines in the files list replaced by its members; nothing
        else in those files changed. The lists and indexes changed go to LFS/mahGRs/to_upload.txt.

Then `make hfinfo`, `make check_lfs`, `make push_hf` (SPEC.md 0.31).
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from mahgetgrs_import.lib.hashes import sha1_b32_bytes
from mahgetgrs_import.lib.infos import InfoStore
from mahgetgrs_import.lib.zips import members

LFS = Path("LFS/mahGRs")
LIST = Path("import/logs/reindex-zips.txt")
DATASET = "Orgpedia/mahGRs"
HEADER = "zip\tmember\tstart\tend\tsize\tsha1"


def find(infos_root: Path, lfs_root: Path, date: str, out: Path = LIST) -> Counter:
    store = InfoStore(infos_root).load(kinds=("hfinfos",))
    ours: set[str] = set()
    for pushed in lfs_root.glob(f"pushed-{date.replace('-', '')}T*.txt"):
        ours |= set(pushed.read_text(encoding="utf-8").split())
    counts: Counter = Counter()
    zips: dict[str, int] = {}
    for hf in store.rows["hfinfos"].values():
        if hf.get("status") == "success" and (hf.get("pushed_at_utc") or "").startswith(date) \
                and (hf.get("path") or "").endswith(".zip"):
            if hf["path"] in ours:
                counts["GRs of this Mac's own push (its indexes are right)"] += 1
                continue
            zips[hf["path"]] = zips.get(hf["path"], 0) + 1
            counts["GRs of the other push"] += 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(f"{z}\n" for z in sorted(zips)), encoding="utf-8")
    for z, n in sorted(zips.items()):
        print(f"reindex: {z}: {n} GRs pushed {date}", flush=True)
    counts["zips to put right"] = len(zips)
    counts["list"] = str(out)
    return counts


def fetch(lfs_root: Path, zips: list[str], dataset: str = DATASET) -> Counter:
    counts: Counter = Counter()
    hf = Path(sys.executable).with_name("hf")
    for z in zips:
        path = lfs_root / z
        if path.exists():
            path.replace(path.with_name(path.name + ".stale"))
            counts["copies here set aside (.stale)"] += 1
        subprocess.run([str(hf), "download", dataset, "--repo-type", "dataset", "--local-dir", str(lfs_root),
                        "--include", z], check=True)
        if not path.exists():
            raise SystemExit(f"reindex: {z} did not come")
        counts["zips fetched"] += 1
    return counts


def _write(path: Path, lines: list[str]) -> None:
    part = path.with_name(path.name + ".part")
    part.write_text("".join(line + "\n" for line in lines), encoding="utf-8")
    part.replace(path)


def rebuild(lfs_root: Path, zips: list[str], dry_run: bool = False) -> Counter:
    counts: Counter = Counter()
    changed: set[str] = set()
    for z in zips:
        path = lfs_root / z
        if not path.exists():
            raise SystemExit(f"reindex: {z} is not here: run `reindex fetch` first")
        _, dept, name = z.split("/")
        month = name[:-4]
        rows = []
        with path.open("rb") as raw:
            for m in members(path):
                if not m.stored:
                    raise SystemExit(f"reindex: {z} {m.name} is compressed: no byte range to give")
                raw.seek(m.start)
                rows.append(f"{z}\t{m.name}\t{m.start}\t{m.end}\t{m.size}\t{sha1_b32_bytes(raw.read(m.end - m.start + 1))}")
        index_path = lfs_root / "pdfs" / dept / f"{dept}_index.tsv"
        list_path = lfs_root / "pdfs" / dept / f"{dept}_files.txt"
        old_index = index_path.read_text(encoding="utf-8").splitlines()[1:] if index_path.exists() else []
        old_list = list_path.read_text(encoding="utf-8").split() if list_path.exists() else []
        before = {r for r in old_index if r.split("\t")[0] == z}
        keep = [r for r in old_index if r.split("\t")[0] != z]
        new_index = sorted(keep + rows, key=lambda r: (r.split("\t")[0], r.split("\t")[1]))
        lines_before = {line for line in old_list if line.startswith(month + "/")}
        new_lines = {f"{month}/{r.split(chr(9))[1]}" for r in rows}
        new_list = sorted({line for line in old_list if not line.startswith(month + "/")} | new_lines)
        added, wrong = set(rows) - before, before - set(rows)
        print(f"reindex: {z}: {len(rows)} members; index rows {len(before)} -> {len(rows)} "
              f"({len(added)} new or corrected, {len(wrong)} wrong ones gone); files list "
              f"{len(lines_before)} -> {len(new_lines)}", flush=True)
        counts["index rows new or corrected"] += len(added)
        counts["index rows that were wrong, gone"] += len(wrong)
        counts["files-list lines added"] += len(new_lines - lines_before)
        counts["files-list lines gone"] += len(lines_before - new_lines)
        if added or wrong:
            changed.add(str(index_path.relative_to(lfs_root)))
        if new_lines != lines_before:
            changed.add(str(list_path.relative_to(lfs_root)))
        if not dry_run:
            _write(index_path, [HEADER] + new_index)
            _write(list_path, new_list)
    if not dry_run and changed:
        upload = lfs_root / "to_upload.txt"
        have = set(upload.read_text(encoding="utf-8").split()) if upload.exists() else set()
        _write(upload, sorted(have | changed))
    counts["lists and indexes to upload"] = len(changed)
    return counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="reindex", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--infos", default="import/infos", type=Path)
    parser.add_argument("--lfs", default=LFS, type=Path)
    sub = parser.add_subparsers(dest="step", required=True)
    p = sub.add_parser("find")
    p.add_argument("--date", default=datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    sub.add_parser("fetch")
    p = sub.add_parser("rebuild")
    p.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if args.step == "find":
        counts = find(args.infos, args.lfs, args.date)
    else:
        if not LIST.exists():
            raise SystemExit(f"reindex: {LIST} is not there: run `reindex find` first")
        zips = LIST.read_text(encoding="utf-8").split()
        counts = fetch(args.lfs, zips) if args.step == "fetch" else rebuild(args.lfs, zips, args.dry_run)
    print(args.step)
    for k, v in counts.items():
        print(f"  {k}: {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
