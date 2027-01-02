"""The six kinds of info (SPEC.md §6; import.md 1.2 §I3), kept as the dataset keeps them.

A file per department, kind and year: ``<root>/<dept>/<kind>/<YYYY>.jsonl``, one line a GR, joined by
``record_key``, the year of its urlinfo's ``record_date``. A GR has a line in a kind once that kind's program has
done something with it: no line means ``not_attempted``, and ``get`` gives such a row (written only if ``put``).
Each kind has one writer, so no program merges another's lines.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Container, Iterable, Iterator

KINDS = ("urlinfos", "downloadinfos", "pdfinfos", "hfinfos", "waybackinfos", "archiveinfos")
STATUS_KINDS = tuple(kind for kind in KINDS if kind != "urlinfos")
STATUSES = ("not_attempted", "pending", "success", "failed",
            "packed",     # hfinfos: in a month zip in LFS/, not pushed yet (make hf_zip)
            "to_remove",  # hfinfos: on HuggingFace but empty or corrupt there; counts as not on HuggingFace
            "rejected",   # archiveinfos: archive.org refused the file; not tried again
            "skipped")    # archiveinfos: the PDF is empty or corrupt; archive.org takes none
UNKNOWN = "unknown"

LONG_DIGITS_RE = re.compile(r"\d{16,22}")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
RECORD_KEY_RE = re.compile(r"^\d+$")


def folder_of(url: dict) -> str:
    """The folder a GR's infos, PDF and zip are in: its ``filed_under`` (settings.yml ``year_folders``), else its
    department's. ``department_code`` is always its department."""
    return url.get("filed_under") or url["department_code"]


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def record_key_from(code: str | None, url: str | None = None) -> str:
    """The GR's key: the 16 to 22 digits of its unique code, else of its PDF's URL ('' if neither has them)."""
    for text in (code or "", url or ""):
        match = LONG_DIGITS_RE.search(text)
        if match:
            return match.group(0)
    return ""


def is_record_key(key: str | None) -> bool:
    """A record_key is digits only (SPEC.md §5.2): the PDF is always ``<record_key>.pdf``."""
    return bool(key and RECORD_KEY_RE.match(key))


def make_record_key(code: str | None, url: str | None = None, gr_date: str | None = None) -> str:
    """The GR's record_key, digits only (SPEC.md §5.2).

    The 16 to 22 digits of its unique code, else of its PDF's URL; else the code itself when it is all digits (a few
    old GRs have 8 or 15, ``19690821``); else, for the few codes that are not digits at all (``rkvy``,
    ``GR_19.11``), 18 digits made from them: the GR date's ``YYYYMMDD`` and 10 digits of the code's SHA-1, so the
    same code always gives the same key.
    """
    found = record_key_from(code, url)
    if found:
        return found
    code = (code or "").strip()
    if not code:
        return ""
    if RECORD_KEY_RE.match(code):
        return code
    date = (gr_date or "").replace("-", "")
    date = date if len(date) == 8 and date.isdigit() else "00000000"
    return date + f"{int(hashlib.sha1(code.encode('utf-8')).hexdigest(), 16) % 10**10:010d}"


def known_key(key: str, known: Container[str]) -> str:
    """The key of a GR we hold, for the longer code the GR site shows since December 24, 2026 (SPEC.md §5.2): for many
    GRs before 2014 it adds 4 or 5 digits to the code we hold (``20110520105852001`` is now
    ``2011052010585200119438``). A key of more than 18 digits that we do not hold is the GR we hold under its longest
    first digits (15 or more); any other key is itself. 18 digits and fewer are never matched this way: a new GR's
    code is 18 digits, and the first 15 to 17 of it are never an older GR's (the first 14 are its upload time)."""
    if len(key) <= 18 or key in known:
        return key
    for n in range(len(key) - 1, 14, -1):
        if key[:n] in known:
            return key[:n]
    return key


def on_hf(hf: dict | None) -> bool:
    """On HuggingFace and staying there: hfinfo ``success`` (``to_remove``, empty or corrupt there, is not)."""
    return bool(hf) and hf.get("status") == "success" and not hf.get("to_remove")


def parse_gr_date(text: str | None) -> str:
    """'29-09-2026', '29/09/2026' or '2026-09-29' → '2026-09-29'; anything else → ''."""
    text = (text or "").strip().rstrip(".")
    for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    return ""


def partition_year(record_date: str | None) -> str:
    """The year file of a GR, from its record_date (import.md §I4); no date: unknown."""
    return record_date[:4] if record_date and ISO_DATE_RE.match(record_date) else UNKNOWN


def partition_month(record_date: str | None) -> str:
    """The month folder (and zip) of a GR's PDF, from its record_date; no date: unknown."""
    return record_date[:7] if record_date and ISO_DATE_RE.match(record_date) else UNKNOWN


def new_status_row(record_key: str, status: str = "not_attempted", updated_at_utc: str | None = None) -> dict:
    """The fields every kind but urlinfos has (SPEC.md §6)."""
    return {
        "record_key": record_key,
        "status": status,
        "attempts": 0,
        "error": "",
        "next_attempt_after_utc": None,
        "updated_at_utc": updated_at_utc or now_utc(),
    }


class InfoError(Exception):
    pass


class InfoStore:
    """The infos under one root, read by kind, department and year, written back atomically.

    ``put`` marks a file to write; ``save`` writes only those files. A file written that was not read first is
    read and merged before it is written, so a partial load never drops lines. Each kind has one writer
    (import.md 1.2 §I3), so a file is never changed by another program between this one's read and its write.
    """

    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.rows: dict[str, dict[str, dict]] = {kind: {} for kind in KINDS}
        self.where: dict[str, tuple[str, str]] = {}
        self._loaded: set[tuple[str, str, str]] = set()
        self._dirty: set[tuple[str, str, str]] = set()
        self._seen: dict[tuple[str, str, str], tuple[int, int]] = {}  # a file read: its (mtime_ns, size) then

    # -- paths
    def path(self, dept: str, kind: str, year: str) -> Path:
        return self.root / dept / kind / f"{year}.jsonl"

    def files(self, kinds: Iterable[str] = KINDS) -> Iterator[tuple[str, str, str, Path]]:
        for kind in kinds:
            for path in sorted(self.root.glob(f"*/{kind}/*.jsonl")):
                yield path.parent.parent.name, kind, path.stem, path

    def exists(self) -> bool:
        return any(True for _ in self.files())

    # -- reading
    def load(self, kinds: Iterable[str] = KINDS, depts: set[str] | None = None, years: set[str] | None = None,
             strict: bool = True) -> "InfoStore":
        for dept, kind, year, path in self.files(kinds):
            if (depts and dept not in depts) or (years and year not in years):
                continue
            for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if not line.strip():
                    continue
                row = json.loads(line)
                key = row.get("record_key")
                if not key:
                    raise InfoError(f"{path}:{line_no}: no record_key")
                if strict and not is_record_key(key):
                    raise InfoError(f"{path}:{line_no}: record_key {key!r} is not all digits")
                if key in self.rows[kind]:
                    raise InfoError(f"{path}:{line_no}: {key} twice in {kind}")
                self.rows[kind][key] = row
                where = self.where.setdefault(key, (dept, year))
                if where != (dept, year):
                    raise InfoError(f"{path}:{line_no}: {key} in {where} and {(dept, year)}")
            self._loaded.add((dept, kind, year))
            self._seen[(dept, kind, year)] = _stamp(path)
        return self

    def get(self, kind: str, key: str) -> dict | None:
        """The GR's line in a kind. A GR with no line in a kind other than urlinfos gets a fresh ``not_attempted``
        row, written only if ``put``; a key this store does not know gets None."""
        row = self.rows[kind].get(key)
        if row is None and kind != "urlinfos" and key in self.where:
            row = new_status_row(key)
            if kind == "pdfinfos":
                row.pop("attempts"), row.pop("next_attempt_after_utc")
        return row

    def has(self, kind: str, key: str) -> bool:
        """Whether the GR has a line of its own in a kind."""
        return key in self.rows[kind]

    def keys(self) -> list[str]:
        return list(self.where)

    # -- writing
    def put(self, kind: str, row: dict, dept: str | None = None, year: str | None = None) -> None:
        key = row["record_key"]
        if not is_record_key(key):
            raise InfoError(f"record_key {key!r} is not all digits")
        if key in self.where:
            if dept is not None and (dept, year) != self.where[key]:
                raise InfoError(f"{key}: in {self.where[key]}, not {(dept, year)}")
            dept, year = self.where[key]
        elif dept is None or year is None:
            raise InfoError(f"{key}: a new record needs its department and year")
        else:
            self.where[key] = (dept, year)
        self.rows[kind][key] = row
        self._dirty.add((dept, kind, year))

    def rename(self, old: str, new: str) -> None:
        """Give a GR a new record_key in every kind, in the same department and year."""
        if not is_record_key(new):
            raise InfoError(f"record_key {new!r} is not all digits")
        if new in self.where:
            raise InfoError(f"{new} is already a record_key")
        dept, year = self.where.pop(old)
        self.where[new] = (dept, year)
        for kind in KINDS:
            row = self.rows[kind].pop(old, None)
            if row is not None:
                row["record_key"] = new
                self.rows[kind][new] = row
                self._dirty.add((dept, kind, year))

    def move(self, key: str, dept: str) -> None:
        """File a GR under another department (same year) in every kind."""
        old_dept, year = self.where[key]
        if old_dept == dept:
            return
        self.where[key] = (dept, year)
        for kind in KINDS:
            if key in self.rows[kind]:
                self._dirty.add((old_dept, kind, year))
                self._dirty.add((dept, kind, year))

    def save(self) -> int:
        """Write every file changed since the last save; returns how many files were written."""
        by_file: dict[tuple[str, str, str], list[dict]] = {part: [] for part in self._dirty}
        dirty_kinds = {kind for _, kind, _ in self._dirty}
        for kind in dirty_kinds:
            for key, row in self.rows[kind].items():
                dept, year = self.where[key]
                part = (dept, kind, year)
                if part in by_file:
                    by_file[part].append(row)
        for (dept, kind, year), rows in by_file.items():
            path = self.path(dept, kind, year)
            if path.exists() and (dept, kind, year) not in self._loaded:
                ours = {row["record_key"] for row in rows}
                for line in path.read_text(encoding="utf-8").splitlines():
                    if line.strip():
                        old = json.loads(line)
                        if old["record_key"] not in ours:
                            rows.append(old)
            rows.sort(key=lambda row: row["record_key"])
            if not rows:  # every GR moved out of it
                if path.exists():
                    path.unlink()
                self._loaded.add((dept, kind, year))
                continue
            _write_jsonl_atomic(path, rows)
            self._loaded.add((dept, kind, year))
            self._seen[(dept, kind, year)] = _stamp(path)
        written = len(by_file)
        self._dirty.clear()
        return written


def _stamp(path: Path) -> tuple[int, int]:
    st = path.stat()
    return st.st_mtime_ns, st.st_size


def _write_jsonl_atomic(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
