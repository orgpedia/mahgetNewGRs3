"""Which titles, in which language, a folder of saved listing pages holds (``make scan_titles FOLDER=...``).

Reads every ``*.html`` listing page under the folder with ``parse.py`` (and ``GRs_log.json`` files, a scraper's
rows), tells each title's language by its letters (Devanagari: ``mr``; Latin: ``en``), matches each GR to the infos
by record_key, and writes:
* ``logs/titles-<folder name>.jsonl``: a line a GR and language (record_key, unique_code, lang, title, department as
  listed, and where it was found);
* a summary: pages, rows, GRs by language, how many are in the infos, by department as filed in the infos.
"""

from __future__ import annotations

import json
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from mahgetgrs_import.lib.infos import InfoStore, make_record_key, parse_gr_date
from mahgetgrs_import.parse import parse_page

PAGE_URL = "https://gr.maharashtra.gov.in/1145/Government-Resolutions"


def language(text: str) -> str:
    """'mr' if most letters are Devanagari, 'en' if most are Latin, '' if neither."""
    counts = Counter()
    for ch in text:
        if ch.isalpha():
            name = unicodedata.name(ch, "")
            counts["mr" if name.startswith("DEVANAGARI") else "en" if name.startswith("LATIN") else "other"] += 1
    if not counts:
        return ""
    best, _ = counts.most_common(1)[0]
    return best if best in ("mr", "en") else ""


def _rows(folder: Path):
    for path in sorted(folder.rglob("*.html")):
        try:
            page = parse_page(path.read_text(encoding="utf-8", errors="replace"), PAGE_URL)
        except Exception:  # a page that does not parse is counted, not fatal
            yield path, None
            continue
        for row in page.rows:
            yield path, (row.unique_code, row.source_url, row.gr_date, row.title, row.department_listed)
    for path in sorted(folder.rglob("GRs_log.json")):
        for item in json.loads(path.read_text(encoding="utf-8")):
            yield path, (item.get("Unique Code", ""), item.get("Download", ""), parse_gr_date(item.get("G.R. Date")),
                         item.get("Title", ""), item.get("Department Name", ""))


def run(folder: Path, infos_root: Path, out_dir: Path = Path("import/logs")) -> dict:
    store = InfoStore(infos_root).load(kinds=("urlinfos",))
    found: dict[tuple[str, str], dict] = {}
    counts: Counter = Counter()
    pages_by_lang: Counter = Counter()
    seen_pages: set[Path] = set()
    for path, row in _rows(folder):
        if path.suffix == ".html" and path not in seen_pages:
            seen_pages.add(path)
            counts["pages"] += 1
        if row is None:
            counts["pages not read"] += 1
            continue
        code, url, gr_date, title, dept = row
        counts["rows"] += 1
        key = make_record_key(code, url, gr_date)
        lang = language(title)
        if not key or not lang:
            counts["rows without a code or a readable title"] += 1
            continue
        if path.suffix == ".html":
            pages_by_lang[(path, language(dept) or lang)] = 1
        found.setdefault((key, lang), {"record_key": key, "unique_code": code, "lang": lang, "title": title,
                                       "department_listed": dept, "gr_date": gr_date,
                                       "found_in": str(path.relative_to(folder))})
    by_lang = Counter(lang for _, lang in found)
    in_infos = Counter(lang for key, lang in found if store.get("urlinfos", key))
    by_dept: dict[str, Counter] = defaultdict(Counter)
    for key, lang in found:
        if store.get("urlinfos", key):
            by_dept[store.where[key][0]][lang] += 1
    both = {key for key, lang in found if lang == "mr"} & {key for key, lang in found if lang == "en"}
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"titles-{folder.name}.jsonl"
    with out.open("w", encoding="utf-8") as handle:
        for item in sorted(found.values(), key=lambda r: (r["record_key"], r["lang"])):
            handle.write(json.dumps(item, ensure_ascii=False) + "\n")
    page_langs = Counter(lang for (_, lang) in pages_by_lang)
    return {"folder": str(folder), **counts, "pages by language of their department names": dict(page_langs),
            "GRs with a title, by language": dict(by_lang), "of them in the infos": dict(in_infos),
            "GRs with both an English and a Marathi title": len(both),
            "by department (in the infos)": {d: dict(c) for d, c in sorted(by_dept.items())}, "written": str(out)}
