"""``make snapshot``: what the GR site listed, at one full crawl, in one write-once file; ``make snapshot_compare``:
that file against the infos (SPEC.md §5.8).

Every six months a full crawl (the listing, back to December 7, 2023, and the GR-date windows, back to 1908, both
languages) is made, not to download, but to see whether the infos still say what the site says.

**snapshot** reads the crawl runs given (their ``rows.jsonl``; the pages are not read again) and writes
``import/snapshots/<YYYY-MM-DD>.jsonl.gz``: a line a GR the site listed, sorted by ``record_key``, in urlinfos' words,
and ``<YYYY-MM-DD>.json`` beside it (the runs, the counts). The key of each row is made exactly as ``register`` makes
it (name-codes, one code on two GRs, the Marathi row's department when the two rows disagree), read against the infos
but writing nothing to them, a run at a time (register pairs a GR's two rows by page and place, and page numbers
repeat across runs). A GR seen in two runs, or twice in one, is one line, the latest sight kept; ``listings`` counts
its rows. ``seen_utc`` is the time its listing page was fetched (the row's ``fetched_at_utc``, else the saved page's
file time). A snapshot is never written again: a second one of the same date is refused.

**snapshot_compare** reads a snapshot and the infos and writes ``import/logs/snapshot-<date>.md`` (the counts, and
examples), ``snapshot-<date>.tsv`` (every difference: key, what, field, ours, the site's) and ``snapshot-<date>.html``
(every difference, a section a kind, each GR with links to the site's PDF in both languages, the link the infos hold,
and its archive.org item). It changes nothing.
What it finds:

* on the site, not in the infos;
* in the infos, not on the site (taken down, or listed under another code: a person looks);
  (only the infos' GRs dated within the GR dates the snapshot covers, and known before its last listing page was
  fetched, are looked at: a partial crawl does not report every older GR as gone, nor a later one every newer GR);
* both, but different: the GR date, the department (by our code), the title or department name in either language,
  the link, the site's code as written.
"""

from __future__ import annotations

import csv
import gzip
import html
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from mahgetgrs_import.lib.depts import Depts, normalize_name
from mahgetgrs_import.lib.infos import InfoStore
from mahgetgrs_import.lib.progress import Progress
from mahgetgrs_import.register import assign_keys, departments, listing_language, load_name_codes

FIELDS_BY_LANG = ("title", "department_listed", "source_url")
SHOWN = 12


def _page_time(run_dir: Path, page: int, lang: str, cache: dict) -> str:
    """The saved page's file time: when it was fetched (the crawl writes each page as it comes)."""
    key = (run_dir, page, lang)
    if key not in cache:
        stamp = ""
        for name in (f"page-{page:04d}-{lang}.html", f"page-{page:04d}.html"):
            path = run_dir / name
            if path.exists():
                stamp = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                break
        cache[key] = stamp
    return cache[key]


def build(run_dirs: list[Path], infos_root: Path, depts: Depts) -> tuple[dict[str, dict], Counter]:
    store = InfoStore(infos_root).load(kinds=("urlinfos",))
    name_codes = load_name_codes(depts.config_dir)
    grs: dict[str, dict] = {}
    counts: Counter = Counter()
    times: dict = {}
    for run_dir in run_dirs:
        rows = [json.loads(line) for line in (run_dir / "rows.jsonl").open(encoding="utf-8") if line.strip()]
        rows.sort(key=lambda r: (r.get("lang") or listing_language(r)) != "en")
        counts["rows"] += len(rows)
        row_depts = departments(rows, depts, counts)
        keys = assign_keys(rows, store, depts, row_depts, name_codes)
        progress = Progress(f"snapshot {run_dir.name}", len(rows), ())
        for n, (row, key, dept) in enumerate(zip(rows, keys, row_depts), 1):
            if not key:
                counts["rows without a code"] += 1
                continue
            lang = row.get("lang") or listing_language(row)
            seen = row.get("fetched_at_utc") or _page_time(run_dir, int(row.get("page") or 0), lang, times) \
                or run_dir.name[:10]
            g = grs.setdefault(key, {"record_key": key, "listings": 0, "runs": []})
            g["listings"] += 1
            if run_dir.name not in g["runs"]:
                g["runs"].append(run_dir.name)
            if seen >= g.get(f"seen_utc_{lang}", ""):  # the latest sight of it, in this language
                g[f"seen_utc_{lang}"] = seen
                g.update({f"title_{lang}": row.get("title") or "",
                          f"department_listed_{lang}": normalize_name(row.get("department_listed")),
                          f"source_url_{lang}": row.get("source_url") or ""})
                if lang == "en" or "gr_date" not in g or not g.get("seen_utc_en"):
                    g.update(unique_code=row.get("unique_code") or "", gr_date=row.get("gr_date") or "",
                             gr_date_listed=row.get("gr_date_listed") or "", size_kb=row.get("size_kb") or "",
                             department_code=dept or "unknown")
            if n % 50000 == 0 or n == len(rows):
                progress.say(n, counts)
    for g in grs.values():
        g["seen_utc"] = max(g.get("seen_utc_en", ""), g.get("seen_utc_mr", ""))
        counts["GRs"] += 1
        counts["in both languages" if "title_en" in g and "title_mr" in g else
               "in English only" if "title_en" in g else "in Marathi only"] += 1
    return grs, counts


def write(grs: dict[str, dict], counts: Counter, run_dirs: list[Path], out_root: Path, date: str) -> Path:
    out_root.mkdir(parents=True, exist_ok=True)
    path = out_root / f"{date}.jsonl.gz"
    if path.exists():
        raise SystemExit(f"snapshot: {path} is there already; a snapshot is never written again")
    part = path.with_name(path.name + ".part")
    with gzip.open(part, "wt", encoding="utf-8") as out:
        for key in sorted(grs):
            out.write(json.dumps(grs[key], ensure_ascii=False, sort_keys=True) + "\n")
    part.replace(path)
    dates = sorted(g["gr_date"] for g in grs.values() if g.get("gr_date"))
    meta = {"date": date, "made_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "runs": [d.name for d in run_dirs], "gr_dates": [dates[0], dates[-1]] if dates else [],
            "counts": dict(counts)}
    (out_root / f"{date}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return path


def run(run_dirs: list[Path], infos_root: Path, depts: Depts, out_root: Path, date: str = "") -> Counter:
    for d in run_dirs:
        if not (d / "rows.jsonl").exists():
            raise SystemExit(f"snapshot: {d}/rows.jsonl is not there")
    date = date or max(d.name[:10] for d in run_dirs)
    grs, counts = build(run_dirs, infos_root, depts)
    path = write(grs, counts, run_dirs, out_root, date)
    counts["file"] = f"{path} ({path.stat().st_size // 1024} KB)"
    return counts


def read(path: Path) -> dict[str, dict]:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return {g["record_key"]: g for g in map(json.loads, f)}


CSS = """body{font:14px/1.45 system-ui,sans-serif;margin:24px;color:#222}h1{font-size:20px}
table{border-collapse:collapse;margin:8px 0 16px}td,th{border:1px solid #ddd;padding:4px 8px;vertical-align:top;
text-align:left}th{background:#f4f4f4}td.v{max-width:420px;word-break:break-word}summary{cursor:pointer;font-weight:600;
margin:10px 0}a{color:#0645ad}.n{text-align:right}.k{font-family:ui-monospace,monospace;white-space:nowrap}"""


def _a(href: str | None, text: str) -> str:
    return f'<a href="{html.escape(href)}" target="_blank">{text}</a>' if href else ""


def write_html(path: Path, date: str, first: str, diffs, by_what: Counter, site: dict, ours: dict,
               archive: dict) -> None:
    """One page to check by hand: a section a kind of difference, each GR with its links."""
    esc = html.escape
    out = [f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>Snapshot {esc(date)}</title>"
           f"<style>{CSS}</style></head><body>",
           f"<h1>The infos against the site's snapshot of {esc(date)}</h1>",
           f"<p>{len(site)} GRs on the site, {len(ours)} in the infos (GR dates from {esc(first or 'the start')}). "
           "Links: the site's PDF in English and Marathi, the link the infos hold, the archive.org item.</p>",
           "<table><tr><th>What</th><th>GRs</th></tr>"]
    kinds = sorted(by_what.items(), key=lambda x: -x[1])
    out += [f"<tr><td><a href='#k{i}'>{esc(k)}</a></td><td class='n'>{v}</td></tr>" for i, (k, v) in enumerate(kinds)]
    out.append("</table>")
    grouped: dict[str, list] = defaultdict(list)
    for d in diffs:
        grouped[d[1]].append(d)
    for i, (what, n) in enumerate(kinds):
        out.append(f"<details id='k{i}'{' open' if n <= 300 else ''}><summary>{esc(what)} ({n})</summary>")
        out.append("<table><tr><th>GR</th><th>Date</th><th>Department</th><th>Title</th><th>Ours</th>"
                   "<th>The site's</th><th>Links</th></tr>")
        for key, _, _, mine, theirs in grouped[what]:
            g, u = site.get(key, {}), ours.get(key, {})
            title = g.get("title_en") or u.get("title_en") or u.get("title") or g.get("title_mr") or ""
            links = " · ".join(x for x in (
                _a(g.get("source_url_en"), "site EN"), _a(g.get("source_url_mr"), "site MR"),
                _a(u.get("source_url_en") or u.get("source_url"), "ours"),
                _a(f"https://archive.org/details/{archive[key]}" if key in archive else None, "archive.org")) if x)
            out.append(f"<tr><td class='k'>{esc(key)}</td><td>{esc(g.get('gr_date') or u.get('gr_date') or '')}</td>"
                       f"<td>{esc(g.get('department_code') or u.get('department_code') or '')}</td>"
                       f"<td class='v'>{esc(title[:160])}</td><td class='v'>{esc(mine)}</td>"
                       f"<td class='v'>{esc(theirs)}</td><td>{links}</td></tr>")
        out.append("</table></details>")
    out.append("</body></html>")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def compare(snapshot_path: Path, infos_root: Path, logs_root: Path) -> Counter:
    site = read(snapshot_path)
    date = snapshot_path.name.split(".")[0]
    meta_path = snapshot_path.with_name(f"{date}.json")
    span = json.loads(meta_path.read_text(encoding="utf-8")).get("gr_dates") if meta_path.exists() else []
    first = span[0] if span else ""
    last_seen = max((g.get("seen_utc") or "" for g in site.values()), default="")
    store = InfoStore(infos_root).load(kinds=("urlinfos", "archiveinfos"))
    ours = {k: u for k, u in store.rows["urlinfos"].items()
            if k in site or ((u.get("gr_date") or u.get("record_date") or "") >= first      # the GR dates it covers
                             and (u.get("first_seen_utc") or "") <= last_seen)}           # and known by then
    diffs: list[tuple[str, str, str, str, str]] = []
    counts: Counter = Counter(on_the_site=len(site), in_the_infos=len(ours))
    for key in sorted(site.keys() - ours.keys()):
        g = site[key]
        diffs.append((key, "on the site, not in the infos", "", "", f"{g.get('gr_date')} {g.get('department_code')}"))
    for key in sorted(ours.keys() - site.keys()):
        u = ours[key]
        diffs.append((key, "in the infos, not on the site", "", f"{u.get('gr_date')} {u.get('department_code')}", ""))
    for key in sorted(site.keys() & ours.keys()):
        g, u = site[key], ours[key]
        pairs = [("gr_date", u.get("gr_date"), g.get("gr_date")),
                 ("department_code", u.get("department_code"), g.get("department_code")),
                 ("unique_code", u.get("unique_code"), g.get("unique_code"))]
        for lang in ("en", "mr"):
            for field in FIELDS_BY_LANG:
                name = f"{field}_{lang}"
                if name in g:
                    theirs = g[name]
                    mine = u.get(name) if name in u else (u.get(field) if lang == "en" else None)
                    pairs.append((name, mine, theirs))
        for field, mine, theirs in pairs:
            norm = (lambda v: normalize_name(v or "")) if field.startswith(("title", "department_listed")) else \
                   (lambda v: v or "")
            if norm(mine) != norm(theirs):
                what = "the infos lack it" if not mine else "different"
                if field == "unique_code" and "".join(filter(str.isdigit, mine or "")) == \
                        "".join(filter(str.isdigit, theirs or "")):
                    what = "the same digits, written otherwise (dots)"
                diffs.append((key, f"{field}: {what}", field, mine or "", theirs or ""))
    by_what = Counter(d[1] for d in diffs)
    counts.update(by_what)
    logs_root.mkdir(parents=True, exist_ok=True)
    with (logs_root / f"snapshot-{date}.tsv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(["record_key", "what", "field", "ours", "the site's"])
        w.writerows(diffs)
    lines = [f"# The infos against the site's snapshot of {date}", "",
             f"{len(site)} GRs on the site, {len(ours)} in the infos (GR dates from {first or 'the start'}). "
             f"Every difference: snapshot-{date}.tsv.", "",
             "| What | GRs |", "|---|---|"] + [f"| {k} | {v} |" for k, v in sorted(by_what.items(), key=lambda x: -x[1])]
    shown: dict[str, list] = defaultdict(list)
    for d in diffs:
        if len(shown[d[1]]) < SHOWN:
            shown[d[1]].append(d)
    for what, items in shown.items():
        lines += ["", f"## {what}", ""] + [f"- {k}: ours `{o[:90]}` · site `{s[:90]}`" for k, _, _, o, s in items]
    (logs_root / f"snapshot-{date}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    archive = {k: a.get("identifier") for k, a in store.rows["archiveinfos"].items()
               if a.get("status") == "success" and a.get("identifier")}
    write_html(logs_root / f"snapshot-{date}.html", date, first, diffs, by_what, site, ours, archive)
    counts["report"] = str(logs_root / f"snapshot-{date}.md")
    counts["page"] = str(logs_root / f"snapshot-{date}.html")
    return counts
