"""``make register`` (a step of ``make crawl``): a crawl's rows into urlinfos (SPEC.md §5.2; import.md 1.2 §I3:
it writes urlinfos only, and no line in another kind means ``not_attempted``).

For each row of ``import/crawl/<run_id>/rows.jsonl``: the record_key (digits only, §5.2); the department from the
listed name (``names_listed`` in the depts files; a name on no department, or on two, goes to ``unknown`` and is
reported, never guessed); then
* a new GR: its urlinfo, filed by department and ``record_date`` (its GR date when first seen, never changed:
  import.md §I4); ``listed: true``; ``first_seen_utc``, ``last_seen_utc`` the time the listing page was fetched;
* a known GR: **ours kept** (December 27, 2026): its titles, department names, links, department and ``listed_in``
  stay as we hold them; a field it lacks is taken from the listing (a GR the jobs found in English only gets its
  Marathi), and where the listing says otherwise, the difference is counted and written to the run's
  ``differs.tsv``, never to the infos. ``last_seen_utc`` and ``gr_date`` as the site shows it now (``record_date``,
  and so its files, stay). Where the site shows another code for it (a longer one, ``known_key``; its dots dropped),
  ``unique_code_site``.

One code, two GRs (SPEC.md §5.2): the site lists a few codes under two departments, or twice in one department with
trailing dots added (``202303292145018217`` and ``202303292145018217.........``). Each such listing is a GR of its
own: the listing we had first (or, for a code new to us, the one with the latest GR date; then the smaller portal
option) keeps the plain key; another department's listing gets the key plus that department's two-digit portal
option (``form_option``, two digits), and another dot form in the same department the key plus ``00`` and its
number of dots (four digits: never equal to a department's suffix).
``suffix_of`` and ``key_suffix`` say so; ``unique_code`` keeps the site's code, dots and all. Keys already in the infos
never change. A suffixed key equal to any other key or code, now or later, stops the run: no collision, ever.

A GR listed once in a crawl, under another department than ours, is a GR we hold listed under a new name (the new
site relabels departments), not a second GR: only two listings of a code in one crawl make a second one, or a second
GR we already hold under its suffixed key.

Each listing's language (a crawl with ``--langs en,mr`` has both) is kept: ``title_en``/``title_mr``,
``department_listed_en``/``_mr`` (both titles are used to match the GR's text); the main ``title`` and
``department_listed`` are the English ones. The links: on the new site both listings give the PDF's links,
``source_url_mr`` (``/gr/<code>/mr``) and ``source_url_en`` (``/gr/<code>/en``, for most GRs before December 24,
2026), and a new GR's ``source_url`` is the Marathi one; a row of the old site (``source_url`` only) gives
``source_url_<its language>``. English rows are taken first.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Container
from pathlib import Path

import yaml

from mahgetgrs_import.lib.depts import Depts, normalize_name
from mahgetgrs_import.lib.infos import UNKNOWN, InfoStore, known_key, make_record_key, now_utc, partition_year
from mahgetgrs_import.lib.settings import Settings, load_settings


def latest_run(crawl_root: Path) -> Path:
    runs = sorted(p for p in crawl_root.iterdir() if (p / "rows.jsonl").exists())
    if not runs:
        raise SystemExit(f"register: no crawl in {crawl_root}")
    return runs[-1]


LANG_NAMES = {"en": "English", "mr": "Marathi"}


def listing_language(row: dict) -> str:
    """The listing's language: its PDF link says it (``.../Government%20Resolutions/Marathi/...``)."""
    return "mr" if "/Marathi/" in (row.get("source_url") or "") else "en"


def row_links(row: dict, lang: str) -> dict[str, str]:
    """The PDF's links a row gives: on the new site both (``pdf_mr``, ``pdf_en``), whatever the listing's language;
    on the old site its ``source_url``, under its language."""
    if "pdf_mr" in row or "pdf_en" in row:
        return {"source_url_mr": row.get("pdf_mr") or "", "source_url_en": row.get("pdf_en") or ""}
    return {f"source_url_{lang}": row.get("source_url") or ""}


def _same(a: str | None, b: str | None) -> bool:
    return " ".join((a or "").split()) == " ".join((b or "").split())


def add_language(url: dict, lang: str, title: str, listed: str, links: dict[str, str]) -> bool:
    """A new GR's listing in ``lang``: its title and department name under ``_en``/``_mr`` (both are used to match the
    GR's text), its links. The main ``title`` and ``department_listed`` are the English ones once there are English
    ones. True if anything changed."""
    new = {f"title_{lang}": title, f"department_listed_{lang}": listed, **{k: v for k, v in links.items() if v}}
    if all(url.get(k) == v for k, v in new.items()) and (lang != "en" or url.get("title") == title):
        return False
    url.update(new)
    if lang == "en":
        url.update(title=title, department_listed=listed)
    return True


def keep_ours(url: dict, lang: str, title: str, listed: str, links: dict[str, str]) -> tuple[bool, list[tuple]]:
    """A known GR's listing in ``lang``: what we hold stays (December 27, 2026: the new site's titles and department
    names are not always right); a field we lack is taken from the listing. Returns whether anything changed, and the
    differences (field, ours, the site's) for the run's ``differs.tsv``. Links are never differences: the new site's
    are of another form."""
    changed = False
    if not url.get("title_en") and not url.get("title_mr") and url.get("title"):
        # a record made before the languages were kept apart: its main fields are its listing's, by its link
        main = "mr" if "/Marathi/" in (url.get("source_url") or "") else "en"
        url.update({f"title_{main}": url["title"], f"department_listed_{main}": url.get("department_listed", ""),
                    f"source_url_{main}": url.get("source_url", "")})
        changed = True
    differs = []
    filled_title = False
    for name, value in {f"title_{lang}": title, f"department_listed_{lang}": listed, **links}.items():
        if not value:
            continue
        if not url.get(name):
            url[name] = value
            changed = True
            filled_title |= name == f"title_{lang}"
        elif not name.startswith("source_url") and not _same(url[name], value):
            differs.append((name, url[name], value))
    if lang == "en" and filled_title:  # the main fields are the English ones once there are English ones
        url.update(title=url["title_en"], department_listed=url.get("department_listed_en") or url.get("department_listed", ""))
    return changed, differs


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


def plain_key(row: dict, name_codes: dict[str, str], known: Container[str] = ()) -> str:
    """The row's record_key before any suffix: from the name-code table for a code without digits, else its digits;
    a longer code the new site shows for a GR we hold, that GR's key (``known_key``)."""
    code = row.get("unique_code") or ""
    if not re.search(r"\d", code):
        mapped = name_codes.get(normalize_name(code))
        if mapped:
            return mapped
    return known_key(make_record_key(code, row["source_url"], row["gr_date"]), known)


def departments(rows: list[dict], depts: Depts, counts: Counter) -> list[str | None]:
    """Each row's department: its listed name (an ambiguous one settled by the code's digits); where a GR's English and
    Marathi rows (the same page and place in a two-language crawl) disagree, the Marathi one."""
    found = [depts.code_for(normalize_name(r["department_listed"]), r.get("unique_code")) for r in rows]
    lang_of = lambda r: r.get("lang") or listing_language(r)  # noqa: E731
    digits = lambda r: re.sub(r"\D", "", r.get("unique_code") or "")  # noqa: E731
    # the same GR: by its code, the languages' pages being read apart (a GR posted meanwhile shifts the rows); a code
    # listed twice in a language, by its page and place as well
    listed = {lang: Counter(digits(r) for r in rows if lang_of(r) == lang) for lang in ("en", "mr")}
    once = lambda d: listed["en"][d] <= 1 and listed["mr"][d] <= 1  # noqa: E731
    same_gr = lambda r: (digits(r),) if once(digits(r)) else (r.get("page"), r.get("position"), digits(r))  # noqa: E731
    marathi = {same_gr(r): d for r, d in zip(rows, found) if lang_of(r) == "mr" and d}
    for n, (r, d) in enumerate(zip(rows, found)):
        if lang_of(r) != "en":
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
    base = [plain_key(r, name_codes, store.rows["urlinfos"]) for r in rows]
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
            if known is not None and len(f) == 1 and had is None:
                continue  # one listing of a GR we hold, under a new department name: the same GR (module docstring)
            if (had is not None and had.get("suffix_of") != b) or new in plain:
                raise KeyCollision(f"register: the suffixed key {new} (of {b}, {d}) is already a GR's: stopping")
            if new in chosen.values():
                raise KeyCollision(f"register: the suffixed key {new} given twice: stopping")
            chosen[(b, d, t)] = new
    return [chosen.get((b, d, tail_number(r["unique_code"])), b) if b and d else b
            for r, b, d in zip(rows, base, dept)]


def run(run_dir: Path, infos_root: Path, depts: Depts, settings: Settings | None = None) -> Counter:
    run_name = run_dir.name
    crawl_date = run_name[:10]
    settings = settings or load_settings(depts.config_dir)
    store = InfoStore(infos_root).load(kinds=("urlinfos",))
    rows = [json.loads(line) for line in (run_dir / "rows.jsonl").read_text(encoding="utf-8").splitlines() if line]
    rows.sort(key=lambda r: (r.get("lang") or listing_language(r)) != "en")  # English first; stable otherwise
    counts: Counter = Counter(rows=len(rows))
    keys_by_lang: dict[str, set[str]] = {"en": set(), "mr": set()}
    ts = now_utc()
    seen: set[tuple[str, str]] = set()
    counted: set[str] = set()
    differences: list[tuple[str, str, str, str]] = []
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
        links = row_links(row, lang)
        if url is not None:
            fresh = url.get("first_seen_run") == run_name  # made by this run, from its other language's row
            if key not in counted:  # a GR known before this run, counted once whatever its languages
                counted.add(key)
                counts["known"] += 1
            if fresh:
                changed = add_language(url, lang, row["title"], listed, links)
            else:
                changed, differs = keep_ours(url, lang, row["title"], listed, links)
                if changed:
                    counts[f"{LANG_NAMES[lang]} title, department or link recorded (we had none)"] += 1
                for name, ours, site in differs:
                    counts[f"known, the site's {name} differs (ours kept)"] += 1
                    differences.append((key, name, ours, site))
                if dept and dept not in url.get("listed_in", []):
                    counts["known, the site lists it under another department (ours kept)"] += 1
                    differences.append((key, "department_code", url.get("department_code", ""), dept))
            code = row.get("unique_code") or ""
            if not fresh and code and code != url.get("unique_code") and code != url.get("unique_code_site"):
                url["unique_code_site"] = code
                counts["known, the site shows another code for it (unique_code_site)"] += 1
                changed = True
            site_date = row.get("gr_date") or ""
            if site_date and site_date != url.get("gr_date"):
                url["gr_date"] = site_date  # the site's date; record_date, and so the GR's files, stay (§I4)
                counts["known, the site's GR date changed (record_date kept)"] += 1
                changed = True
            seen_at = row.get("fetched_at_utc") or crawl_date
            if (url.get("last_seen_utc") or "") < seen_at:
                url["last_seen_utc"] = seen_at
                changed = True
            if url.get("listed") is not True:
                url["listed"] = True
                changed = True
            if changed:
                url["updated_at_utc"] = ts
                store.put("urlinfos", url)
            continue
        dept = dept or UNKNOWN
        year = partition_year(row["gr_date"])
        plain = plain_key(row, name_codes, store.rows["urlinfos"])
        url = {
            "record_key": key, "unique_code": row["unique_code"], "title": row["title"],
            "department_listed": listed, "department_code": dept, "listed_in": [dept],
            "gr_date": row["gr_date"], "record_date": row["gr_date"], "listed": True, "source_url": row["source_url"],
            "first_seen_utc": row.get("fetched_at_utc") or crawl_date,
            "last_seen_utc": row.get("fetched_at_utc") or crawl_date, "first_seen_run": run_name,
            "created_at_utc": ts, "updated_at_utc": ts,
        }
        folder = settings.folder_for(dept, year)
        if folder != dept:
            url["filed_under"] = folder
        if key != plain:
            url.update(suffix_of=plain, key_suffix=key[len(plain):])
            counts["new, a second GR under a code (suffixed key)"] += 1
        add_language(url, lang, row["title"], listed, links)
        store.put("urlinfos", url, folder, year)
        counts["new"] += 1
        counted.add(key)
        counts[f"new {dept}"] += 1
        if folder != dept:
            counts[f"new, filed under {folder}"] += 1
    if keys_by_lang["en"] and keys_by_lang["mr"]:
        counts["GRs seen in both languages"] = len(keys_by_lang["en"] & keys_by_lang["mr"])
        counts["GRs seen in English only"] = len(keys_by_lang["en"] - keys_by_lang["mr"])
        counts["GRs seen in Marathi only"] = len(keys_by_lang["mr"] - keys_by_lang["en"])
    if differences:
        with (run_dir / "differs.tsv").open("w", encoding="utf-8") as out:
            out.write("record_key\tfield\tours\tsite\n")
            for line in differences:
                out.write("\t".join(" ".join(str(x).split()) for x in line) + "\n")
    counts["files written"] = store.save()
    return counts
