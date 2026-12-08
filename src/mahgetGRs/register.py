"""``make register``: a crawl's rows into the infos (SPEC.md §5.2).

For each row of ``import/crawl/<run_id>/rows.jsonl``: the record_key (digits only, §5.2); the department from the
listed name (``names_listed`` in the depts files; a name on no department, or on two, goes to ``unknown`` and is
reported, never guessed); then
* a new GR: its urlinfo, and a line in every other kind (``not_attempted``), filed by department and GR date;
* a known GR: ``last_seen_crawl_date``, and the department added to ``listed_in`` if it is listed under another one
  now; it stays where it was first filed.

One code, two GRs (SPEC.md §5.2): the site lists a few codes under two departments, or twice in one department with
trailing dots added (``202303292145018217`` and ``202303292145018217.........``). Each such listing is a GR of its
own: the listing we had first (or, for a code new to us, the one with the latest GR date; then the smaller portal
option) keeps the plain key; another department's listing gets the key plus that department's two-digit portal
option (``form_option``, two digits), and another dot form in the same department the key plus ``00`` and its
number of dots (four digits: never equal to a department's suffix).
``suffix_of`` and ``key_suffix`` say so; ``unique_code`` keeps the site's code, dots and all. Keys already in the infos
never change. A suffixed key equal to any other key or code, now or later, stops the run: no collision, ever.

Each listing's language (a crawl with ``--langs en,mr`` has both) is kept: ``title_en``/``title_mr``,
``department_listed_en``/``_mr``, ``source_url_en``/``_mr`` (both titles are used to match the GR's text); the main
``title``, ``department_listed``, ``source_url`` are the English ones. English rows are taken first.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

import yaml

from mahgetGRs.lib.depts import Depts, normalize_name
from mahgetGRs.lib.infos import UNKNOWN, InfoStore, make_record_key, new_status_row, now_utc, partition_year

EXTRA = {
    "downloadinfos": dict(http_status=None, size=None, sha1=None, pdf_check=None, downloaded_at_utc=None),
    "hfinfos": dict(path=None, member=None, size=None, sha1=None, commit=None, pushed_at_utc=None, checked_at_utc=None),
    "waybackinfos": dict(url=None, archive_time=None, sha1=None, length=None, mimetype=None, status_code=None,
                         job_id=None, found_existing=None),
    "archiveinfos": dict(identifier=None, url=None, sha1=None, pdf_check=None, wayback_url_added=None,
                         uploaded_at_utc=None, metadata_updated_at_utc=None, pdf_replaced_at_utc=None,
                         found_existing=None),
}


def latest_run(crawl_root: Path) -> Path:
    runs = sorted(p for p in crawl_root.iterdir() if (p / "rows.jsonl").exists())
    if not runs:
        raise SystemExit(f"register: no crawl in {crawl_root}")
    return runs[-1]


LANG_NAMES = {"en": "English", "mr": "Marathi"}


def listing_language(row: dict) -> str:
    """The listing's language: its PDF link says it (``.../Government%20Resolutions/Marathi/...``)."""
    return "mr" if "/Marathi/" in (row.get("source_url") or "") else "en"


def add_language(url: dict, lang: str, title: str, listed: str, source_url: str) -> bool:
    """Keep a listing's title, department name and link under ``_en``/``_mr`` (both are used to match the GR's text),
    the latest listing's. The main ``title``, ``department_listed``, ``source_url`` are the English ones once there
    are English ones. True if anything changed."""
    new = {f"title_{lang}": title, f"department_listed_{lang}": listed, f"source_url_{lang}": source_url}
    if all(url.get(k) == v for k, v in new.items()) and (lang != "en" or url.get("title") == title):
        return False
    if lang == "mr" and not url.get("title_mr") and not url.get("title_en") and "/Marathi/" not in (url.get("source_url") or ""):
        # a record made from an English listing before the languages were kept apart
        url.update(title_en=url.get("title", ""), department_listed_en=url.get("department_listed", ""),
                   source_url_en=url.get("source_url", ""))
    url.update(new)
    if lang == "en":
        url.update(title=title, department_listed=listed, source_url=source_url)
    return True


class KeyCollision(SystemExit):
    pass


ZERO_WIDTH = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff"))


def tail_number(code: str | None) -> int:
    """A code's form, as a number: what follows its last digit (dots, an ellipsis, a hyphen; zero-width joiners left
    out). Its dots, plus 50 if anything else is there: ``…17`` 0, ``…17...`` 3, ``…17…`` 50, ``…17-`` 50."""
    tail = re.sub(r"^.*\d", "", (code or "").translate(ZERO_WIDTH)) if re.search(r"\d", code or "") else ""
    return tail.count(".") + (50 if tail.strip(".") else 0)


def load_name_codes(config_dir: Path) -> dict[str, str]:
    """config/name_codes.yml: the site's name-codes (no digits) and the record_keys we gave them."""
    path = Path(config_dir) / "name_codes.yml"
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return {normalize_name(str(code)): str(entry["record_key"]) for code, entry in data.items()}


def plain_key(row: dict, name_codes: dict[str, str]) -> str:
    """The row's record_key before any suffix: from the name-code table for a code without digits, else its digits."""
    code = row.get("unique_code") or ""
    if not re.search(r"\d", code):
        mapped = name_codes.get(normalize_name(code))
        if mapped:
            return mapped
    return make_record_key(code, row["source_url"], row["gr_date"])


def departments(rows: list[dict], depts: Depts, counts: Counter) -> list[str | None]:
    """Each row's department: its listed name (an ambiguous one settled by the code's digits); where a GR's English and
    Marathi rows (the same page and place in a two-language crawl) disagree, the Marathi one."""
    found = [depts.code_for(normalize_name(r["department_listed"]), r.get("unique_code")) for r in rows]
    same_gr = lambda r: (r.get("page"), r.get("position"), re.sub(r"\D", "", r.get("unique_code") or ""))  # noqa: E731
    marathi = {same_gr(r): d
               for r, d in zip(rows, found) if (r.get("lang") or listing_language(r)) == "mr" and d}
    for n, (r, d) in enumerate(zip(rows, found)):
        if (r.get("lang") or listing_language(r)) != "en":
            continue
        m = marathi.get(same_gr(r))
        if m and m != d:
            counts[f"English and Marathi rows disagree on the department: Marathi taken ({d} -> {m})"] += 1
            found[n] = m
    return found


def assign_keys(rows: list[dict], store: InfoStore, depts: Depts, dept: list[str | None] | None = None,
                name_codes: dict[str, str] | None = None) -> list[str]:
    """Each row's record key (module docstring): the plain key, or it with a numeric suffix."""
    name_codes = load_name_codes(depts.config_dir) if name_codes is None else name_codes
    dept = dept if dept is not None else departments(rows, depts, Counter())
    base = [plain_key(r, name_codes) for r in rows]
    forms: dict[str, dict[tuple[str, int], str]] = {}  # plain key -> (department, tail) -> latest GR date
    for r, b, d in zip(rows, base, dept):
        if b and d:
            f = forms.setdefault(b, {})
            key = (d, tail_number(r["unique_code"]))
            f[key] = max(f.get(key, ""), r.get("gr_date") or "")
    plain = set(b for b in base if b)
    chosen: dict[tuple[str, str, int], str] = {}
    for b, f in forms.items():
        known = store.get("urlinfos", b)
        if known is not None and known.get("suffix_of"):
            raise KeyCollision(f"register: the code {b} is the suffixed key of {known['suffix_of']}: stopping")
        if len(f) == 1 and known is None:
            continue
        if known is not None:
            home_dept = known["department_code"]
            home_tail = tail_number(known.get("unique_code"))
            same = [t for (d, t) in f if d == home_dept]
            if same and home_tail not in same:
                home_tail = min(same)
            homes = set(known.get("listed_in") or [home_dept])  # an old record's departments stay its own
        else:
            home_dept, home_tail = max(f, key=lambda dk: (f[dk], -int(depts.option_of(dk[0]))))
            homes = {home_dept}
        for (d, t) in f:
            if d in homes and (d != home_dept or t == home_tail):
                continue
            if d == home_dept:
                suffix = f"00{t:02d}"
            else:
                first = min(x for (dd, x) in f if dd == d)
                suffix = depts.option_of(d) + ("" if t == first else f"00{t:02d}")
            new = b + suffix
            had = store.get("urlinfos", new)
            if (had is not None and had.get("suffix_of") != b) or new in plain:
                raise KeyCollision(f"register: the suffixed key {new} (of {b}, {d}) is already a GR's: stopping")
            if new in chosen.values():
                raise KeyCollision(f"register: the suffixed key {new} given twice: stopping")
            chosen[(b, d, t)] = new
    return [chosen.get((b, d, tail_number(r["unique_code"])), b) if b and d else b
            for r, b, d in zip(rows, base, dept)]


def run(run_dir: Path, infos_root: Path, depts: Depts) -> Counter:
    run_name = run_dir.name
    crawl_date = run_name[:10]
    store = InfoStore(infos_root).load(kinds=("urlinfos",))
    rows = [json.loads(line) for line in (run_dir / "rows.jsonl").read_text(encoding="utf-8").splitlines() if line]
    rows.sort(key=lambda r: (r.get("lang") or listing_language(r)) != "en")  # English first; stable otherwise
    counts: Counter = Counter(rows=len(rows))
    keys_by_lang: dict[str, set[str]] = {"en": set(), "mr": set()}
    ts = now_utc()
    seen: set[tuple[str, str]] = set()
    counted: set[str] = set()
    name_codes = load_name_codes(depts.config_dir)
    row_depts = departments(rows, depts, counts)
    for row, key, dept in zip(rows, assign_keys(rows, store, depts, row_depts, name_codes), row_depts):
        if not key:
            counts["row without a code"] += 1
            continue
        lang = row.get("lang") or listing_language(row)
        if (key, lang) in seen:
            counts["the same GR twice in this crawl"] += 1
            continue
        seen.add((key, lang))
        keys_by_lang[lang].add(key)
        listed = normalize_name(row["department_listed"])
        if dept is None:
            candidates = depts.candidates(listed)
            counts[f"department not decided: {listed!r} ({' or '.join(candidates) or 'no department'})"] += 1
        url = store.get("urlinfos", key)
        if url is not None:
            if key not in counted:  # a GR known before this run, counted once whatever its languages
                counted.add(key)
                counts["known"] += 1
            changed = add_language(url, lang, row["title"], listed, row["source_url"])
            if changed:
                counts[f"{LANG_NAMES[lang]} title, department and link recorded or updated"] += 1
            if dept and dept not in url.get("listed_in", []):
                url.setdefault("listed_in", []).append(dept)
                counts["known, now listed under another department"] += 1
                changed = True
            site_date = row.get("gr_date") or ""
            if site_date and site_date != url.get("gr_date") and url.get("gr_date_site") != site_date:
                url["gr_date_site"] = site_date  # the site's date, where it differs from ours: ours is kept
                counts["known, the site's GR date differs (kept as gr_date_site)"] += 1
                changed = True
            elif site_date == url.get("gr_date") and "gr_date_site" in url:
                del url["gr_date_site"]
                changed = True
            if (url.get("last_seen_crawl_date") or "") < crawl_date:
                url["last_seen_crawl_date"] = crawl_date
                changed = True
            if changed:
                url["updated_at_utc"] = ts
                store.put("urlinfos", url)
            continue
        dept = dept or UNKNOWN
        year = partition_year(row["gr_date"])
        plain = plain_key(row, name_codes)
        url = {
            "record_key": key, "unique_code": row["unique_code"], "title": row["title"],
            "department_listed": listed, "department_code": dept, "listed_in": [dept],
            "gr_date": row["gr_date"], "source_url": row["source_url"],
            "first_seen_crawl_date": crawl_date, "last_seen_crawl_date": crawl_date, "first_seen_run": run_name,
            "created_at_utc": ts, "updated_at_utc": ts,
        }
        if key != plain:
            url.update(suffix_of=plain, key_suffix=key[len(plain):])
            counts["new, a second GR under a code (suffixed key)"] += 1
        add_language(url, lang, row["title"], listed, row["source_url"])
        store.put("urlinfos", url, dept, year)
        for kind, extra in EXTRA.items():
            line = new_status_row(key, "not_attempted", ts)
            line.update(extra)
            store.put(kind, line)
        store.put("pdfinfos", {"record_key": key, "status": "not_attempted", "error": "", "updated_at_utc": ts})
        counts["new"] += 1
        counted.add(key)
        counts[f"new {dept}"] += 1
    if keys_by_lang["en"] and keys_by_lang["mr"]:
        counts["GRs seen in both languages"] = len(keys_by_lang["en"] & keys_by_lang["mr"])
        counts["GRs seen in English only"] = len(keys_by_lang["en"] - keys_by_lang["mr"])
        counts["GRs seen in Marathi only"] = len(keys_by_lang["mr"] - keys_by_lang["en"])
    counts["files written"] = store.save()
    return counts
