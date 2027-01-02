"""``make hf_zip``: the valid PDFs here into the dataset's month zips in ``LFS/mahGRs``; not pushed (SPEC.md §5.4).

A GR is packed when its PDF is here (``import/pdfs/<dept>/<YYYY-MM>/<key>.pdf``), pdfinfo found it valid, and it is
not on HuggingFace yet; or when it is on HuggingFace in another department's zip than its own (a GR moved, e.g.
``refile_by_code``): then it is taken out of that zip and put in its own, from here or from the old zip. Empty and
corrupt PDFs (``.invalid.pdf``) are never packed.

For each month zip ``pdfs/<dept>/<YYYY-MM>.zip`` touched: its members now (the zip in ``LFS/`` must be there if the
dataset has it: ``make hf_zip`` downloads the missing ones first, ``--list-missing``), less what leaves, plus what comes;
written again stored, names sorted, times fixed (the same files, the same bytes); then read back, every new member's
bytes checked against its SHA-1 (``downloadinfos``). The department's ``<dept>_files.txt`` and ``<dept>_index.tsv``
(each member's byte range and SHA-1) are written again; the zip, the files list and the index are added to
``to_upload.txt``. A zip left empty goes to ``to_delete.txt``, as does a loose
file a GR is taken from (the ten of ``pdfs/unknown/2025-05/``, stage 1b). The GR's hfinfo becomes ``packed`` (its ``path`` and
``member``): not on HuggingFace until the push (``on_hf`` is false; ``hfinfo`` leaves it as it is). A member of the
same name with other bytes already in a zip stops the run.
"""

from __future__ import annotations

import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from mahgetgrs_import.lib.hashes import sha1_b32_bytes
from mahgetgrs_import.lib.infos import folder_of, InfoStore, now_utc, on_hf, partition_month
from mahgetgrs_import.lib.progress import Progress
from mahgetgrs_import.lib.zips import members, write_stored

INDEX_HEADER = "zip\tmember\tstart\tend\tsize\tsha1"


def read_files_list(lfs_root: Path, dept: str) -> set[str]:
    path = lfs_root / "pdfs" / dept / f"{dept}_files.txt"
    return set(path.read_text(encoding="utf-8").split()) if path.exists() else set()


def on_dataset(lfs_root: Path, zip_path: str, lists: dict[str, set[str]]) -> bool:
    """Whether the dataset has this month zip: its files list names a member of that month."""
    _, dept, name = zip_path.split("/")
    month = name[:-4]
    return any(line.startswith(month + "/") for line in lists.setdefault(dept, read_files_list(lfs_root, dept)))


def plan(store: InfoStore, pdfs_root: Path) -> tuple[dict[str, dict], Counter]:
    """zip path -> {"add": {member: (key, source)}, "remove": {member: key}}; source a Path here, or (zip, member)."""
    work: dict[str, dict] = defaultdict(lambda: {"add": {}, "remove": {}})
    loose: dict[str, str] = {}
    counts: Counter = Counter()
    for key, url in store.rows["urlinfos"].items():
        dl, hf = store.get("downloadinfos", key), store.get("hfinfos", key)
        if not url.get("record_date") or hf is None:
            continue
        dept, month = folder_of(url), partition_month(url["record_date"])
        target, member = f"pdfs/{dept}/{month}.zip", f"{key}.pdf"
        here = pdfs_root / dept / month / member
        if hf.get("status") == "packed" and hf.get("path") == target:
            continue
        if on_hf(hf):
            if hf.get("path") == target:
                continue
            valid_here = here.exists() and dl.get("pdf_check") == "valid"
            if not (hf.get("path") or "").endswith(".zip"):  # a loose file on the dataset
                loose[hf["path"]] = key
                work[target]["add"][member] = (key, here if valid_here else ("loose", hf["path"]))
                counts["on HuggingFace as a loose file: into its zip"] += 1
                continue
            source = here if valid_here else (hf["path"], hf["member"])
            work[hf["path"]]["remove"][hf["member"]] = key
            work[target]["add"][member] = (key, source)
            counts["on HuggingFace in another department's zip: moved"] += 1
        elif here.exists() and dl.get("pdf_check") == "valid":
            work[target]["add"][member] = (key, here)
            counts["here, not on HuggingFace: packed"] += 1
        elif here.exists():
            counts["here, not checked valid: left (download again)"] += 1
    work["loose"] = loose  # loose files on the dataset taken into zips
    return work, counts


def missing_zips(work: dict[str, dict], lfs_root: Path) -> list[str]:
    """The dataset's files hf_zip needs and LFS/ lacks: month zips it writes into, and loose files it takes."""
    lists: dict[str, set[str]] = {}
    zips = [z for z in work if z != "loose" and not (lfs_root / z).exists() and on_dataset(lfs_root, z, lists)]
    needed_loose = [p for p, key in work.get("loose", {}).items() if not (lfs_root / p).exists()
                    and any(isinstance(s, tuple) and s[0] == "loose" and s[1] == p for w in work.values()
                            if isinstance(w, dict) and "add" in w for _, s in w["add"].values())]
    return sorted(zips + needed_loose)


def _write_lines(path: Path, lines: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    part.write_text("".join(line + "\n" for line in lines), encoding="utf-8")
    part.replace(path)


def _add_to_list(path: Path, item: str) -> None:
    have = set(path.read_text(encoding="utf-8").split()) if path.exists() else set()
    if item not in have:
        _write_lines(path, sorted(have | {item}))


def run(infos_root: Path, pdfs_root: Path, lfs_root: Path, dry_run: bool = False,
        list_missing: bool = False) -> Counter:
    store = InfoStore(infos_root).load(kinds=("urlinfos", "downloadinfos", "hfinfos"))
    work, counts = plan(store, pdfs_root)
    absent = missing_zips(work, lfs_root)
    loose = work.pop("loose", {})
    if list_missing:
        print("\n".join(absent))
        return Counter(zips=len(absent))
    counts["zips to write"] = len(work)
    print(f"hf_zip: {sum(len(w['add']) for w in work.values())} PDFs into {len(work)} month zips"
          f" ({len(absent)} of them to fetch from the dataset first)", flush=True)
    if absent:
        for z in absent[:10]:
            print(f"  not in {lfs_root}: {z}", flush=True)
        if not dry_run:
            raise SystemExit("hf_zip: fetch the zips first (make hf_zip does: --list-missing, then hf download)")
    if dry_run:
        return counts
    progress = Progress("hf_zip", len(work), ("zips written", "PDFs packed"))
    taken: dict[tuple[str, str], bytes] = {}
    order = sorted(work, key=lambda z: (not work[z]["remove"], z))  # zips giving members up first: their bytes kept
    for dept in sorted({z.split("/")[1] for z in order}):  # before any zip is written: an index made from the
        folder = lfs_root / "pdfs" / dept                  # changed zips alone would replace the dataset's whole one
        if read_files_list(lfs_root, dept) and not (folder / f"{dept}_index.tsv").exists():
            raise SystemExit(f"hf_zip: {folder}/{dept}_index.tsv is missing but {dept}_files.txt lists files: "
                             "run `make import` first")
    ts = now_utc()
    for done, zip_path in enumerate(order, 1):
        w = work[zip_path]
        path = lfs_root / zip_path
        files: dict[str, bytes] = {}
        if path.exists():
            with zipfile.ZipFile(path) as archive:
                files = {i.filename: archive.read(i) for i in archive.infolist() if not i.is_dir()}
        for member, key in w["remove"].items():
            if member in files:
                taken[(zip_path, member)] = files.pop(member)
        added = {}
        for member, (key, source) in w["add"].items():
            if isinstance(source, Path):
                data = source.read_bytes()
            elif source[0] == "loose":
                data = (lfs_root / source[1]).read_bytes()
            else:
                data = taken.get(tuple(source))
            if data is None:
                raise SystemExit(f"hf_zip: {key}: its bytes are in {source}, not read yet: stopping")
            want = store.get("downloadinfos", key).get("sha1")
            if want and sha1_b32_bytes(data) != want:
                raise SystemExit(f"hf_zip: {key}: its bytes are not the SHA-1 recorded ({want}): stopping")
            if member in files and files[member] != data:
                raise SystemExit(f"hf_zip: {zip_path} has another {member}: stopping")
            files[member] = data
            added[member] = key
        _, dept, name = zip_path.split("/")
        month = name[:-4]
        index_path = lfs_root / "pdfs" / dept / f"{dept}_index.tsv"
        list_path = lfs_root / "pdfs" / dept / f"{dept}_files.txt"
        listed = read_files_list(lfs_root, dept)
        listed = {line for line in listed if not (line.startswith(month + "/") and line[len(month) + 1:] in w["remove"])}
        rows = [line for line in (index_path.read_text(encoding="utf-8").splitlines()[1:] if index_path.exists() else [])
                if line.split("\t")[0] != zip_path]
        if files:
            path.parent.mkdir(parents=True, exist_ok=True)
            write_stored(path, files)
            with path.open("rb") as raw:  # read back: every member's bytes, by its range
                for m in members(path):
                    raw.seek(m.start)
                    data = raw.read(m.end - m.start + 1)
                    if data != files[m.name]:
                        raise SystemExit(f"hf_zip: {zip_path} {m.name}: read back differs: stopping")
                    rows.append(f"{zip_path}\t{m.name}\t{m.start}\t{m.end}\t{m.size}\t{sha1_b32_bytes(data)}")
            listed |= {f"{month}/{m}" for m in files}
            _add_to_list(lfs_root / "to_upload.txt", zip_path)
        else:
            path.unlink(missing_ok=True)
            _add_to_list(lfs_root / "to_delete.txt", zip_path)
            counts["zips left empty: to delete"] += 1
        _write_lines(list_path, sorted(listed))
        _write_lines(index_path, [INDEX_HEADER] + sorted(rows, key=lambda r: (r.split("\t")[0], r.split("\t")[1])))
        for item in (f"pdfs/{dept}/{dept}_files.txt", f"pdfs/{dept}/{dept}_index.tsv"):
            _add_to_list(lfs_root / "to_upload.txt", item)
        for member, key in added.items():
            hf = store.get("hfinfos", key)
            hf.update(status="packed", path=zip_path, member=member, size=len(files[member]),
                      sha1=sha1_b32_bytes(files[member]), packed_at_utc=ts, updated_at_utc=ts, error="")
            store.put("hfinfos", hf)
        for loose_path, key in loose.items():
            if key in added.values():
                _add_to_list(lfs_root / "to_delete.txt", loose_path)
        counts["zips written"] += 1
        counts["PDFs packed"] += len(added)
        store.save()  # after every zip: the infos say what the zips hold
        progress.say(done, counts, f"{zip_path}: +{len(added)} -{len(w['remove'])} = {len(files)} members")
    counts["files written"] = store.save()
    return counts
