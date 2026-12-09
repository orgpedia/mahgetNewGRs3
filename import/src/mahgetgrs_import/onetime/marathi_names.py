"""``make marathi_names``, once: the portal's department names added to ``names_listed`` (SPEC.md §5.2).

Its Marathi names (stage 2's crawl) and, with an English page, its English names with their notes, "(Till
23-June-2026)" and "(From 24-June-2026)" (the two-language crawls of December 2026).

Taken from the department list of a listing page saved in Marathi (``import/crawl/<run>/page-NNNN.html``): its
option values are the departments' ``form_option``, so each Marathi name goes to the department it belongs to, never
guessed. The files are edited line by line, their comments kept.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

from mahgetgrs_import.lib.depts import DEPTS_FILES, Depts, normalize_name

SELECT_RE = re.compile(r'id="SitePH_ddlDepartmentType".*?</select>', re.S)
OPTION_RE = re.compile(r'<option[^>]*value="([^"]+)"[^>]*>([^<]*)</option>')
DEVANAGARI = re.compile(r"[ऀ-ॿ]")

# Marketing and Textiles: options 36 (Textiles) and 56 (Marketing) as the Marathi list has them; the English list's
# labels for these two are swapped, and their English names are on both departments (depts-new.yml).


def marathi_options(page: Path, lang: str = "mr") -> dict[str, str]:
    """option value -> name, from a listing page saved in that language."""
    select = SELECT_RE.search(page.read_text(encoding="utf-8"))
    if not select:
        raise SystemExit(f"{page}: no department list")
    options = {value: normalize_name(text) for value, text in OPTION_RE.findall(select.group(0))}
    in_marathi = any(DEVANAGARI.search(name) for name in options.values())
    if in_marathi != (lang == "mr"):
        raise SystemExit(f"{page}: its department list is not in {'Marathi' if lang == 'mr' else 'English'}")
    return options


def newest_marathi_page(crawl_root: Path) -> Path:
    for page in sorted(crawl_root.glob("*/page-0001*.html"), reverse=True):
        select = SELECT_RE.search(page.read_text(encoding="utf-8"))
        if select and DEVANAGARI.search(select.group(0)):
            return page
    raise SystemExit(f"no listing page saved in Marathi under {crawl_root}")


def run(config_dir: Path, crawl_root: Path, page: Path | None = None, dry_run: bool = False,
        lang: str = "mr") -> Counter:
    if page is None and lang != "mr":
        raise SystemExit("marathi_names: an English page must be given (--page)")
    page = page or newest_marathi_page(crawl_root)
    print(f"marathi_names: the department list of {page}", flush=True)
    depts = Depts(config_dir)
    wanted: dict[str, str] = {}
    counts: Counter = Counter()
    for option, name in marathi_options(page, lang).items():
        code = depts.code_for_option(option)
        if not code:
            counts[f"option {option} on no department: {name}"] += 1
            continue
        wanted[code] = name
    for file_name in DEPTS_FILES:
        path = config_dir / file_name
        lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
        code, changed = None, False
        for i, line in enumerate(lines):
            top = re.match(r"^([A-Za-z0-9_]+):\s*$", line)
            if top:
                code = top.group(1)
                continue
            if code in wanted and line.startswith("  names_listed:"):
                names = json.loads(line.split(":", 1)[1].strip())
                if wanted[code] in names:
                    counts["there already"] += 1
                else:
                    names.append(wanted[code])
                    lines[i] = "  names_listed: " + json.dumps(names, ensure_ascii=False) + "\n"
                    counts["added"] += 1
                    changed = True
                    print(f"  {code}: {wanted[code]}", flush=True)
                wanted.pop(code)
        if changed and not dry_run:
            path.write_text("".join(lines), encoding="utf-8")
    for code in wanted:  # a department with no names_listed line
        counts[f"{code}: no names_listed line, add {wanted[code]!r} by hand"] += 1
    return counts
