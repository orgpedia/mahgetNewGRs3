"""Once, by hand (December 2026): the GRs whose PDF is on archive.org and nowhere else, copied here for the dataset.

5,869 GRs (all but 8 of 2022-2023) were uploaded to archive.org by the old repositories while the GR site still served
them; the site now answers 404, so they never reached the dataset. A person decided (December 15, 2026) to take them
from archive.org, once, as an exception to import.md §I7 rule 8 (sources only from the publisher); SPEC.md records it.

    uv run python -m mahgetgrs_import.onetime.from_archive fetch [--workers 4] [--max N] [--budget SECONDS] [--dry-run]
        For each GR with an archive.org item and no PDF on the dataset or here: ``<record_key>.pdf`` downloaded straight
        from the item (one request; every item seen so far names its PDF so), its length checked against what the
        server said it sent; only if that is not there, the item's file list (metadata API), its one original PDF,
        and its SHA-1 checked against archive.org's own (``checked`` in results.jsonl says which). Then the file checked as ``download`` checks one (lib/filecheck.py), written as
        ``import/from_archive/<dept>/<YYYY-MM>/<record_key>.pdf`` through ``.part``, and a line appended to
        ``import/from_archive/results.jsonl`` (copied or not, and why). **It writes nothing in import/infos or
        import/pdfs**, so it runs for a day or more beside the nightly job and ``git pull``. Stopped, it is run again:
        a GR results.jsonl says was copied is not fetched again (one not copied is tried again). ``--workers`` GRs at
        once (default 4: archive.org answers slowly, about 13 s a GR, so one at a time takes a day); each worker pauses
        before each request, and a 429 or 503 is waited out.

    uv run python -m mahgetgrs_import.onetime.from_archive record [--dry-run]
        Once fetch is done, when no job runs here (minutes): each GR results.jsonl says was copied moved to
        ``import/pdfs/<dept>/<YYYY-MM>/``, and its downloadinfos line written: ``success``, ``source: archive.org``,
        the URL, SHA-1, size, ``pdf_check``, and a note; its tries are left as they were. One save at the end.

    uv run python -m mahgetgrs_import.onetime.from_archive stale_zips [--dry-run]
        After ``make import`` (fresh files lists and indexes): every month zip in LFS/mahGRs whose members are not
        its index's (the CI job pushed to it since it was fetched) renamed ``<zip>.stale``, so ``make push_hf``
        fetches it again before adding members to it.

Then ``make push_hf`` zips them, checks LFS/ and uploads, as for any download. ``import/from_archive/`` is not in git.
"""

from __future__ import annotations

import argparse
import base64
import json
import time
import urllib.parse
from collections import Counter
from pathlib import Path

from mahgetgrs_import.download import pdf_path
from mahgetgrs_import.lib.filecheck import check
from mahgetgrs_import.lib.hashes import sha1_b32_bytes
from mahgetgrs_import.lib.infos import InfoStore, new_status_row, now_utc, on_hf
from mahgetgrs_import.lib.progress import Progress
from mahgetgrs_import.lib.zips import members

META_URL = "https://archive.org/metadata/{identifier}"
FILE_URL = "https://archive.org/download/{identifier}/{name}"
NOTE = "one-time copy from archive.org (December 2026): the GR site answers 404; the PDF the old repositories uploaded"
PAUSE = 1.0
RETRIES = 5

_sleep = time.sleep


def _session():
    import requests
    s = requests.Session()
    s.headers["User-Agent"] = "mahgetNewGRs3 one-time copy (orgpedia)"
    return s


def _get(session, url: str):
    """GET with the pause; a 429 or 503 waited out (its Retry-After, else a minute), never counted as a failure."""
    for n in range(RETRIES):
        _sleep(PAUSE)
        r = session.get(url, timeout=120, allow_redirects=True)
        if r.status_code in (429, 503):
            wait = float(r.headers.get("Retry-After") or 60 * (n + 1))
            print(f"from_archive: archive.org asks us to wait ({r.status_code}): {wait:.0f} s", flush=True)
            _sleep(wait)
            continue
        return r
    raise RuntimeError(f"archive.org still busy after {RETRIES} waits: {url}")


def pick_file(files: list[dict], key: str, unique_code: str) -> dict | None:
    """The item's PDF: ``<record_key>.pdf``, else ``<unique_code>.pdf``, else its only original PDF, else the largest."""
    pdfs = [f for f in files if f.get("name", "").lower().endswith(".pdf") and f.get("source", "original") == "original"]
    for want in (f"{key}.pdf", f"{unique_code}.pdf"):
        for f in pdfs:
            if f["name"] == want:
                return f
    if not pdfs:
        return None
    return max(pdfs, key=lambda f: int(f.get("size") or 0))


STAGE = Path("import/from_archive")


def done_already(stage: Path) -> set[str]:
    """The GRs already copied into the stage (one not copied is tried again)."""
    results = stage / "results.jsonl"
    if not results.exists():
        return set()
    lines = (json.loads(line) for line in results.open(encoding="utf-8") if line.strip())
    return {line["record_key"] for line in lines if line.get("outcome") == "copied"}


def select(store: InfoStore, pdfs_root: Path, stage: Path = STAGE) -> list[str]:
    here = {p.name.split(".")[0] for p in pdfs_root.glob("*/*/*.*")}
    tried = done_already(stage)
    keys = []
    for key, ar in store.rows["archiveinfos"].items():
        hf = store.get("hfinfos", key) or {}
        if ar.get("status") != "success" or not ar.get("identifier") or on_hf(hf) or hf.get("status") == "packed":
            continue
        recorded = here and key in here and (store.get("downloadinfos", key) or {}).get("status") == "success"
        if recorded or key in tried or store.get("urlinfos", key) is None:  # a file here not recorded: fetched again
            continue
        keys.append(key)
    return sorted(keys, key=lambda k: store.get("urlinfos", k).get("record_date") or "", reverse=True)


def fetch(infos_root: Path, pdfs_root: Path, stage: Path = STAGE, max_records: int = 0, budget_seconds: float = 0,
          dry_run: bool = False, session=None, workers: int = 4) -> Counter:
    """Into ``stage`` only: the infos are read once, at the start, and never written."""
    store = InfoStore(infos_root).load(kinds=("urlinfos", "downloadinfos", "hfinfos", "archiveinfos"))
    keys = select(store, pdfs_root, stage)
    if max_records:
        keys = keys[:max_records]
    counts: Counter = Counter(selected=len(keys), **{"copied by earlier runs": len(done_already(stage))})
    print(f"from_archive: {len(keys)} GRs to copy from archive.org into {stage}", flush=True)
    if dry_run or not keys:
        return counts
    import threading
    from concurrent.futures import ThreadPoolExecutor

    deadline = time.monotonic() + budget_seconds if budget_seconds else None
    stage.mkdir(parents=True, exist_ok=True)
    progress = Progress("from_archive", len(keys), ("copied", "not copied"))
    lock, local = threading.Lock(), threading.local()
    done = [0]

    def one(key: str) -> None:
        if deadline is not None and time.monotonic() > deadline:
            with lock:
                counts["left for the next run (budget spent)"] += 1
            return
        if session is not None:
            sess = session
        else:
            if not hasattr(local, "session"):
                local.session = _session()
            sess = local.session
        url, ar = store.get("urlinfos", key), store.get("archiveinfos", key)
        line = {"record_key": key, "identifier": ar["identifier"], "fetched_at_utc": now_utc()}
        try:
            link = FILE_URL.format(identifier=ar["identifier"], name=f"{key}.pdf")
            r = _get(sess, link)  # one request: the PDF named by its key
            if r.status_code == 200:
                content = r.content
                sent = r.headers.get("Content-Length")
                if sent and sent.isdigit() and int(sent) != len(content):
                    raise ValueError(f"cut short: {len(content)} of {sent} bytes")
                line["checked"] = "length"
            elif r.status_code == 404:  # another name: the item's file list, and archive.org's SHA-1
                meta = _get(sess, META_URL.format(identifier=ar["identifier"]))
                files = meta.json().get("files", []) if meta.status_code == 200 else []
                f = pick_file(files, key, url.get("unique_code") or key)
                if f is None:
                    raise LookupError(f"no PDF in the item (metadata {meta.status_code})")
                link = FILE_URL.format(identifier=ar["identifier"], name=urllib.parse.quote(f["name"]))
                r = _get(sess, link)
                if r.status_code != 200:
                    raise LookupError(f"HTTP {r.status_code}")
                content = r.content
                if f.get("sha1") and sha1_b32_bytes(content) != base64.b32encode(bytes.fromhex(f["sha1"])).decode():
                    raise ValueError("its bytes are not archive.org's SHA-1")
                line["checked"] = "sha1"
            else:
                raise LookupError(f"HTTP {r.status_code}")
            pdf_check, fmt = check(content)
            if pdf_check != "valid":
                raise ValueError(f"the file is {pdf_check}")
            target = pdf_path(stage, url, key, fmt or "pdf")
            target.parent.mkdir(parents=True, exist_ok=True)
            part = target.with_name(target.name + ".part")
            part.write_bytes(content)
            part.replace(target)
            line.update(outcome="copied", file=str(target.relative_to(stage)), url=link, size=len(content),
                        sha1=sha1_b32_bytes(content), format=fmt or "pdf", pdf_check="valid")
            detail = f"{len(content) // 1024} KB"
        except Exception as exc:  # one GR never stops the run
            line.update(outcome="not copied", detail=str(exc)[:200])
            detail = str(exc)[:120]
        with lock:
            counts["copied" if line["outcome"] == "copied" else "not copied"] += 1
            if line["outcome"] != "copied":
                counts[f"not copied: {detail[:40]}"] += 1
            results.write(json.dumps(line, ensure_ascii=False) + "\n")
            results.flush()
            done[0] += 1
            progress.say(done[0], counts, f"{key} {line['outcome']} {detail}")

    with (stage / "results.jsonl").open("a", encoding="utf-8") as results, \
            ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        list(pool.map(one, keys))
    return counts


def record(infos_root: Path, pdfs_root: Path, stage: Path = STAGE, dry_run: bool = False) -> Counter:
    """Once fetch is done: the copied PDFs moved into import/pdfs, and their downloadinfos written, in one save."""
    results = stage / "results.jsonl"
    if not results.exists():
        raise SystemExit(f"from_archive: {results} is not there: run fetch first")
    lines = {}
    for raw in results.open(encoding="utf-8"):
        if raw.strip():
            line = json.loads(raw)
            if line.get("outcome") == "copied" or line["record_key"] not in lines:
                lines[line["record_key"]] = line  # a copy wins over an earlier failure
    store = InfoStore(infos_root).load(kinds=("urlinfos", "downloadinfos", "hfinfos"))
    counts: Counter = Counter()
    for key, line in sorted(lines.items()):
        if line.get("outcome") != "copied":
            counts["not copied (left as it was; see results.jsonl)"] += 1
            continue
        url, hf = store.get("urlinfos", key), store.get("hfinfos", key) or {}
        if url is None or on_hf(hf) or hf.get("status") == "packed":
            counts["on the dataset meanwhile, or no longer in the infos: left"] += 1
            continue
        src = stage / line["file"]
        dst = pdf_path(pdfs_root, url, key, line.get("format") or "pdf")
        if not src.exists() and not dst.exists():
            counts["its file is gone from the stage: left"] += 1
            continue
        if dry_run:
            counts["to record"] += 1
            continue
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            src.replace(dst)
        if sha1_b32_bytes(dst.read_bytes()) != line["sha1"]:
            raise SystemExit(f"from_archive: {dst} is not the SHA-1 fetched: stopping, nothing saved")
        dl = store.get("downloadinfos", key) or new_status_row(key)
        dl.update(status="success", error="", http_status=200, url_fetched=line["url"], source="archive.org",
                  size=line["size"], sha1=line["sha1"], pdf_check="valid", downloaded_at_utc=line["fetched_at_utc"],
                  next_attempt_after_utc=None, updated_at_utc=now_utc(), note=NOTE)
        if line.get("format", "pdf") != "pdf":
            dl["format"] = line["format"]
        else:
            dl.pop("format", None)
        store.put("downloadinfos", dl)
        counts["recorded"] += 1
    if not dry_run:
        counts["files written"] = store.save()
    return counts


def stale_zips(lfs_root: Path, dry_run: bool = False) -> Counter:
    counts: Counter = Counter()
    rows: dict[str, set[tuple[str, str, str]]] = {}
    for idx in (lfs_root / "pdfs").glob("*/*_index.tsv"):
        for line in idx.read_text(encoding="utf-8").splitlines()[1:]:
            z, m, start, end, *_ = line.split("\t")
            rows.setdefault(z, set()).add((m, start, end))
    for path in sorted((lfs_root / "pdfs").glob("*/*.zip")):
        z = str(path.relative_to(lfs_root))
        here = {(m.name, str(m.start), str(m.end)) for m in members(path)}
        if here == rows.get(z, set()):
            counts["zips as the dataset has them"] += 1
            continue
        counts["zips older than the dataset's: renamed .stale"] += 1
        print(f"from_archive: {z}: not as the dataset's index has it -> {z}.stale", flush=True)
        if not dry_run:
            path.rename(path.with_name(path.name + ".stale"))
    return counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="from_archive", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--infos", default="import/infos", type=Path)
    parser.add_argument("--pdfs", default="import/pdfs", type=Path)
    parser.add_argument("--lfs", default="LFS/mahGRs", type=Path)
    sub = parser.add_subparsers(dest="step", required=True)
    p = sub.add_parser("fetch")
    p.add_argument("--max", type=int, default=0)
    p.add_argument("--budget", type=float, default=0)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--workers", type=int, default=4, help="GRs fetched at once (archive.org is slow to answer)")
    p = sub.add_parser("record")
    p.add_argument("--dry-run", action="store_true")
    p = sub.add_parser("stale_zips")
    p.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if args.step == "fetch":
        counts = fetch(args.infos, args.pdfs, STAGE, args.max, args.budget, args.dry_run, workers=args.workers)
    elif args.step == "record":
        counts = record(args.infos, args.pdfs, STAGE, args.dry_run)
    else:
        counts = stale_zips(args.lfs, args.dry_run)
    print(args.step)
    for k, v in counts.items():
        print(f"  {k}: {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
