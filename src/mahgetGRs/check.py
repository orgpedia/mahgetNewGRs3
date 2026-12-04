"""``make check``: the infos against each other, and the counts a person reviews (SPEC.md §7.4).

Offline checks: every GR has a line in every kind, in one department and year; statuses are known ones; the
department is a known code; a PDF marked downloaded is here. The report counts, by department and by month of
GR date from ``--since``, the GRs listed and where each one's PDF is. The checks against HuggingFace, archive.org
and the Wayback Machine come with the programs that talk to them.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path

from mahgetGRs.lib.depts import Depts
import re

from mahgetGRs.lib.infos import KINDS, STATUS_KINDS, STATUSES, UNKNOWN, InfoStore, is_record_key, partition_month
from mahgetGRs.onetime.import_mah2024 import pdf_path

PDF_NAME_RE = re.compile(r"^\d+(\.invalid)?\.pdf$")
COLUMNS = ("listed", "on_hf", "here", "missing", "on_archive", "on_wayback")


def _cell(row: Counter, column: str) -> str:
    """A count, and after the first column its share of the GRs listed: `1234 (56.7%)`."""
    value = row[column]
    if column == "listed" or not row["listed"]:
        return str(value)
    return f"{value} ({100 * value / row['listed']:.1f}%)"


def where_is_pdf(store: InfoStore, key: str, pdfs_root: Path) -> str:
    """'on_hf', 'here', or 'missing' (with where it can be fetched from)."""
    if store.get("hfinfos", key)["status"] == "success":
        return "on_hf"
    url = store.get("urlinfos", key)
    if store.get("downloadinfos", key)["status"] == "success" and \
            pdf_path(pdfs_root, url["department_code"], url["gr_date"], key).exists():
        return "here"
    return "missing"


def run(infos_root: Path, pdfs_root: Path, depts: Depts, since: str) -> tuple[list[str], str]:
    store = InfoStore(infos_root).load(strict=False)
    problems: list[str] = []
    keys = store.keys()

    for kind in KINDS:
        absent = [k for k in keys if store.get(kind, k) is None]
        if absent:
            problems.append(f"{len(absent)} GRs without a line in {kind} (e.g. {absent[0]})")
    for kind in STATUS_KINDS:
        bad = Counter(r.get("status") for r in store.rows[kind].values() if r.get("status") not in STATUSES)
        if bad:
            problems.append(f"{kind}: unknown statuses {dict(bad)}")
    unknown_codes = Counter(store.where[k][0] for k in keys if store.where[k][0] not in depts.entries)
    if unknown_codes:
        problems.append(f"GRs under no known department: {dict(unknown_codes)}")
    not_digits = [k for k in keys if not is_record_key(k)]
    if not_digits:
        problems.append(f"{len(not_digits)} record_keys not all digits (e.g. {not_digits[0]})")
    misnamed = [p for p in pdfs_root.rglob("*") if p.is_file() and not PDF_NAME_RE.match(p.name)]
    if misnamed:
        problems.append(f"{len(misnamed)} files in {pdfs_root} not named <record_key>.pdf (e.g. {misnamed[0].name})")
    lost = [k for k in keys if store.get("downloadinfos", k)["status"] == "success"
            and store.get("hfinfos", k)["status"] != "success"
            and where_is_pdf(store, k, pdfs_root) == "missing"]
    if lost:
        problems.append(f"{len(lost)} GRs marked downloaded, not on HuggingFace, PDF not here (e.g. {lost[0]})")

    by_dept: dict[str, Counter] = defaultdict(Counter)
    by_month: dict[str, Counter] = defaultdict(Counter)
    missing_sources: Counter = Counter()
    for key in keys:
        url = store.get("urlinfos", key)
        if (url.get("gr_date") or "") < since:
            continue
        place = where_is_pdf(store, key, pdfs_root)
        row = Counter(listed=1, **{place: 1})
        if store.get("archiveinfos", key)["status"] == "success":
            row["on_archive"] = 1
        if store.get("waybackinfos", key)["status"] == "success":
            row["on_wayback"] = 1
        by_dept[store.where[key][0]].update(row)
        by_month[partition_month(url["gr_date"])].update(row)
        if place == "missing":
            missing_sources["on archive.org" if row["on_archive"] else "on Wayback only" if row["on_wayback"] else "on neither"] += 1

    lines = [f"# Check: GRs dated from {since}", ""]
    lines += ["## Problems", ""] + ([f"* {p}" for p in problems] or ["None."]) + [""]
    total = Counter()
    for c in by_dept.values():
        total.update(c)
    lines += ["## Where the PDFs are", "",
              f"{total['listed']} GRs: {total['on_hf']} on HuggingFace, {total['here']} downloaded here, "
              f"{total['missing']} missing, to download from the GR site (copies exist elsewhere: "
              f"{', '.join(f'{s} {n}' for s, n in missing_sources.most_common()) or 'none'}).", ""]
    for title, table in (("By department", by_dept), ("By month", by_month)):
        lines += [f"## {title}", "", "| | " + " | ".join(COLUMNS) + " |", "|---|" + "---:|" * len(COLUMNS)]
        for name in sorted(table):
            lines.append(f"| {name} | " + " | ".join(_cell(table[name], c) for c in COLUMNS) + " |")
        lines.append(f"| **all** | " + " | ".join(f"**{_cell(total, c)}**" for c in COLUMNS) + " |")
        lines.append("")
    return problems, "\n".join(lines)
