# mahgetNewGRs3: the Maharashtra GR crawler

**Version:** 0.7 (December 2, 2026). Stage 0 built and run (§10); the rest not built.
0.7: the infos in git, never the PDFs (§3.2, D1); PDFs downloaded from the GR site only, not from archive.org or
the Wayback Machine (§5.3); the next steps (§12).
0.6: `mah2024` as a source of PDFs (§2.2); stage 0, the old records and PDFs brought here, built and run (§9, §10);
`mahgetGR` holds no PDFs.
0.5: what `mahgetGR` holds (§2.1): its listing to October 2, 2026, its Wayback and archive.org records, the date
filter's 2020 rows from October 2026; the listing's department names (§5.2); the crawl with Playwright (§5.1).
0.4: the package `src/mahgetGRs`; HuggingFace through the `hf` command line, no Python program of its own; no
combined `uploadinfos` for now; `import/` laid out as the dataset is (§3.1); the GRs already on HuggingFace (§5.7).
0.3: the portal's dropdown read by option code, never by name (§5.1); the combined `uploadinfos` kept for the
departments' template (§6); four stages, HuggingFace held back until the departments are ready (§10). 0.2: the
listing crawled whole, six kinds of info, the two jobs. 0.1 was `PLAN.md`.
**Replaces** `mahgetNewGRs` as the crawler of `gr.maharashtra.gov.in` and the one writer of `pdfs/`, `infos/` and
`crawl/` in the dataset `Orgpedia/mahGRs`. `mahgetNewGRs` is frozen: its schedule off; its records, up to February 5,
2026, carried over once (§9); its code the source of this repository's (§3.3).
**Follows** `doc/specs/docflow.md` Part N (§N22–§N34) and `doc/specs/mahgrs.md` §W6, §W9, except where this spec says.

---

## 1. Goals

1. **PDFs on HuggingFace fast, once the daily job runs.** The departments' repositories start only once a GR's PDF is
   in its month's zip, so the daily job's first part is crawl, download, push, and nothing else. Until then
   (stages 1 to 3, §10) HuggingFace is not touched: the departments' side is changing, and the PDFs are kept on the Mac.
2. **archive.org and the Wayback Machine second.** Each has its own program and its own info, and may take a 6-hour
   job of its own; the daily job does only the day's new GRs, the weekly job everything left.
3. **Anything can fail, and nothing is lost or done twice** (§7): every program can be stopped at any point and run
   again; every record knows what was done to it; the services themselves are the truth for what they hold.

## 2. What we start from (measured December 2)

* **The dataset** is in the new shape: `pdfs/<dept>/<YYYY-MM>.zip` and `pdfs/<dept>/<dept>_files.txt` for 33
  departments; `infos/<dept>/{urlinfos,uploadinfos,pdfinfos}/<YYYY>.jsonl` for 33 and `unknown`. Only
  `pdfs/unknown/2025-05/` is loose files.
* **The portal** lists 53 departments: `depts.yml` (33 codes; 26 marked until June 23, 2026) and `depts-new.yml` (20
  codes from June 24, 2026, ending in `2026`).
* **Volume:** about 1,500 GRs a month (2025: 1,000 to 2,900); 0.33 MB a PDF on average (median 0.22, largest 27 MB).
  June 1, 2025 to today: about 27,000 GRs, 11,345 known already (to February 5, 2026). So about 15,000 new, about 5 GB.
* **Delay:** of the GRs found by the old daily crawl since June 2025, 95% were listed on their own date, all within 4.

### 2.1 What `mahgetGR` holds (read December 2)

`mahgetGR` is the scraper that fed `mahgetNewGRs`, and it kept running after February 5, 2026:

* **Its listing:** `import/documents/merged_fetch.json`, 48,448 rows, GR dates October 1, 2020 to **October 2,
  2026**: 23,156 from June 1, 2025 (by month 900 to 2,850); every row of its 2026 crawls is in it. Each row: `SN`,
  `Department Name`, `Title`, `Unique Code`, `G.R. Date` (`DD-MM-YYYY`), `File Size (KB)`, `Download` (the PDF's
  URL), and the page it came from. The saved pages are in `import/websites/gr.maharashtra.gov.in/<Mon-YYYY>/`.
* **Its Wayback and archive.org records:** `wayback.json` (48,442: `url`, `Unique Code`, `link_success`) and
  `archive.json` (48,507: `identifier`, `archive_url`, `wayback_url`, `upload_success`). It keeps **no PDFs**: it
  uploaded them to archive.org and did not keep them; `mahgetNewGRs` downloaded for HuggingFace, up to February 5.
* **The crawler:** `import/src/fetch_date_site.py`, Playwright through `orgpedia/traverser` (headless Chromium): the
  listing page `https://gr.maharashtra.gov.in/1145/Government-Resolutions`, "English", the from and to dates set,
  then "Next >" until no Next. The table is `SitePH_dgvDocuments`, 10 rows a page, newest first; the PDF link
  `../Site/Upload/Government%20Resolutions/English/<code>.pdf`.
* **The site's change:** the crawls of October 28 to 30, 2026, asked for the last 5 days, got GRs dated **October
  24 to 29, 2020**: the date filter gives the wrong year, and nothing after October 2, 2026 was found. So the crawl
  here does not use the date fields (§5.1).
* **Department names in the table vary:** 66 names for GRs since July 2026: the old names, the new ones, the new ones
  with "(Since 24-June-2026)" (the dropdown says "From"), `&` and `and` both, and "Soil and Water Conservation
  Department (Since 24-June-2026)", a name not in the dropdown at all.

### 2.2 `mah2024`: PDFs being downloaded

`../mah2024/<dept>2024/import/documents/<code>.pdf`, one repository a department of `mahgetNewGRs`'s 33 codes, GRs
from January 2024 on, downloaded now (December 2026) by a person. `make old_mah2024` copies from it the PDFs of GRs
neither on HuggingFace nor here, and is run again as it grows. Its repositories are by the old codes; whether it
holds the 20 new departments' GRs is not known yet.

## 3. The repository

### 3.1 Layout

```
mahgetNewGRs3/
  README.md                      what this is, how to run it; the status table (written by `make status`)
  SPEC.md                        this file
  LICENSE
  makefile                       every command (§4)
  pyproject.toml, uv.lock        the package `mahgetGRs`, Python 3.11, run with uv
  .env.example                   HF_TOKEN, IA_ACCESS_KEY, IA_SECRET_KEY (the real .env is not in git)
  .gitignore                     import/pdfs/, import/crawl/, LFS/, logs/, .env, caches (import/infos/ is in git)
  config/
    depts.yml                    the 33 departments: form_option (the portal's code, the key, §5.1), name_en,
    depts-new.yml                the 20 departments of June 24, 2026     portal_until/from, split_*, masthead…
    settings.yml                 the dataset; the windows; thresholds, back-off, budgets, rate limits (§7)
  src/mahgetGRs/
    __init__.py
    cli.py                       `mahgetGRs <program> [options]`: one subcommand a program, the same options everywhere
    crawl.py                     the listing: page 1, then Next, saving each page as fetched; the stop rules (§5.1)
    parse.py                     a saved page → rows: unique code, department (option code), GR date, title, PDF URL
    register.py                  rows → urlinfos (new GRs, last seen); a row in every other kind; import/pdfs.txt
    download.py                  import/pdfs.txt → PDFs in import/pdfs/<dept>/<YYYY-MM>/; downloadinfos
    pdfinfo.py                   PDFs → pdfinfos (pages, images, fonts, scripts, language)
    pack.py                      import/pdfs/<dept>/<YYYY-MM>/ → LFS/mahGRs/pdfs/<dept>/<YYYY-MM>.zip and <dept>_files.txt
    hfinfo.py                    hfinfos from the files lists, after `hf download` or `hf upload` (§5.4)
    wayback.py                   Wayback availability lookup, Save Page Now 2, polling; waybackinfos
    archive.py                   archive.org items: create, add the Wayback URL later; archiveinfos
    check.py                     infos against each other and against the services (§7.4)
    status.py                    the README's status table
    lib/
      infos.py                   the kinds of §6: read by department and year, atomic writes, flush every N
      depts.py                   the two depts files, keyed by option code; option code → our code
      http.py                    one session; timeouts, retries with back-off, the circuit breaker (§7.2)
      budget.py                  --stop-by and --budget: no new record started after the time is up
      zips.py                    stored zips: names sorted, times fixed, members added without rewriting the others
      runlog.py                  logs/<run_id>.jsonl: a line a record and outcome
    onetime/
      import_old_infos.py        the old infos → the six kinds (§9)
      import_mahgetgr.py         mahgetGR's listing, Wayback and archive.org records → the six kinds (§9)
  tests/
    fixtures/                    saved listing pages (page 1, a middle page, the last), a PDF, infos
    test_parse.py, test_crawl_stop.py, test_depts.py, test_infos.py, test_zips.py, test_retry.py
  .github/workflows/
    daily.yml                    Monday to Saturday (§8.1)
    weekly.yml                   Sunday (§8.2)

  import/                        laid out as the dataset is, a folder where the dataset has a zip
    crawl/<run_id>/              a crawl: page-0001.html…, rows.jsonl, run.json             not in git
    pdfs.txt                     the GRs to download now: <dept>/<YYYY-MM>/<record_key>    not in git
    pdfs/<dept>/<YYYY-MM>/<record_key>.pdf      downloaded, kept until in their zip        never in git
    infos/<dept>/<kind>/<YYYY>.jsonl            the six kinds (§6), the dataset's paths   in git
  LFS/mahGRs/                    not in git: the dataset's local copy, written only by `hf download` and pack.py
    pdfs/<dept>/<YYYY-MM>.zip, pdfs/<dept>/<dept>_files.txt, infos/<dept>/<kind>/<YYYY>.jsonl, crawl/<YYYY-MM>.zip
  logs/                          not in git: logs/<run_id>.jsonl

**`import/` and the dataset have the same paths:** `import/pdfs/<dept>/<YYYY-MM>/` is packed into
`pdfs/<dept>/<YYYY-MM>.zip`; `import/infos/<dept>/<kind>/<YYYY>.jsonl` is
`infos/<dept>/<kind>/<YYYY>.jsonl` (for instance `infos/mahadmin/pdfinfos/1950.jsonl`), copied as it is;
`import/crawl/<run_id>/` goes into `crawl/<YYYY-MM>.zip`. A path is never translated between the two.
```

`<run_id>` is `<YYYY-MM-DD>T<HHMM>-<job>` (`2026-12-02T2147-stage1`). `<dept>` is a code of `config/depts*.yml`, or
`unknown`.

### 3.2 What is in git and what on the dataset

| | Git | Dataset (`Orgpedia/mahGRs`) |
|---|---|---|
| code, config, tests, workflows, README with its status table | yes | |
| PDFs | **never** (`import/pdfs/` ignored) | `pdfs/<dept>/<YYYY-MM>.zip`, `pdfs/<dept>/<dept>_files.txt` |
| infos (§6) | `import/infos/<dept>/<kind>/<YYYY>.jsonl`: text, made to be committed (8,670 files, 474 MB, none over 20 MB on December 2) | `infos/<dept>/<kind>/<YYYY>.jsonl`, copied from git at each push (stage 3 on) |
| listing pages as fetched | | `crawl/<YYYY-MM>.zip`, a month of runs a zip (D3) |
| logs | | |

### 3.3 The code it starts from

| Here | From `mahgetNewGRs/import/src/` |
|---|---|
| `crawl.py`, `parse.py` | `mahgetGR/import/src/fetch_date_site.py` (Playwright through `traverser`: the listing, Next, the table) |
| `register.py` | `gr_site_job.py` (unique code from the URL, dates, the known-page stop) |
| `download.py` | `download_pdf_job.py` |
| `pdfinfo.py` | `pdf_info_job.py` |
| `pack.py`, `hfinfo.py`, the makefile's `hf` commands | `sync_hf_job.py`, `import_pdf_job.py`, `merge_hf_dataset.py` (the rest of them is the `hf` command line's) |
| `wayback.py` | `wayback_job.py` |
| `archive.py` | `archive_job.py` (its metadata recovery too) |
| `lib/infos.py` | `info_store.py` (without `ledger_engine.py`, `state`, `grinfo`) |
| `lib/depts.py` | `department_codes.py`, by the depts files |
| `check.py`, `status.py` | `validate_ledger.py`, `readme_status.py` |
| `onetime/import_mahgetgr.py` | `mahgetGR/import/documents/{merged_fetch,wayback,archive}.json` (§9) |

## 4. Make commands

Variables: `SINCE=<YYYY-MM-DD>` or `DAYS=<n>` (the window), `DEPT=<code>` (one department, the programs after the
crawl), `MAX=<n>` (records), `STOP_BY=<HH:MM>` (UTC), `BUDGET=<minutes>`, `SCOPE=new|all` (§8), `RETRY=1` (past
thresholds too), `VERBOSE=1`.

| Command | Does |
|---|---|
| `make install` | `uv sync` |
| `make test` | the tests |
| `make pull` | `hf download Orgpedia/mahGRs --repo-type dataset --local-dir LFS/mahGRs --include "pdfs/*/*_files.txt" "infos/*"`; the infos copied into `import/infos/`; `hfinfo` |
| `make crawl DAYS=7` | the listing from page 1 until the stop rules (§5.1); pages and rows in `import/crawl/<run_id>/` |
| `make register` | the last crawl's rows into urlinfos; every other kind given a row; `import/pdfs.txt` written |
| `make download` | `import/pdfs.txt`'s PDFs; downloadinfos |
| `make pdfinfo` | pdfinfos of the PDFs downloaded and not yet read |
| `make pack` | the PDFs of `import/pdfs/` into their month zips in `LFS/mahGRs/` (each zip fetched first with `hf download` if it is on the dataset and not here), the files lists rewritten |
| `make push` | `pack`; the one-writer check (§5.4); `hf upload` of the changed zips, files lists and infos; `hfinfo`; the pushed PDFs removed from `import/` |
| `make wayback SCOPE=new` | Wayback copies (§5.5); waybackinfos |
| `make archive SCOPE=new` | archive.org items (§5.6); archiveinfos |
| `make push_infos KINDS=…` | `hf upload` of only the named kinds' infos (a job that touched only those) |
| `make check` | §7.4; a report in `logs/`, a failure exit if anything is wrong |
| `make status` | the README's table |

The stage targets are for the first months; the daily and weekly jobs' targets (§8) are named when those jobs are
built.
| `make stage1 SINCE=2025-06-01` | §10 stage 1: `pull crawl register download pdfinfo`, on the Mac; run again to catch up |
| `make stage2 SINCE=2025-06-01` | §10 stage 2: `wayback archive` for every GR in the window not yet on them |
| `make stage3` | §10 stage 3: `push`, once the departments are ready |
| `make old_infos` | the one-time import of the old infos (§9) |
| `make old_mahgetgr` | the one-time import of `mahgetGR`'s listing, Wayback and archive.org records (§9) |
| `make old_mah2024` | the PDFs `mah2024` has and we lack, copied into `import/pdfs/` (§2.2); run again as it grows |
| `make stage0` | `old_infos old_mahgetgr old_mah2024 check` (§10) |

Each program also runs alone: `uv run mahgetGRs download --dept mahfin --max 50 --verbose`.

**HuggingFace only through the `hf` command line** (`huggingface_hub`'s CLI, pinned in `uv.lock`): `hf download`
and `hf upload` are called from the makefile, with `--include` patterns, `--repo-type dataset`, and the dataset's
own paths on both sides. No Python program talks to HuggingFace; `pack.py` and `hfinfo.py` only read and write files.

## 5. The programs

### 5.1 `crawl`: the listing, all departments together

The portal's GR listing is read **without filtering by department** (filtering is unreliable), **without the
search form** (it has a captcha) and **without the date fields** (they give the wrong year, §2.1): the default
listing, page 1, then **Next >**, page after page, in a headless Chromium driven by Playwright through
`traverser`, as `mahgetGR` did (§3.3). 10 rows a page, newest first; **a random pause of 1 to 4 seconds before
each click on Next**, then a wait for the table to change (its first `Unique Code` differs from the page before).
The site is never pressed. The rows carry their department; the department is read from the
row, not asked for.

**The dropdown by its code, never by its text.** The portal's department dropdown has the same name on more than one
code. Wherever this repository uses the dropdown (a crawl of one department, a check of a department's count, a row
whose department is read through it), the option is chosen by its `value` (`"46"`, `"01"`), never by its text; the
depts files are keyed by `form_option`, and a name is only a label. The parser reads the option values with their
texts from each page saved and reports a code that is not in the depts files, and a name now on two codes.

It stops at the first of:

1. **A page whose every row is older than the window** (`DAYS`, or `SINCE`).
2. **`STOP_KNOWN` pages in a row whose every row is known** (default 2; 0 turns it off): known meaning the GR has an
   hfinfo `success`, or a downloadinfo `success` with its PDF here (stages 1 to 3 keep the PDFs here). The daily job
   uses it; the weekly job and stage 1 do not.
3. **The last page** (no Next).
4. **The time budget,** or the **circuit breaker** (§7.2): the run is marked `incomplete` in `run.json`, its pages kept;
   `register` takes what was read.

Every page is saved as fetched (`page-NNNN.html`) before it is parsed. A page that fails is fetched again (§7.2); the
listing has no page numbers to jump to, so a stopped crawl starts again from page 1, cheap because the stop rules
come quickly over known pages. One request at a time, a pause between them (`settings.yml`).

### 5.2 `parse` and `register`

`parse` reads each saved page into `rows.jsonl`: `unique_code` (the 16 to 22 digits in the PDF's URL, as now),
`title`, `department_listed` (the name as the row shows it), `gr_date`, `source_url`, `page`, `position`.

`register`, for each row:

| The row | Then |
|---|---|
| a new code | urlinfo written; a row of each other kind, `not_attempted`; into `pdfs.txt` |
| known, its download not `success` | `last_seen_crawl_date`; into `pdfs.txt` |
| known, downloaded (its PDF here) or pushed | `last_seen_crawl_date` only |
| known under another department (listed again after the split) | kept in its first department; the new code added to `listed_in` |
| a department name not in the depts files | filed under `unknown`; reported; `make check` fails until it is added |
| the same code twice in a run | one record; reported |

**The department** is the option code the row belongs to, then our code from the depts files (§5.1). The table
gives the department by its name only, and in many spellings (§2.1): each depts entry has `names_listed`, every
spelling the table has used for it (filled first from `mahgetGR`'s 48,448 rows); for a name not there, the name is matched with the portal's note kept ("(Till 23-June-2026)",
"(From 24-June-2026)": it is what tells the old and new departments apart), spaces and `&amp;` normalised; a name
that is on two codes in the dropdown is never guessed: the row goes to `unknown` with both codes in `error`, and a
person decides (a `names_listed` entry in the depts file). A GR is filed by its department and by its `gr_date`:
infos by year, PDFs by month, as on the dataset; a GR with no date goes to `unknown`.

### 5.3 `download` and `pdfinfo`

For each line of `pdfs.txt`, newest first: fetch **from the GR site** (the urlinfo's `source_url`) to
`…/<record_key>.pdf.part`, check that it is a PDF (`%PDF-` and a size over 1 KB), rename to `<record_key>.pdf`,
record `size` and `sha256`. A URL answering 404 is `failed` with `http_status: 404`. **A random pause of 1 to 4 seconds before every
request.** The URL as listed is tried first (79 of the listing's URLs end in dots, `<code>....pdf`), then the plain
`<code>.pdf`; the one that answered is kept as `url_fetched`. `--since` (default June 1, 2025) limits what is
fetched; the backlog before it waits. PDFs are not fetched from
archive.org or the Wayback Machine: the site is the source; a GR the site no longer serves is listed by
`make check` for a person to decide. `pdfinfo` then reads each PDF downloaded and not yet read.

### 5.4 `pack` and `push` (HuggingFace)

Not run in stages 1 and 2 (§10): until stage 3 the PDFs stay in `import/pdfs/` and the dataset is only read.

1. **`pack`:** for each `import/pdfs/<dept>/<YYYY-MM>/` with PDFs, the month's zip is brought into
   `LFS/mahGRs/pdfs/<dept>/` (`hf download --include "pdfs/<dept>/<YYYY-MM>.zip"`, when the files list names that
   month); the PDFs it lacks are added as stored members, names sorted, times fixed; members already there are never
   rewritten nor replaced; `<dept>_files.txt` rewritten from the zips.
2. **One writer:** the dataset's `<dept>_files.txt` is downloaded again and compared with the one `pack` started
   from; if another writer changed it, the push stops.
3. **`hf upload`** of the changed zips and files lists, then the infos, in commits of under 100 files (one
   `hf upload` a department; `hf upload-large-folder` if a commit would hold more).
4. **`hfinfo`** sets hfinfo from the files lists now on the dataset: a member listed is `success` (`path` the zip,
   `member`, `size`); only then are its PDFs removed from `import/pdfs/`.

### 5.5 `wayback`

For each record in scope without a Wayback copy: the availability API first, and a snapshot of the source URL
already there is recorded and not saved again. Otherwise Save Page Now 2: the job's id kept as `status: pending`,
polled within the run and on the next run, until `success` or `failed`. Its own back-off, as the Wayback Machine is
the slowest and most often down.

### 5.6 `archive`

For each record in scope:

1. **No item yet** (looked up on archive.org first; an item that exists is only recorded): created with the PDF, from
   the local copy (always here until stage 3) or its month zip (§5.7), and the metadata: title, department, GR date, unique code, source URL, and the
   Wayback URL **if waybackinfo has one**; otherwise without, `wayback_url_added: false`. The daily job never waits
   for the Wayback Machine.
2. **An item without the Wayback URL, which waybackinfo now has:** the item's metadata updated, the PDF not uploaded
   again; `wayback_url_added: true`.

### 5.7 The GRs already on HuggingFace

153,571 PDFs are in the dataset's month zips (§2). For each of them:

* **Known from the files lists,** not from the infos: `make pull` fetches every `<dept>_files.txt` (34 small files,
  no zip), and `hfinfo` marks each listed member `success`. A GR listed is known whatever its other infos say.
* **Never downloaded from the portal again:** `register` does not put a GR with hfinfo `success` in `pdfs.txt`, and
  `crawl`'s known-page stop counts it as known.
* **Never uploaded to HuggingFace again:** `pack` adds only the members a zip lacks; a zip's existing members are not
  rewritten, so an unchanged month packs to the same bytes and `hf upload` sends nothing for it.
* **archive.org and the Wayback Machine still checked:** the Wayback Machine needs only the source URL. archive.org
  needs the PDF: taken from its month zip, fetched with `hf download --include "pdfs/<dept>/<YYYY-MM>.zip"` into
  `LFS/mahGRs/`, read without unpacking the rest, and the zip deleted when its month is done. In stages 1 and 2 this
  concerns the GRs from June 1, 2025 already on HuggingFace (about 11,000, most already on archive.org); older ones are
  the weekly job's, newest first.
* **A GR in a files list and also downloaded here** (listed again, or downloaded before a pull): the local copy is
  removed by `pack`, the zip's member kept.

## 6. The infos: six kinds

`infos/<dept>/<kind>/<YYYY>.jsonl`, one line a GR, joined by `record_key`; every GR has a line in every kind from
`register` on. The old `uploadinfos` is split into four, so that each program writes only its own files and two jobs
can run their parts without touching each other's (§8.2).

Every line has `record_key`, `status`, `attempts`, `error`, `next_attempt_after_utc`, `updated_at_utc`. `status` is
one of `not_attempted`, `pending` (Wayback only), `success`, `failed`.

| Kind | Written by | Its own fields |
|---|---|---|
| `urlinfos` | register | `unique_code`, `title`, `department_listed`, `department_code`, `listed_in`, `gr_date`, `source_url`, `first_seen_crawl_date`, `last_seen_crawl_date`, `first_seen_run`, `created_at_utc` (no `status`) |
| `downloadinfos` | download | `http_status`, `size`, `sha256`, `downloaded_at_utc` |
| `pdfinfos` | pdfinfo | as now: `file_size`, `page_count`, `pages_with_images`, `fonts`, `language`… |
| `hfinfos` | push | `path` (the zip), `member`, `size`, `commit`, `pushed_at_utc` |
| `waybackinfos` | wayback | `url`, `content_url`, `archive_time`, `sha1`, `length`, `mimetype`, `status_code`, `job_id` (while pending), `found_existing` |
| `archiveinfos` | archive | `identifier`, `url`, `wayback_url_added`, `uploaded_at_utc`, `metadata_updated_at_utc`, `found_existing` |

No field sums up others (§N25): no `state`. The README's table counts each kind's `status` by department.

**No combined `uploadinfos` for now.** `template.mahdept`'s `make import` makes `sources.json` from the dataset's
urlinfos and `uploadinfos`; the old `uploadinfos` stay on the dataset as they are (up to February 5, 2026), and the
template is not changed now (D2).

## 7. Failure: what may go wrong, and what happens

### 7.1 A record
* **Attempts and back-off:** each failure adds to `attempts` and sets `next_attempt_after_utc` (1 h, 6 h, 1 d, 3 d,
  7 d…). A program skips a record until then, and past its kind's threshold (`settings.yml`: download 5, push 5,
  archive 5, wayback 10) unless `RETRY=1`. The weekly job sets `RETRY=1` for the fast part.
* **One record never stops a run:** its error is recorded and the run goes on.

### 7.2 A service
* **Timeouts** on every request; **retries** with back-off within a run for errors that pass (timeouts, 429, 5xx).
* **The circuit breaker:** after `K` failures in a row (`settings.yml`, default 10) a program takes the service as
  down, stops, records `circuit_open` in its run log and exits 0, so the next steps still run; a 429's `Retry-After`
  is obeyed.

### 7.3 A run
* **Stopped at any point** (the 6-hour limit, a crash, a cancel): infos are written atomically (a temporary file
  renamed) and flushed every 50 records or 2 minutes, so a run loses at most what it did since; a `.part` file is
  never taken for a PDF; a record is `success` only after its service said so.
* **Budgets:** `--stop-by` and `--budget`: no new record is started after the time; each job's budget leaves 20
  minutes for `push_infos` and the commit.
* **Every job ends by saving:** `push_infos` and `status` run even when an earlier step failed (`if: always()`).
* **One run at a time:** both workflows share one concurrency group, never cancelling a run in progress; the daily job
  does not run on Sunday, the weekly job's day.

### 7.4 `make check`: the services are the truth
* hfinfo `success` ⇔ the member is in `<dept>_files.txt` with the same size; a difference is set right in hfinfo.
* archiveinfo `success` ⇔ the item exists (sampled daily, all weekly); waybackinfo `success` ⇔ a snapshot exists.
* every record has a line in all six kinds, in the same department and year; no code twice; no `unknown` department.
* the counts by department and month: listed, downloaded, on HuggingFace, on archive.org, on the Wayback Machine.

## 8. The jobs

The jobs start at stage 4 (§10), once HuggingFace, archive.org and the Wayback Machine agree with the infos.

### 8.1 Daily: Monday to Saturday, 21:47 IST (`cron: "17 16 * * 1-6"`, UTC)

| Step | Program | Scope | Budget |
|---|---|---|---|
| 1 | `pull` | files lists; infos of this year and last | |
| 2 | `crawl` | the last 7 days, `STOP_KNOWN=2` | 30 min |
| 3 | `register`, `download`, `pdfinfo`, `push` | what the crawl found | 60 min |
| 4 | `wayback` | `SCOPE=new`: the GRs downloaded today | 45 min |
| 5 | `archive` | `SCOPE=new`: the GRs downloaded today, with the Wayback URL when step 4 got one | 45 min |
| 6 | `push_infos`, `status`, commit | always | |

Steps 1 to 3 are the job's purpose: the day's PDFs on HuggingFace within the first hour. Steps 4 and 5 continue on
error.

### 8.2 Weekly: Sunday, three jobs in a row (from 05:43 IST, `cron: "13 0 * * 0"`, UTC)

| Job | Make | Scope | Budget |
|---|---|---|---|
| `fast` | `weekly_fast` | the last 60 days, the known-page stop off; failed downloads and pushes retried; `check` of hfinfos against the files lists | 2 h |
| `wayback` | `weekly_wayback` | every record without a Wayback copy, newest first; pending jobs polled | 5.5 h |
| `archive` | `weekly_archive` | every record without an item, newest first; then items without the Wayback URL that waybackinfo now has | 5.5 h |
| `report` | `check`, `status`, commit | always | |

Each job pulls the infos, runs, and pushes only its own kinds (`fast`: urlinfos, downloadinfos, pdfinfos, hfinfos;
`wayback`: waybackinfos; `archive`: archiveinfos), so a job that stops never overwrites another's files. The backlog
before June 2025 (138,438 GRs without a Wayback copy) is worked down a week at a time, newest first.

## 9. The old records (once)

**`make old_mahgetgr`:** `mahgetGR`'s `merged_fetch.json` into urlinfos (a GR not there yet; one already there gets
`listed_in` and `last_seen_crawl_date`), `wayback.json` into waybackinfos and `archive.json` into archiveinfos, where
they say more than the old infos. This gives the listing of June 1, 2025 to October 2, 2026 without crawling it: the
23,156 GRs of the window, the PDFs of those after February 5 not yet downloaded.

**`make old_infos`** also sets right two kinds of download outcome: 652 GRs on HuggingFace but marked not downloaded
become `success`; 4,079 marked downloaded but neither on HuggingFace nor kept become `not_attempted`, to download
again. The 10 GRs of `unknown` are given their department by their listed name (Home 1, Water Supply 8, Revenue 1).

**`make old_mah2024`:** see §2.2.

**Stage 0, run December 2** (`logs/check-stage0.md`): 172,210 records from `mahgetNewGRs` and 11,814 new from
`mahgetGR` (11,806 of 2026, 8 of 2020), 184,024 in all; every department name matched. For June 1, 2025 to October 2,
2026: 23,151 GRs, 11,345 on HuggingFace, 1,823 copied here from `mah2024`, 9,983 missing: 9,806 on archive.org,
112 on the Wayback Machine only, 65 on neither (the portal).

`make old_infos`: the dataset's `infos/<dept>/uploadinfos/` → `downloadinfos`, `hfinfos` (`path` the month zip,
`member` the PDF, from `<dept>_files.txt`: the files list decides `success`), `archiveinfos`, `waybackinfos`; `state`
dropped; urlinfos and pdfinfos copied as they are. Checked: 172,210 records in each kind, hfinfo `success` = the files
lists' 153,571 (§7.4). The old `uploadinfos` left on the dataset as they were (D2).

## 10. The stages: June 1, 2025 to the daily job

All on the Mac until stage 4. The dataset is only read (the files lists and the old infos, to know what is there)
until stage 3.

| Stage | Make | Does | Done when |
|---|---|---|---|
| 0 | `make stage0` | the old records in the six kinds, the PDFs `mah2024` has (§9); a person reviews `logs/check-stage0.md` | §9's counts; no problem in the check |
| 1 | `make stage1 SINCE=2025-06-01` | after `old_infos` and `old_mahgetgr`: the listing crawled from today back to October 1, 2026 (`STOP_KNOWN=0`; about 2,000 GRs, 200 pages), then on to June 1, 2025 only if the counts of §2.1 call for it; every GR not on HuggingFace and not here downloaded into `import/pdfs/<dept>/<YYYY-MM>/`; their PDF info. Run again every day or two while the later stages wait, so nothing published meanwhile is missed | each department's count by month: listed = downloaded or on HuggingFace; the counts for June 2025 to February 2026 match the old records' |
| 2 | `make stage2 SINCE=2025-06-01` | every GR of the window put on the Wayback Machine, then archive.org (with its Wayback URL where there is one, §5.6; the PDFs already on HuggingFace from their zips, §5.7) | waybackinfo and archiveinfo `success` (or past their thresholds, listed) for every GR of stage 1 |
| 3 | `make stage3` | once the departments are ready: the PDFs into their month zips and files lists, the six kinds of infos to the dataset; the local PDFs removed as each month is pushed | §7.4 in full: HuggingFace, archive.org and the Wayback Machine agree with the infos |
| 4 | the workflows | the daily and weekly jobs switched on (§8) | |

About 15,000 PDFs (5 GB) are kept on the Mac through stages 1 to 3, with the infos (D1).

## 11. Decisions

| # | Question | Proposed |
|---|---|---|
| D1 | The infos in git or on the dataset | Decided December 2: **in git**, as they were designed to be; copied to the dataset at each push from stage 3. The PDFs are never in git |
| D2 | The departments' repositories read `uploadinfos` (template.mahdept's `make import` and `sources.json`) | Decided December 2: the template is not changed now; the six kinds kept apart; no combined `uploadinfos` for now. To decide before stage 3: whether the departments need `uploadinfos` for the GRs after February 5, 2026 (`sources.json` may hold what they need) |
| D3 | The listing pages kept | Yes, `crawl/<YYYY-MM>.zip` on the dataset: small, and the evidence of what the portal listed and when |
| D4 | The 36/56 mix-up in the department list (English: 36 Marketing, 56 Textiles; Marathi the other way), and names on two codes | Decided December 2: the dropdown by code only (§5.1); the depts files' names for 36 and 56 corrected from the first GRs seen under each code |
| D5 | The 18,639 old GRs with no PDF on the dataset | After stage 3: `register` takes them from the old infos into `pdfs.txt`; downloaded from the GR site; a GR it no longer serves listed for a person |

## 12. Next steps (December 2)

`mah2024` is finishing its downloads; then, in order:

### First: the PDFs brought in, the records committed, HuggingFace confirmed
1. `make old_mah2024`: the PDFs `mah2024` added since stage 0 copied into `import/pdfs/`.
2. The first commit: the code, `config/`, `import/infos/` (the records), `SPEC.md`. `import/pdfs/` and `import/crawl/`
   are ignored.
3. `make pull`, the files lists only (`hf download --include "pdfs/*/*_files.txt"`, 34 small files, no zip), and
   `hfinfo`: a GR is on HuggingFace when its month's files list names it, whatever the old records say (the 6
   without a path settled).
4. `make check`: the true gap up to October 2, 2026, for a person to review; the records committed again.

### Second: the gap filled from the GR site
1. `download.py` (§5.3): the GRs `make check` lists as missing, from the GR site only; resumable; on the Mac.
2. `pdfinfo.py`: every PDF here read (pages, images, fonts, language), as `mahgetNewGRs`'s `pdf_info_job.py` did.
3. `make check`: done when no GR of June 1, 2025 to October 2, 2026 is missing but those the site no longer
   serves, listed for a person. The records committed.

### Third: the crawl, today back to October 1, 2026
1. `crawl.py` and `parse.py` (§5.1, §5.2), from `mahgetGR`'s `fetch_date_site.py`: the default listing and Next,
   no date fields; `parse.py` tested on `mahgetGR`'s saved pages.
2. A trial of 2 or 3 pages: the listing starts at today's GRs, its department names are in `names_listed`.
3. The crawl to October 1 (about 2,000 GRs, 200 pages), `register`, `download` and `pdfinfo` of the new GRs; the
   records committed.

### Later
The long crawl to June 1, 2025, pages only, to confirm nothing is missing; `wayback` and `archive` for the GRs
without them (stage 2); the push to HuggingFace when the departments are ready (stage 3); the daily and weekly jobs.

