"""``make archive``: archive.org's copy of each GR, an item a GR (SPEC.md §5.6).

From cabsec2's ``archive.py``, with the items mahgetNewGRs and mahgetGR made: identifier
``in.gov.maharashtra.gr.<unique code>``, collection ``maharashtragr`` (settings), the same metadata.

Three things, in this order (SPEC.md §5.6):
1. **Upload:** a GR of the window (``--since``/``--until``, by GR date; newest first) with no item yet, under
   ``archive_attempts``, not tried today, whose file is to hand: the PDF here (``import/pdfs/``) or its member in a
   month zip in ``LFS/mahGRs/`` (``--list-missing`` prints the zips to ``hf download``). The item carries the Wayback URL if
   waybackinfo has one; else ``wayback_url_added: false``. Never waits for the Wayback Machine.
2. **Replace:** an item holding an empty or corrupt file, when a good PDF has come since: the good one uploaded in
   its place, ``pdf_replaced_at_utc``.
3. **``--add-wayback``:** items without the Wayback URL that waybackinfo now has: only ``wayback_url`` written to the
   item's metadata (nothing else of an old item is touched), ``wayback_url_added: true``. Four at a time.

Never uploaded (December 8, 2026): an empty or corrupt PDF, ``skipped``; a file archive.org refuses ("Uploaded content
is unacceptable"), ``rejected`` at the first refusal: neither is tried again. An item whose GR moved department
(``archiveinfos.metadata_stale``, ``refile_by_code``) has its details written again first.

Needs IA_ACCESS_KEY and IA_SECRET_KEY (.env).
"""

from __future__ import annotations

import re
import tempfile
import time
import zipfile
from collections import Counter
from pathlib import Path

from mahgetgrs_import.download import next_day_utc
from mahgetgrs_import.lib.depts import Depts
from mahgetgrs_import.lib.env import ia_keys
from mahgetgrs_import.lib.progress import Progress
from mahgetgrs_import.lib.hashes import B32_SHA1_RE
from mahgetgrs_import.lib.infos import folder_of, UNKNOWN, InfoStore, now_utc, on_hf, partition_month

PREFIX = "in.gov.maharashtra.gr."
SAFE_RE = re.compile(r"[^A-Za-z0-9._-]+")
CREATOR = "Government of Maharashtra"
METADATA_WORKERS = 4


def identifier_for(url: dict, ar: dict) -> str:
    if ar.get("identifier"):
        return ar["identifier"]
    return PREFIX + (SAFE_RE.sub("-", url.get("unique_code") or url["record_key"]).strip("-") or url["record_key"])


def sha1_hex(b32: str | None) -> str:
    import base64
    return base64.b32decode(b32).hex() if b32 and B32_SHA1_RE.match(b32) else ""


def build_metadata(url: dict, dl: dict, wb: dict, identifier: str, collection: str, dept_name: str = "") -> dict:
    """``department`` in English: the listing's English name, else the department's name_en (depts.yml); the
    Marathi listing's name and title go in ``department_mr`` and ``title_mr``."""
    dept = url.get("department_listed_en") or dept_name or url.get("department_listed") or ""
    title = url.get("title_en") or url.get("title") or ""
    metadata = {
        "collection": collection, "mediatype": "texts", "identifier": identifier,
        "title": f"Maharashtra GR: #{url.get('unique_code') or url['record_key']}", "creator": CREATOR,
        "department": dept, "unique_code": url.get("unique_code") or "", "record_key": url["record_key"],
        "url": url.get("source_url") or "", "date": url.get("record_date") or "", "description": title,
        "subject": ["Maharashtra Government Resolutions"] + ([dept] if dept else []),
        "sha1": sha1_hex(dl.get("sha1")),
        "wayback_url": wb.get("url") if wb.get("status") == "success" else "",
    }
    if url.get("department_listed_mr"):
        metadata["department_mr"] = url["department_listed_mr"]
    if url.get("title_mr") and url.get("title_mr") != title:
        metadata["title_mr"] = url["title_mr"]
    if dl.get("pdf_check") in ("empty", "corrupt"):
        metadata["pdf_check"] = dl["pdf_check"]
    return {k: v for k, v in metadata.items() if v}


def file_for(key: str, url: dict, store: InfoStore, pdfs_root: Path, lfs_root: Path) -> tuple[Path | None, str]:
    """The GR's file to upload: (path, which). Here, or a member of a month zip in LFS/."""
    folder = pdfs_root / folder_of(url) / partition_month(url["record_date"])
    if (folder / f"{key}.pdf").exists():  # never the .invalid.pdf: archive.org takes no empty or corrupt PDF
        return folder / f"{key}.pdf", "here"
    # The zips hold only good PDFs: an empty or corrupt one (to_remove, or pdf_check not valid) is never fetched.
    hf = store.get("hfinfos", key)
    good = store.get("downloadinfos", key).get("pdf_check") in (None, "", "valid")
    if good and on_hf(hf) and hf.get("path") and hf.get("member"):
        zip_path = lfs_root / hf["path"]
        if zip_path.exists():
            return zip_path, f"zip:{hf['member']}"
    return None, ""


def _upload(identifier: str, name: str, path: Path, metadata: dict, keys) -> None:
    import internetarchive as ia
    responses = ia.upload(identifier, files={name: str(path)}, metadata=metadata, access_key=keys[0],
                          secret_key=keys[1], checksum=True, retries=0, validate_identifier=True)  # waits: ours
    bad = [r for r in responses if r.status_code not in (200, None)]  # None: the same file already there
    if bad:
        raise RuntimeError(f"HTTP {bad[0].status_code}: {bad[0].text[:200]}")


def _existing_files(identifier: str, keys) -> set[str] | None:
    """The item's file names, or None when archive.org has no such item."""
    import internetarchive as ia
    item = ia.get_item(identifier, archive_session=ia.get_session(config={"s3": {"access": keys[0], "secret": keys[1]}}))
    return {f["name"] for f in item.files} if item.exists else None


def _refresh(identifier: str, metadata: dict, keys) -> None:
    """An item already there: its details written again (all but identifier, collection and mediatype)."""
    patch = {k: v for k, v in metadata.items() if k not in ("identifier", "collection", "mediatype")}
    ok, text = _modify(identifier, patch, keys)
    if not ok:
        raise RuntimeError(f"rewriting the item's details: {text}")


SLOWDOWN_RE = re.compile(r"reduce your request rate|SlowDown|exceeds global_limit|over_limit|rationing", re.I)


def slowdown_seconds(exc: BaseException, settings) -> float:
    """archive.org asking us to slow down: the seconds to wait (what it asks, plus archive_backoff_seconds), else 0."""
    response = getattr(exc, "response", None)
    status = getattr(response, "status_code", None)
    if not (SLOWDOWN_RE.search(str(exc)) or status in (429, 503)):
        return 0
    asked = 0.0
    header = (getattr(response, "headers", None) or {}).get("Retry-After") if response is not None else None
    if header:
        try:
            asked = float(header)
        except ValueError:
            from email.utils import parsedate_to_datetime
            try:
                asked = max(0.0, parsedate_to_datetime(header).timestamp() - time.time())
            except (TypeError, ValueError):
                asked = 0.0
    return asked + settings.archive_backoff_seconds


_sleep = time.sleep


def _wait(seconds: float, why: str, progress, done: int, counts, deadline) -> bool:
    """Wait, a status line a minute; False (stop the run) if the run's budget ends first."""
    from datetime import datetime, timedelta

    from mahgetgrs_import.lib.progress import IST
    until = time.monotonic() + seconds
    if deadline is not None and until > deadline:
        progress.say(done, counts, f"{why}: the wait ({seconds / 60:.0f} min) goes past the budget; stopping")
        return False
    resume = datetime.now(IST) + timedelta(seconds=seconds)
    progress.say(done, counts, f"{why}: waiting {seconds / 60:.0f} min, until {resume:%H:%M} IST")
    while (left := until - time.monotonic()) > 0:
        _sleep(min(60.0, left))
        if until - time.monotonic() > 1:
            progress.say(done, counts, f"waiting for archive.org until {resume:%H:%M} IST "
                                       f"({(until - time.monotonic()) / 60:.0f} min left)")
    return True


def give_back_tries(store: InfoStore) -> int:
    """A try used up by archive.org being busy is given back (runs before the waiting existed)."""
    given = 0
    for ar in store.rows["archiveinfos"].values():
        if ar.get("status") == "failed" and SLOWDOWN_RE.search(ar.get("error") or ""):
            ar.update(attempts=max(0, ar.get("attempts", 0) - 1), next_attempt_after_utc=None, error="")
            store.put("archiveinfos", ar)
            given += 1
    return given


def _modify(identifier: str, patch: dict, keys) -> tuple[bool, str]:
    import internetarchive as ia
    r = ia.modify_metadata(identifier, patch, access_key=keys[0], secret_key=keys[1])
    return r.status_code == 200 or "no changes" in r.text.lower(), r.text[:200]


REJECTED_RE = re.compile(r"Uploaded content is unacceptable", re.I)
BAD = ("empty", "corrupt")


def settle_old_rows(store: InfoStore) -> Counter:
    """Rows from before the rules of December 8, 2026: a GR archive.org rejected becomes ``rejected``; a GR whose only
    PDF is empty or corrupt becomes ``skipped`` (neither is tried again)."""
    counts: Counter = Counter()
    for key, ar in store.rows["archiveinfos"].items():
        if ar.get("status") == "failed" and REJECTED_RE.search(ar.get("error") or ""):
            ar.update(status="rejected", next_attempt_after_utc=None)
            store.put("archiveinfos", ar)
            counts["rejected by archive.org: no more tries"] += 1
        elif ar.get("status") in ("not_attempted", "failed") and \
                (store.get("downloadinfos", key) or {}).get("pdf_check") in BAD:
            ar.update(status="skipped", error=f"the PDF is {store.get('downloadinfos', key)['pdf_check']}: "
                                              "archive.org takes no empty or corrupt PDF", next_attempt_after_utc=None)
            store.put("archiveinfos", ar)
            counts["empty or corrupt: skipped"] += 1
    return counts


def select(store: InfoStore, limit: int, since: str = "", until: str = "", now: str | None = None) -> list[str]:
    """GRs to upload (newest first): no item yet, or an item holding a bad file whose good PDF has come. Never one
    ``rejected`` (archive.org refused its file) or ``skipped`` (its PDF is empty or corrupt)."""
    now = now or now_utc()
    chosen = []
    for key, url in store.rows["urlinfos"].items():
        gr_date = url.get("record_date") or ""
        if gr_date < since or (until and gr_date >= until):
            continue
        if url.get("department_code") == UNKNOWN:  # its department not known yet: not to archive.org
            continue
        ar, dl = store.get("archiveinfos", key), store.get("downloadinfos", key)
        if ar["status"] == "rejected" or dl.get("pdf_check") in BAD:  # skipped: goes once a good PDF has come
            continue
        replace = ar["status"] == "success" and ar.get("pdf_check") in BAD and dl.get("pdf_check") == "valid"
        if ar["status"] == "success" and not replace:
            continue
        if ar.get("attempts", 0) >= limit or (ar.get("next_attempt_after_utc") or "") > now:
            continue
        chosen.append(key)
    chosen.sort(key=lambda k: (store.get("urlinfos", k)["record_date"], k), reverse=True)
    return chosen


def run(infos_root: Path, pdfs_root: Path, lfs_root: Path, settings, since: str = "", until: str = "",
        max_records: int = 0, budget_seconds: float = 0, max_attempts: int = 0, dry_run: bool = False,
        add_wayback: bool = False, list_missing: bool = False, local_only: bool = False,
        config_dir: Path = Path("import/config")) -> Counter:
    if not settings.archive_enabled:
        print("push_archive: archive.enabled is false in settings.yml: nothing done", flush=True)
        return Counter(disabled=1)
    store = InfoStore(infos_root).load(kinds=("urlinfos", "downloadinfos", "hfinfos", "waybackinfos", "archiveinfos"))
    counts: Counter = Counter()
    deadline = time.monotonic() + budget_seconds if budget_seconds else None
    spent = lambda: deadline is not None and time.monotonic() > deadline  # noqa: E731
    if add_wayback:
        return _add_wayback(store, since, until, max_records, dry_run, spent, counts)

    given = 0 if dry_run else give_back_tries(store)
    if given:
        counts["tries given back (archive.org was busy, not the GR)"] = given
        store.save()
    if not dry_run:
        settled = settle_old_rows(store)
        if settled:
            counts.update(settled)
            store.save()
    stale = [k for k, a in store.rows["archiveinfos"].items() if a.get("status") == "success" and a.get("metadata_stale")]
    counts["items whose details to write again (department moved)"] = len(stale)
    if stale and not dry_run:
        _refresh_stale(store, stale, settings, config_dir, counts)
    keys = select(store, settings.attempts("archive", max_attempts), since, until)
    ready, from_zip, missing = [], [], []
    for key in keys:
        path, which = file_for(key, store.get("urlinfos", key), store, pdfs_root, lfs_root)
        (missing if not path else from_zip if which.startswith("zip:") else ready).append(key)
    # The PDFs downloaded here go first (newest first), then those taken from HuggingFace zips.
    zip_count = len(from_zip)
    ready += [] if local_only else from_zip
    if list_missing:
        zips = sorted({store.get("hfinfos", k)["path"] for k in missing if on_hf(store.get("hfinfos", k))
                       and store.get("downloadinfos", k).get("pdf_check") in (None, "", "valid")})
        print("\n".join(zips))
        return Counter(zips=len(zips))
    if max_records:
        ready = ready[:max_records]
    counts.update(selected=len(keys), **{"file here": len(keys) - zip_count - len(missing),
                                         "file in an HF zip in LFS/": zip_count,
                                         "file not to hand (not yet downloaded, or its zip not in LFS/)": len(missing)})
    print(f"archive: {len(ready)} GRs to upload or replace: {len(keys) - zip_count - len(missing)} downloaded here "
          f"first, then {0 if local_only else zip_count} from HF zips{' (skipped: --local-only)' if local_only else ''}; "
          f"{len(missing)} whose file is not to hand", flush=True)
    if dry_run or not ready:
        return counts
    keys_ia = ia_keys()
    names_en = {code: entry.get("name_en", "") for code, entry in Depts(config_dir).entries.items()}
    progress = Progress("archive", len(ready), ("uploaded", "replaced", "there already", "failed"))
    try:
        _upload_all(ready, store, pdfs_root, lfs_root, settings, keys_ia, names_en, counts, progress, spent, deadline)
    finally:  # Ctrl-C too: what went up is recorded
        counts["files written"] = store.save()
    progress.say(sum(counts[k] for k in ("uploaded", "replaced", "there already", "failed")), counts, "done")
    return counts


def _upload_all(ready, store, pdfs_root, lfs_root, settings, keys_ia, names_en, counts, progress, spent,
                deadline=None) -> None:
    failures_in_a_row = 0
    for done, key in enumerate(ready, 1):
        if spent():
            counts["left for the next run (budget spent)"] = len(ready) - done + 1
            progress.say(done - 1, counts, f"budget spent: {len(ready) - done + 1} GRs left for the next run")
            return
        url, dl, wb = store.get("urlinfos", key), store.get("downloadinfos", key) or {}, store.get("waybackinfos", key) or {}
        ar = store.get("archiveinfos", key)
        replacing = ar["status"] == "success"
        identifier = identifier_for(url, ar)
        path, which = file_for(key, url, store, pdfs_root, lfs_root)
        while True:  # the same GR again after a wait; a wait is not a try
            ts = now_utc()
            ar["attempts"] = ar.get("attempts", 0) + 1
            there = None
            try:
                metadata = build_metadata(url, dl, wb, identifier, settings.archive_collection,
                                          names_en.get(url.get("department_code"), ""))
                there = None if replacing else _existing_files(identifier, keys_ia)
                if there is not None and f"{key}.pdf" in there:
                    # up already (a run stopped before it saved): its details written again, not uploaded twice
                    _refresh(identifier, metadata, keys_ia)
                elif which.startswith("zip:"):
                    with zipfile.ZipFile(path) as archive, tempfile.TemporaryDirectory() as tmp:
                        member = Path(tmp) / f"{key}.pdf"
                        member.write_bytes(archive.read(which[4:]))
                        _upload(identifier, f"{key}.pdf", member, metadata, keys_ia)
                else:
                    _upload(identifier, f"{key}.pdf", path, metadata, keys_ia)
                ar.update(status="success", error="", identifier=identifier,
                          url=f"https://archive.org/details/{identifier}", sha1=dl.get("sha1"),
                          pdf_check=dl.get("pdf_check") or "valid", next_attempt_after_utc=None,
                          wayback_url_added=bool(metadata.get("wayback_url")), updated_at_utc=ts,
                          **({"pdf_replaced_at_utc": ts} if replacing else {"uploaded_at_utc": ts}))
                outcome = "replaced" if replacing else "there already" if there and f"{key}.pdf" in there else "uploaded"
                counts[outcome] += 1
                failures_in_a_row = 0
            except Exception as exc:  # one GR never stops the run
                wait = slowdown_seconds(exc, settings)
                if wait:
                    ar["attempts"] -= 1
                    counts["waits (archive.org asked us to slow down)"] += 1
                    if _wait(wait, f"{key}: archive.org asked us to slow down", progress, done - 1, counts, deadline):
                        continue
                    counts["left for the next run (archive.org busy)"] = len(ready) - done + 1
                    return
                if REJECTED_RE.search(str(exc)):  # archive.org refuses the file itself: final, no more tries
                    ar.update(status="success" if replacing else "rejected", error=str(exc)[:300], updated_at_utc=ts,
                              next_attempt_after_utc=None)
                    counts["rejected by archive.org (final)"] += 1
                    outcome = "REJECTED"
                    break
                ar.update(status="success" if replacing else "failed", error=str(exc)[:300], updated_at_utc=ts,
                          next_attempt_after_utc=next_day_utc())
                counts["failed"] += 1
                failures_in_a_row += 1
                outcome = "FAILED"
            break
        store.put("archiveinfos", ar)
        store.save()  # after every GR: a stopped run never loses what went up
        source = {"here": "from import/pdfs", "invalid": "invalid file"}.get(which, "from the HF zip")
        progress.say(done, counts, f"{key} {outcome} ({source}){' ' + ar['error'] if outcome in ('FAILED', 'REJECTED') else ''}")
        if failures_in_a_row >= settings.circuit_breaker:
            counts["stopped: the service failed in a row"] += 1
            progress.say(done, counts, f"STOPPED: {failures_in_a_row} failures in a row")
            return


def _refresh_stale(store: InfoStore, keys: list[str], settings, config_dir: Path, counts: Counter) -> None:
    """Items whose GR moved department (``refile_by_code``): their details written again, the file left."""
    keys_ia = ia_keys()
    names_en = {code: entry.get("name_en", "") for code, entry in Depts(config_dir).entries.items()}
    for key in keys:
        ar, url = store.get("archiveinfos", key), store.get("urlinfos", key)
        metadata = build_metadata(url, store.get("downloadinfos", key) or {}, store.get("waybackinfos", key) or {},
                                  ar["identifier"], settings.archive_collection, names_en.get(url["department_code"], ""))
        try:
            _refresh(ar["identifier"], metadata, keys_ia)
            ar.pop("metadata_stale", None)
            ar.update(metadata_updated_at_utc=now_utc(), updated_at_utc=now_utc())
            counts["details written again"] += 1
            print(f"archive: {ar['identifier']}: details written again ({url['department_code']})", flush=True)
        except Exception as exc:
            counts["details not written (tried again next run)"] += 1
            print(f"archive: {ar['identifier']}: details not written: {str(exc)[:120]}", flush=True)
        store.put("archiveinfos", ar)
    store.save()


def _add_wayback(store: InfoStore, since: str, until: str, max_records: int, dry_run: bool, spent, counts) -> Counter:
    from concurrent.futures import ThreadPoolExecutor, as_completed

    todo = []
    for key, url in store.rows["urlinfos"].items():
        gr_date = url.get("record_date") or ""
        if gr_date < since or (until and gr_date >= until):
            continue
        ar, wb = store.get("archiveinfos", key) or {}, store.get("waybackinfos", key) or {}
        if ar.get("status") == "success" and ar.get("identifier") and wb.get("status") == "success" and wb.get("url") \
                and not ar.get("wayback_url_added"):
            todo.append(key)
    todo.sort(key=lambda k: (store.get("urlinfos", k)["record_date"], k), reverse=True)
    if max_records:
        todo = todo[:max_records]
    counts["items to get their Wayback URL"] = len(todo)
    print(f"archive --add-wayback: {len(todo)} items", flush=True)
    if dry_run or not todo:
        return counts
    keys_ia = ia_keys()
    progress = Progress("archive --add-wayback", len(todo), ("Wayback URL added", "failed"))
    with ThreadPoolExecutor(max_workers=METADATA_WORKERS) as pool:
        futures = {pool.submit(_modify, store.get("archiveinfos", k)["identifier"],
                               {"wayback_url": store.get("waybackinfos", k)["url"]}, keys_ia): k for k in todo}
        for done, future in enumerate(as_completed(futures), 1):
            key = futures[future]
            ar = store.get("archiveinfos", key)
            try:
                ok, text = future.result()
            except Exception as exc:
                ok, text = False, str(exc)[:200]
            if ok:
                ar.update(wayback_url_added=True, metadata_updated_at_utc=now_utc(), updated_at_utc=now_utc())
                counts["Wayback URL added"] += 1
            else:
                ar["error"] = f"adding the Wayback URL: {text}"
                counts["failed"] += 1
            store.put("archiveinfos", ar)
            progress.say(done, counts, f"{ar['identifier']}: {'added' if ok else 'FAILED ' + text}")
            if done % 25 == 0:
                store.save()
            if spent():
                for f in futures:
                    f.cancel()
                counts["left for the next run (budget spent)"] = len(todo) - done
                progress.say(done, counts, f"budget spent: {len(todo) - done} left for the next run")
                break
    counts["files written"] = store.save()
    progress.say(counts["Wayback URL added"] + counts["failed"], counts, "done")
    return counts
