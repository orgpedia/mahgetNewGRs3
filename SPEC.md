# mahgetNewGRs3: the Maharashtra GR crawler

**Version:** 0.34 (January 2, 2027: the GRs dated 2027 kept together under `mahgr2027`, §5.2). 0.33 (December 27, 2026). Every program built; the jobs (§8) run, started by hand since December 17
(§8.1); the stages in §10.
0.33: **the new GR site.** About December 24, 2026 the portal became https://gr.maharashtra.gov.in/gr (the old listing
URL sends there): a plain page of 10 GRs, paged by `/gr?page=N`, every GR in one listing back to 1874 (181,218 on
December 27), the language a cookie, the PDF at `/gr/<code>/mr` and, for most GRs before December 24, `/gr/<code>/en`
(the same file). The Playwright crawl failed on it (December 25: 0 rows, the job green). `crawl` is now plain HTTP, one
session a language, no browser (§5.1); it exits with 1 when it stops on an error, so the job shows it (§7.3); the
date windows (`crawl_dates`), `recon` and `install_browser` are gone, and `crawl_both` reads the whole listing.
**Ours kept:** for a GR we hold, `register` keeps our titles, department names, links and department, takes only what
we lack, and writes where the site differs to the run's `differs.tsv` (the new site has some titles broken and many
department names changed, §5.2); a longer code the new site shows for an older GR is that GR, never a new one
(`known_key`, `unique_code_site`, §5.2). The new site's 55 department names in both languages in the depts files (none
left undecided); Marketing and Textiles by the code's digits in Marathi too. `download` tries the new site's links
(§5.3). Found December 27 and not ours to mend: GRs of December 11 to 23 are not on the new site (we hold them all),
and the PDFs of about 23,700 older GRs (codes not 18 plain digits) answer 404 at their old links and their new ones.
0.32: the schedule off since December 17: its lines commented out in the workflow, every run started by hand (§8.1).
The jobs' crawl in English and Marathi (`CRAWL_LANGS=en,mr`, §5.1): from December 11 they read English only, so
the 650 GRs they found had no Marathi title.
`hfinfo` (December 19): a GR `packed` whose zip here does not hold it (packed on another runner or machine, never
pushed) goes back to what the files lists say, so `download` and `hf_zip` take it again; `make import` sets aside as
`.stale` the zips here that the dataset's fresh indexes no longer describe (`stale_zips`), so `hf_zip` fetches the
dataset's and `check_lfs` does not stop the push on them. The spec brought to the code: `download` checks each file as
it comes and keeps no empty or corrupt one, and `pdfinfo` only measures (§5.3, §5.4); archive.org takes no empty or
corrupt PDF and gets the PDFs on HuggingFace from whole month zips (§5.6); no `import/pdfs.txt` (§3.1, §5.2); the
pause 1 second (§5.1); each job its own concurrency group (§7.3).
0.31: one writer, for real (§5.4): a CI run 20 hours late pushed at 07:29 UTC on December 16, and a `make push_hf`
from a Mac at 07:53, made from lists fetched before, uploaded every index over it (13 GRs' bookkeeping lost; their
PDFs safe; put back by `onetime/reindex.py` from the zips themselves). Now `make import` records the lists' and
indexes' SHA-1s (`LFS/mahGRs/import-manifest.tsv`), `push_hf` fetches them again just before uploading and stops if
any differ, and uploads only the lists and indexes hf_zip changed. Each run says its slot and how late GitHub started it.
0.30: `make snapshot` and `make snapshot_compare` (§5.8): every six months, what the site lists in one write-once
gzipped file from a full crawl's runs, and that file against the infos, a report only.
0.29: once, by a person's decision, an exception to import.md §I7 rule 8 (sources only from the publisher): the 5,869
GRs on archive.org and nowhere else (all but 8 of 2022-2023; the GR site answers 404) copied from archive.org
(`onetime/from_archive.py`, run by hand, no make target): `fetch` (a day or more) into `import/from_archive/` only,
each checked against archive.org's SHA-1 and as `download` checks a file, nothing written in the infos, so it runs
beside the nightly job; then `record`, once, moves them into `import/pdfs/` and writes downloadinfos (`source:
archive.org`, a note) in one save; then `make push_hf` as for any download.
0.28: a GR whose last answer was a 404 is not tried again after 3 tries (`download_404_attempts`, §5.3, §7.5): 12,172
of the 15,130 such GRs stop at once. The weekend's job still tries those of its 21 days (`MAX_ATTEMPTS=13`).
0.27: the jobs (§8) as built: one workflow `mahgrs.yml`, `fetch` then `archive`, Monday to Saturday 21:07 IST and
Saturday and Sunday 09:07 IST; Wayback by hand; `daily_archive`, `weekly_archive`, `hf_squash` (the dataset's history
squashed on weekends), `ci_commit`; `make import` fetches the indexes too, and `hf_zip` stops if an index is missing
(a fresh runner would have replaced a department's whole index with one zip's). Builds on `import.md` 1.3.
0.26: brought to `import.md` 1.2 (orgpedia/doc, `specs/import.md`), which it now builds on: everything under
`import/` (`import/config/`, `import/src/mahgetgrs_import/`, `import/tests/`, `import/logs/`, `import/makefile`, included
by the top makefile); the package and its command `mahgetgrs_import`, Python 3.12; the targets the story's (`import`,
`crawl` with `register`, `download` with `pdfinfo`, `publish`: `push_hf`, `push_wayback`, `push_archive`;
`archive_metadata`, `backfill WHAT=`, `status`, `daily`, `weekly`); `settings.yml` in blocks; `register` writes
urlinfos only and no line means `not_attempted`; `download` checks each file as it comes and keeps no empty or
corrupt one; `pdfinfo` measures only; hfinfo `to_remove` a status; `record_date` (the GR date that filed it) and
`gr_date` the site's (no more `gr_date_site`); `first_seen_utc`, `last_seen_utc`, `listed`; `fill_missing` retired.
The infos converted once (`make to_import_1_2`, December 8): 194,526 GRs; 36,838 hfinfos, 7,618 waybackinfos, 6,566
archiveinfos and 651 pdfinfos lines that said only `not_attempted` dropped; 71 `to_remove`; 74 `.invalid.pdf`
deleted. `push_hf` written, not run yet. Where the sections below give the old names, the makefile's are these.
0.25: `make check_lfs` (LFS/mahGRs checked before a push, import/logs/check-lfs.md). archive.org: empty or corrupt PDFs are
`skipped`, never uploaded (one goes up once a good PDF comes); a file archive.org refuses is `rejected` at once, final;
moved GRs' items get their details written again (`metadata_stale`); `make push_archive LOCAL_ONLY=1`. Statuses `packed`,
`rejected`, `skipped` known to `make check`.
0.24: `make hf_zip` built (§5.4): the valid PDFs here, GRs moved between departments, and the ten loose files of
`pdfs/unknown/2025-05/` into their month zips in `LFS/mahGRs`; files lists and byte indexes written again; read back
and checked; `to_upload.txt`, `to_delete.txt`; hfinfo `packed` until the push (`on_hf` false; `hfinfo` leaves it).
`make import` refuses while `to_upload.txt` lists anything (it would overwrite them).
0.23: filing and keys, from the two-language crawls (§5.2, "Departments and keys"): the portal's English department
names with their notes; Marketing and Textiles settled by the code's last two digits (the site swaps their English
labels); Marathi wins when a GR's two rows disagree; one code, two GRs: a numeric suffix; name-codes from
`import/config/name_codes.yml`; `gr_date_site`; `refile_by_code` for the 45 GRs filed by the swapped labels.
0.22: Part 2 without a captcha (`make crawl_dates`, `--from-date/--to-date`): the dates typed on page 1 (DD/MM/YYYY,
"GR Issued Date"), then Next (they apply), then Previous (page 1 of the window); never the Search button. Every row
checked to be in the window. Found by the recon of December 5: 1950-1960 181 GRs, January 2015 528, 2001-2020 85,033.
0.21: the crawl in both languages (`--langs en,mr`, `make crawl_both`: the listing back to December 7, 2023, ~5,500
page pairs, no captcha), one browser context a language in step; a page reached by its number (Page No. + Go) for
`--start-page`, `--resume <run>` (from the last page finished, read again) and when Next fails; `state.json` after
every page; `pause_seconds` exactly 1. `register` takes English first and keeps the latest listing's `_en`/`_mr`.
`make recon`: a visible browser saving every page, for the search form (dates + captcha, April 11, 1908 on, 194,756
orders): Part 2, to be built from what it shows.
0.20: stage 2's crawl read the listing in Marathi (the English button is the mobile header's, hidden), so its 2,923
GRs went to `unknown`. Fixed: the crawler clicks it through the page and stops if the list is still Marathi;
`names_listed` has the portal's Marathi names (`make marathi_names`, from its Marathi department list; 36/56 are
swapped there, filed by meaning: वस्त्रोद्योग → mahtex2026, पणन → mahmkt2026); `make refile_unknown` moves the GRs and
their PDFs; urlinfos keep each listing's language as `title_en/_mr`, `department_listed_en/_mr`, `source_url_en/_mr`
(both used to match the GR's text), the main fields English.
0.19: `wayback.py` (Save Page Now 2, from cabsec2) and `archive.py` (archive.org first, the Wayback URL added after) built (§5.5, §5.6).
0.18: the download backfill built, `make backfill WHAT=download` (§8.4).
0.17: stage 2 built: `crawl.py` (Playwright), `parse.py`, `register.py`, `make stage2` (§4, §5.1, §5.2).
0.16: the weekly job looks back 3 weeks; GRs older than that with no PDF go to a download backfill job of their own, after stage 3 (§8.2, §8.4); 1b run (§10).
0.15: stage 1b downloads only, nothing uploaded nor committed until it is reviewed; corrected zips (the six renamed members, empty or corrupt members removed) prepared in `LFS/mahGRs/` and uploaded with every other HuggingFace write after stage 3 (§10).
0.14: `record_key` digits only, and a PDF always named `<record_key>.pdf`; the six 2012 GRs with names for codes given digit keys (§5.2).
0.13: stage 1b a department at a time, its whole index written at once (§10).
0.12: the stages in a new order: the infos fully in order (1a here, 1b HuggingFace) before the crawl and the jobs (§10).
0.11: pdfinfo with pypdfium2 only; `fonts[].type` dropped, 8-bit fonts spotted by name (§6.1).
0.10: pdfinfos in a new, smaller shape: pages, words, pages with images and with large images, fonts as a list
(§6.1).
0.9: `pdfinfo` runs in the same job right after `download`, and decides what may go to HuggingFace: a PDF it
cannot read is corrupt, is not pushed, and is downloaded again (§5.3, §5.4, §8).
0.8: three scenarios and their constraints (§1); a try a day, a second go within it, limits a service in
`import/config/settings.yml` (§7.1, §7.5); empty and corrupt files kept for archive.org, never on HuggingFace (§5.3); the
byte index for range requests (§5.4); SHA-1 in base32 everywhere (§6); the jobs in three and four parts, the PDFs
between them as artifacts, never in git (§8).
0.7: the infos in git, never the PDFs (§3.2, D1); PDFs downloaded from the GR site only, not from archive.org or
the Wayback Machine (§5.3); the next steps (§12).
0.6: `mah2024` as a source of PDFs (§2.2); stage 0, the old records and PDFs brought here, built and run (§9, §10);
`mahgetGR` holds no PDFs.
0.5: what `mahgetGR` holds (§2.1): its listing to October 2, 2026, its Wayback and archive.org records, the date
filter's 2020 rows from October 2026; the listing's department names (§5.2); the crawl with Playwright (§5.1).
0.4: the package `import/src/mahgetgrs_import`; HuggingFace through the `hf` command line, no Python program of its own; no
combined `uploadinfos` for now; `import/` laid out as the dataset is (§3.1); the GRs already on HuggingFace (§5.7).
0.3: the portal's dropdown read by option code, never by name (§5.1); the combined `uploadinfos` kept for the
departments' template (§6); four stages, HuggingFace held back until the departments are ready (§10). 0.2: the
listing crawled whole, six kinds of info, the two jobs. 0.1 was `PLAN.md`.
**Replaces** `mahgetNewGRs` as the crawler of `gr.maharashtra.gov.in` and the one writer of `pdfs/`, `infos/` and
`crawl/` in the dataset `Orgpedia/mahGRs`. `mahgetNewGRs` is frozen: its schedule off; its records, up to February 5,
2026, carried over once (§9); its code the source of this repository's (§3.3).
**Builds on** `doc/specs/import.md` 1.2 (orgpedia/doc) for everything in `import/`. **Follows** `doc/specs/docflow.md`
Part N (§N22–§N34) and `doc/specs/mahgrs.md` §W6, §W9, except where this spec says.

---

## 1. Three scenarios, and the constraints they share

### 1.1 The scenarios

| # | Scenario | When | What |
|---|---|---|---|
| 1 | **Setup** | once, now (stages 0 to 4, §10) | every GR from June 1, 2025 listed, downloaded, and on HuggingFace, archive.org and the Wayback Machine; the infos right; then the jobs switched on |
| 2 | **Daily** | Monday to Saturday, 21:07 IST (§8.1; started by hand while the schedule is off) | the last 7 days: the new GRs crawled, downloaded and on HuggingFace within the hour; archive.org for the day's downloads only, a job of its own after |
| 3 | **Weekly** | Saturday and Sunday, 09:07 IST (§8.1; started by hand while the schedule is off) | the last 3 weeks, and whatever the week missed: every retry left; the dataset's history squashed; up to 5 hours of the archive.org backlog |

### 1.2 The constraints

1. **No PDF in git, ever,** not even for a night. Between jobs, and on a night HuggingFace fails, PDFs travel as
   GitHub Actions artifacts (§8.3).
2. **HuggingFace first and fast:** the departments' repositories start only once a GR's PDF is in its month's zip.
   The daily job downloads and pushes before anything else.
3. **A night HuggingFace fails loses nothing:** that night's PDFs are kept as an artifact, and the next run pushes them.
4. **A PDF not given up on lightly:** a GR is tried once a day, a second go within the try, until it has had
   `download_attempts` tries (10, §7.5).
5. **Only good PDFs on HuggingFace:** `download` checks every file as it comes (a PDF must open and have a page);
   an empty or corrupt one is not kept, so it goes neither to HuggingFace nor to archive.org (the Wayback Machine
   takes whatever the site serves); it is downloaded again until a good one comes (§5.3).
6. **archive.org and the Wayback Machine may lag:** the daily job sends them only the day's downloads, so as not to
   load them on weekdays; everything else is Sunday's. An upload days after the download is normal.
7. **A GitHub job stops at 6 hours,** and the Wayback Machine is slow: each service has its own job and time budget.
8. **Simple over clever:** rules that hold when anything fails (§7), and settings a person can read in a hurry (§7.5).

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
  pyproject.toml, uv.lock        the package `mahgetgrs_import`, Python 3.12 (.python-version), run with uv
  .env.example                   HF_TOKEN, IA_ACCESS_KEY, IA_SECRET_KEY (the real .env is not in git)
  .gitignore                     import/pdfs/, import/crawl/, LFS/, import/logs/, .env, caches (import/infos/ is in git)
  config/
    depts.yml                    the 33 departments: form_option (the portal's code, the key, §5.1), name_en,
    depts-new.yml                the 20 departments of June 24, 2026     portal_until/from, split_*, masthead…
    settings.yml                 the limits of tries (§7.5), windows, pauses, budgets, artifacts' retention
  import/src/mahgetgrs_import/
    __init__.py
    cli.py                       `mahgetgrs_import <program> [options]`: one subcommand a program, the same options everywhere
    crawl.py                     the listing: page 1, then Next, saving each page as fetched; the stop rules (§5.1)
    parse.py                     a saved page → rows: unique code, department (option code), GR date, title, PDF URL
    register.py                  rows → urlinfos (new GRs, last seen); urlinfos only (no line in a kind: not_attempted)
    download.py                  the GRs the infos say lack a PDF → import/pdfs/<dept>/<YYYY-MM>/; downloadinfos
    pdfinfo.py                   PDFs → pdfinfos (pages, images, fonts, scripts, language)
    hf_zip.py                      import/pdfs/<dept>/<YYYY-MM>/ → LFS/mahGRs/pdfs/<dept>/<YYYY-MM>.zip and <dept>_files.txt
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
      runlog.py                  import/logs/<run_id>.jsonl: a line a record and outcome
    onetime/
      import_old_infos.py        the old infos → the six kinds (§9)
      import_mahgetgr.py         mahgetGR's listing, Wayback and archive.org records → the six kinds (§9)
  tests/
    fixtures/                    saved listing pages (page 1, a middle page, the last), a PDF, infos
    test_parse.py, test_crawl_stop.py, test_depts.py, test_infos.py, test_zips.py, test_retry.py
  .github/workflows/
    mahgrs.yml                   fetch, then archive: Monday to Saturday, and the weekend (§8)

  import/                        laid out as the dataset is, a folder where the dataset has a zip
    crawl/<run_id>/              a crawl: page-0001.html…, rows.jsonl, run.json             not in git
    pdfs/<dept>/<YYYY-MM>/<record_key>.pdf      downloaded, kept until in their zip        never in git
    infos/<dept>/<kind>/<YYYY>.jsonl            the six kinds (§6), the dataset's paths   in git
  LFS/mahGRs/                    not in git: the dataset's local copy, written only by `hf download` and hf_zip.py
    pdfs/<dept>/<YYYY-MM>.zip, pdfs/<dept>/<dept>_files.txt, pdfs/<dept>/<dept>_index.tsv (§5.4),
    infos/<dept>/<kind>/<YYYY>.jsonl, crawl/<YYYY-MM>.zip
  import/logs/                          not in git: import/logs/<run_id>.jsonl

**`import/` and the dataset have the same paths:** `import/pdfs/<dept>/<YYYY-MM>/` is packed into
`pdfs/<dept>/<YYYY-MM>.zip`; `import/infos/<dept>/<kind>/<YYYY>.jsonl` is
`infos/<dept>/<kind>/<YYYY>.jsonl` (for instance `infos/mahadmin/pdfinfos/1950.jsonl`), copied as it is;
`import/crawl/<run_id>/` goes into `crawl/<YYYY-MM>.zip`. A path is never translated between the two.
```

`<run_id>` is `<YYYY-MM-DD>T<HHMM>-<job>` (`2026-12-02T2147-stage1`). `<dept>` is a code of `import/config/depts*.yml`, or
`unknown`.

### 3.2 What is in git and what on the dataset

| | Git | Dataset (`Orgpedia/mahGRs`) |
|---|---|---|
| code, config, tests, workflows, README with its status table | yes | |
| PDFs | **never** (`import/pdfs/` ignored); between jobs, GitHub Actions artifacts (§8.3) | `pdfs/<dept>/<YYYY-MM>.zip`, `<dept>_files.txt`, `<dept>_index.tsv` |
| infos (§6) | `import/infos/<dept>/<kind>/<YYYY>.jsonl`: text, made to be committed (8,670 files, 474 MB, none over 20 MB on December 2) | `infos/<dept>/<kind>/<YYYY>.jsonl`, copied from git at each push (stage 3 on) |
| listing pages as fetched | | `crawl/<YYYY-MM>.zip`, a month of runs a zip (D3) |
| logs | | |

### 3.3 The code it starts from

| Here | From `mahgetNewGRs/import/src/` |
|---|---|
| `crawl.py`, `parse.py` | `mahgetGR/import/src/fetch_date_site.py` (Playwright through `traverser`: the listing, Next, the table); plain HTTP since 0.33 (§5.1) |
| `register.py` | `gr_site_job.py` (unique code from the URL, dates, the known-page stop) |
| `download.py` | `download_pdf_job.py` |
| `pdfinfo.py` | `pdf_info_job.py` |
| `hf_zip.py`, `hfinfo.py`, the makefile's `hf` commands | `sync_hf_job.py`, `import_pdf_job.py`, `merge_hf_dataset.py` (the rest of them is the `hf` command line's) |
| `wayback.py` | `wayback_job.py` |
| `archive.py` | `archive_job.py` (its metadata recovery too) |
| `lib/infos.py` | `info_store.py` (without `ledger_engine.py`, `state`, `grinfo`) |
| `lib/depts.py` | `department_codes.py`, by the depts files |
| `check.py`, `status.py` | `validate_ledger.py`, `readme_status.py` |
| `onetime/import_mahgetgr.py` | `mahgetGR/import/documents/{merged_fetch,wayback,archive}.json` (§9) |

## 4. Make commands

Variables: `SINCE=<YYYY-MM-DD>` or `DAYS=<n>` (the window), `DEPT=<code>` (one department, the programs after the
crawl), `MAX=<n>` (records), `STOP_BY=<HH:MM>` (UTC), `BUDGET=<minutes>`, `SCOPE=new|all` (§8), `MAX_ATTEMPTS=<n>`
(this run's limit of tries in place of `import/config/settings.yml`'s, §7.5), `VERBOSE=1`.

| Command | Does |
|---|---|
| `make install` | `uv sync` |
| `make test` | the tests |
| `make import` | `hf download Orgpedia/mahGRs --repo-type dataset --local-dir LFS/mahGRs --include "pdfs/*/*_files.txt" "infos/*"`; the infos copied into `import/infos/`; `hfinfo` |
| `make stage2` | §10 stage 2: `crawl --since 2026-10-01`, `register`, `download`, `pdfinfo` |
| `make crawl DAYS=7` | the listing from page 1 until the stop rules (§5.1); pages and rows in `import/crawl/<run_id>/`; then `register`; fails if the crawl stopped on an error |
| `make crawl_both` | the whole listing in both languages, page 1 to the last (about 18,100 page pairs, 10 to 13 hours); `RESUME=`, `BUDGET=`, `MAX_PAGES=` |
| `make register` | the last crawl's rows into urlinfos (urlinfos only: no line in another kind means `not_attempted`) |
| `make download` | the missing PDFs from the GR site, a try a GR a day (§5.3); downloadinfos |
| `make pdfinfo` | pdfinfos of the PDFs downloaded and not yet read; the check before `push` (§5.3) |
| `make hf_zip` | the PDFs of `import/pdfs/` into their month zips in `LFS/mahGRs/` (each zip fetched first with `hf download` if it is on the dataset and not here), the files lists rewritten |
| `make push_hf` | `hf_zip`; the one-writer check (§5.4); `hf upload` of the changed zips, files lists and infos; `hfinfo`; the pushed PDFs removed from `import/` |
| `make push_wayback SCOPE=new` | Wayback copies (§5.5); waybackinfos. `CHECK=1`: the Wayback index asked first |
| `make push_archive SCOPE=new` | archive.org items (§5.6): upload, replace bad files; the zips of GRs only on HuggingFace fetched first; archiveinfos |
| `make archive_metadata` | the Wayback URL added to archive.org items that lack it (§5.6) |
| `make push_infos KINDS=…` | `hf upload` of only the named kinds' infos (a job that touched only those) |
| `make check` | §7.4; a report in `import/logs/`, a failure exit if anything is wrong |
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

Each program also runs alone: `uv run mahgetgrs_import download --dept mahfin --max 50 --verbose`.

**HuggingFace only through the `hf` command line** (`huggingface_hub`'s CLI, pinned in `uv.lock`): `hf download`
and `hf upload` are called from the makefile, with `--include` patterns, `--repo-type dataset`, and the dataset's
own paths on both sides. No Python program talks to HuggingFace; `hf_zip.py` and `hfinfo.py` only read and write files.

## 5. The programs

### 5.1 `crawl`: the listing, all departments together

**The new site** (0.33, December 27, 2026): https://gr.maharashtra.gov.in/gr, a server-built page of 10 GRs, the
newest GR date first, every GR in one listing back to 1874 (181,218 GRs, 18,122 pages on December 27), paged by
`/gr?page=N`. It is read **with plain HTTP requests** (`requests`, no browser), **without filtering by department**
and **without the search fields** (department, dates, code and words all ask for a captcha, and are never used): page
1, then page 2, page after page. **A pause before each request** (`pause_seconds`, §7.5: exactly 1 second), a
timeout (`timeout_seconds`), and a request that fails tried again after `second_go_pause_seconds`, three tries in all.
The site is never pressed. The rows carry their department; the department is read from the row, not asked for.

**The language is a cookie,** set by `/lang?l=en` or `/lang?l=mr`: one session a language. Each page is checked: in
its language (`<html lang>`; the language set once more if not), the page number the site says it is, and a table on
it. The status line gives the total and the page count ("Total items: 1,81,218 · Page 1 of 18122"); Next is the link
with `rel="next"`; the department list is the form's `dept` select (55 departments, new option values: not ours,
which stay `form_option`). The PDF's links are on the row: `/gr/<code>/mr` always, `/gr/<code>/en` for most GRs before
December 24, 2026 (the same file); both listings give both.

**Both languages, in the jobs too** (0.32): the daily and weekly crawls read the listing in English and Marathi
(`--langs en,mr`, the makefile's `CRAWL_LANGS`), page N in English then in Marathi, so `register` gives every GR its
`title_mr` and `department_listed_mr` beside the English ones (§5.2), and the Marathi department wins where the two
disagree. The English pages decide when to stop. Each page is read twice. From December 11 to 22 the jobs read English
only: the 650 GRs they found have no Marathi fields until a crawl in both languages lists them again (December 27:
they are not on the new site). `CRAWL_LANGS=en` makes one run English only.

**Before 0.33** the old site (`/1145/Government-Resolutions`, ASP.NET) was read in a headless Chromium (Playwright,
clicking Next), its listing only back to December 7, 2023, and older GRs by GR-date windows typed on page 1
(`crawl_dates`). Its department dropdown had one name on more than one code: the depts files are keyed by its option
values (`form_option`), kept as they were, since keys and the Marketing/Textiles rule depend on them (§5.2).

It stops at the first of:

1. **A page whose every row is older than the window** (`DAYS`, or `SINCE`).
2. **`STOP_KNOWN` pages in a row whose every row is known** (default 2; 0 turns it off): known meaning the GR has an
   hfinfo `success`, or a downloadinfo `success` with its PDF here (stages 1 to 3 keep the PDFs here). The daily job
   uses it; the weekly job and stage 1 do not.
3. **The last page** (no Next).
4. **`MAX_PAGES`, or the time budget** (`BUDGET`): `RESUME=import/crawl/<run>` goes on from the last page finished.
5. **A failure:** a page that did not come after three tries, or not in its language (`error: …` in `run.json`), or no
   table on the first page. Its pages are kept and `register` takes them; `crawl` exits with 1, so `make crawl`, and
   the job, fail (§7.3).

Every page is saved as fetched (`page-NNNNN-<lang>.html`) before it is parsed, with `run.json` (the stop reason, the
total, the department lists in both languages) and `state.json` (the last page finished, for `RESUME=`). One request
at a time, a pause before each (`settings.yml`).

### 5.2 `parse` and `register`

**`record_key` is digits only,** and a PDF here is always `<record_key>.pdf` (no empty or corrupt file is kept, §5.3),
whatever the URL's file name holds: trailing dots (`<code>....pdf`), `…` (`%E2%80%A6`), spaces, Devanagari. The key
is, in order: the 16 to 22 digits of the GR's unique code, else of its PDF's URL; else the code itself when it is all
digits (six old GRs have 8 or 15, such as `19690821`, the site's own file names); else, for a code that is a name,
18 digits made from it: the GR date's `YYYYMMDD` and 10 digits of the code's SHA-1, the same every time.
`unique_code` keeps the portal's code as it is. `InfoStore` refuses a key that is not all digits, `download` names
files only by key, and `check` reports any file in `import/pdfs/` named otherwise.

**The six GRs of 2012 whose codes are names** (`make rekey_nondigit`, December 3; `former_record_key` keeps the old
key):

| Portal's code | record_key | Department, GR date |
|---|---|---|
| `rkvy` | `201211208936731625` | mahagri, 2012-11-20 |
| `ucode_422fd103b2e591a71fa8` | `201211192803342040` | mahfin, 2012-11-19 |
| `ucode_efea6ec85db6569c70d4` | `201211084893115282` | mahfin, 2012-11-08 |
| `GR_19.11` | `201211192067024520` | mahhea, 2012-11-19 |
| `Gr_13` | `201211091876595657` | mahplan, 2012-11-09 |
| `Mregs-clerk_in_Panchat_Samiti` | `201205154727041526` | mahplan, 2012-05-15 |

Their PDFs are in their zips on HuggingFace under the old names (`rkvy.pdf`): `hfinfo` finds such a member through
`unique_code`, and hfinfos' `member` gives the name in the zip. Decided December 3: stage 1b renames them
`<record_key>.pdf` in corrected zips (five: mahagri, mahfin, mahhea, mahplan of 2012-11, mahplan of 2012-05), uploaded
in 3b (§10).

`parse` reads each saved page into `rows.jsonl`: `sn` (the listing's own number), `department_listed` (the name as
the row shows it), `title`, `unique_code` (as the site writes it), `gr_date` (and `gr_date_listed`), `size_kb`,
`pdf_mr`, `pdf_en` (the PDF's links, §5.1), `source_url` (the Marathi link, else the English one), `page`,
`position`; the crawl adds `lang` and `fetched_at_utc`.

`register`, for each row:

| The row | Then |
|---|---|
| a new code | urlinfo written (no line in another kind: `not_attempted`); `download` takes it |
| known, its download not `success` | `last_seen_utc`; `download` takes it |
| known, downloaded (its PDF here) or pushed | `last_seen_utc` only |
| known, the site's title, department name or department not ours | **ours kept** (0.33); counted, and written to the run's `differs.tsv` (record_key, field, ours, the site's) |
| known, a field we lack (a GR found in English only, its Marathi) | taken from the row |
| known, under another code (the new site's longer code, or its dots dropped) | the GR we hold; `unique_code_site` |
| a department name not in the depts files | filed under `unknown`; reported; `make check` fails until it is added |
| the same code twice in a run | one record; reported |

**The department** is the option code the row belongs to, then our code from the depts files (§5.1). The table
gives the department by its name only, and in many spellings (§2.1): each depts entry has `names_listed`, every
spelling the table has used for it (filled first from `mahgetGR`'s 48,448 rows); for a name not there, the name is matched with the portal's note kept ("(Till 23-June-2026)",
"(From 24-June-2026)": it is what tells the old and new departments apart), spaces and `&amp;` normalised; a name
that is on two codes in the dropdown is never guessed: the row goes to `unknown` with both codes in `error`, and a
person decides (a `names_listed` entry in the depts file). A GR is filed by its department and by its `gr_date`:
infos by year, PDFs by month, as on the dataset; a GR with no date goes to `unknown`.

#### Departments and keys (December 7, 2026)

Found by the two-language crawls (the listing back to December 7, 2023, and the GR-date windows back to 1908):

* **Department names.** `names_listed` has the portal's names in both languages with their notes ("Finance Department
  (Till 23-June-2026)", "वित्त विभाग (२३ जून २०२६ पर्यंत)"), taken from its own department lists by option value
  (`make marathi_names`, `--lang en` for English): never guessed.
* **A code ends in its department's portal option** (`…17` Public Health, `…36` Textiles): 99.6% of 171,518 18-digit
  codes. The rest: about 400 end in `00` (no department in the code), others look like older numbering or GRs uploaded
  under one department and filed under another. A hint for the check report, never what files a GR, with one exception:
* **Marketing and Textiles.** The site's *English* labels for these two are swapped, in its list and in its rows (a GR
  on handloom weavers, `…36`, is "Marketing Department" in English and "वस्त्रोद्योग विभाग" in Marathi); the Marathi
  labels are right. Textiles is option 36, Marketing 56. Their English names are listed under both departments,
  ambiguous on purpose, and register settles them by the code's last two digits: right whether or not the site fixes
  its labels. The new site (0.33) labels a Textiles GR "पणन विभाग" in Marathi too: the Marathi names are on both
  departments as well, and the digits decide in either language. The 45 GRs mahgetGR filed by the swapped labels were moved once (`make refile_by_code`; keys unchanged;
  `moved_from_department`; their zips and archive.org items follow, `archiveinfos.metadata_stale`).
  Since December 24, 2026 the two endings are exchanged (Textiles 56, Marketing 36, by the GRs' own headings):
  `code_ending_since` in depts-new.yml. The GRs filed wrongly between then and January 2 are not moved by this.
* **A year kept together** (0.34). settings.yml's `year_folders: {"2027": mahgr2027}`: a new GR whose `record_date` is in
  the year has its infos (all six kinds), PDF and month zip under that folder, whatever its department:
  `infos/mahgr2027/<kind>/2027.jsonl`, `pdfs/mahgr2027/<YYYY-MM>.zip`. `department_code` stays its own department,
  `filed_under` is the folder. archive.org's item and its department are as before. A GR we already hold stays where it
  is; one dated 2026 but found in 2027 goes to its department; one of no known department waits under `unknown`.
* **Ours kept** (0.33, December 27, 2026). The new site's data was moved from the old one, not always well: about 2%
  of its titles are broken (a word moved from the start of the Marathi title to the end of the English one, after a
  comma: "…hectares,0" and "ते 100" for "0 ते 100"), and many department names changed (notes dropped, "Public Works
  Department (Till 23-June-2026)" now "Public Works Department"; Home and General Administration GRs of November 2026
  "Till 23-June-2026"; Marathi names respelled). Downstream (mahSearch, the department repositories) reads these
  fields, so a GR we hold keeps ours: its titles, department names, links, `department_code` and `listed_in`; a field
  it lacks is taken; a difference is counted and written to the run's `differs.tsv`, never to the infos. A GR listed
  once in a crawl under another department than ours is the GR we hold, not a second one (only two listings of a code
  in one crawl, or a second GR we already hold under its suffixed key, make one); a new GR is filed by the new site's
  names, all 55 in the depts files in both languages.
* **The new site's longer codes** (0.33). For many GRs before 2014 (codes of 15 to 17 digits, and some longer; about
  23,700 that are not 18 plain digits) the new site adds 4 or 5 digits to the code (`20110520105852001` is now
  `2011052010585200119438`), and lists a code with dots without them. `known_key` (`lib/infos.py`): a key of more than
  18 digits we do not hold is the GR we hold under its longest first digits (15 or more); a new GR's 18-digit code is
  never matched so. `register` records the site's code as `unique_code_site`; `unique_code` and the key stay. Their
  PDFs answer 404 at the new site's links as at the old ones (December 27).
* **Marathi wins.** If a GR's English and Marathi rows (the same code; for a code listed twice in a language, the same
  page and place too) name different departments, it is
  filed by the Marathi one, and the run's counts say so.
* **One code, two GRs.** The site lists a few codes under two departments, or twice in one department with a tail added
  after the digits (`…8217` and `…8217.........`; dots, `…`, `-`). Each listing is a GR: the one we had (or, for a code
  new to us, the one with the latest GR date, then the smaller option) keeps the plain key; another department's gets
  the key plus that department's two-digit option; another tail in the same department the key plus `00` and its
  number (dots, plus 50 if anything else; four digits, never equal to a department's suffix). `suffix_of`,
  `key_suffix`; `unique_code` keeps the site's code as it is. Keys are digits only, and keys already in the infos never
  change. A suffixed key equal to any key we hold or code a crawl saw, or a code later equal to a suffixed key, stops
  register: no collision, ever. December 7: 30 such GRs (29 in the date windows, 1 in the listing).
* **Name-codes.** GRs the site lists under a name, not a number (2012), take the key we gave them from
  `import/config/name_codes.yml` (the code as the site writes it now; the site respelled some, e.g. spaces for underscores).
* **The site's date.** For a GR we have, ours is kept (it decides the year file and the month zip); where the site shows
  another, it is recorded as `gr_date_site` (121 GRs, December 7).
* **The same code twice in one department, same link** (165 in the date windows): one GR; the first listing's titles in
  both languages are kept.

### 5.3 `download` and `pdfinfo`

**What is fetched:** each GR of the window (`--since`, default June 1, 2025; the daily job: the last 7 days) that
is not on HuggingFace and has no good PDF here, that has had fewer than `download_attempts` tries (§7.5;
`MAX_ATTEMPTS=13` for one run), and that has not been tried today. Newest first. A GR whose last answer was a 404 stops
sooner, after `download_404_attempts` tries (3) of any kind: the site has no such file. `MAX_ATTEMPTS` goes over that
limit too.

**A try,** at most one a GR a day, every try counted whatever its outcome:
1. The pause (`pause_seconds`, §7.5: exactly 1 second since December 5) before each request; then the URL as listed,
   then, on a 404 or a page that is not a file, the new site's `/gr/<record_key>/mr` and `/gr/<record_key>/en` (0.33:
   the old site's `/Site/Upload/…/English/<code>.pdf` links lead to `/gr/<code>/en`, which GRs since December 24
   lack; a link with dots leads to the listing page). The one that answered is kept as `url_fetched`.
2. If that fails, **one more go** after a short pause (30 seconds). The two are one try: `attempts` goes up by one.
3. **The file checked as it comes** (`lib/filecheck.py`; import.md 1.2 §I4a): its type from its first bytes, never
   from its name, then opened by type (a PDF with pypdfium2, and it must have a page): `pdf_check` is `valid`,
   `empty` (0 bytes) or `corrupt` (it does not open, or has no page). A valid file is saved as `<record_key>.pdf`
   (through `.part`; `.<ext>` with `format` for one that is not a PDF), `status: success`. An empty or corrupt one is
   **not kept**: `status: failed`, `error: empty` or `corrupt`, a failed try like any other (§7.1).
4. Recorded: `http_status`, `size`, `sha1` (§6), `pdf_check`, `downloaded_at_utc`.

**`pdfinfo`, in the same job, right after `download`:** it measures every PDF downloaded and not yet measured
(pypdfium2, §6.1): pages, words, images, fonts, in pdfinfos. It measures only: whether a PDF may go to HuggingFace was
decided by `download`'s check (`pdf_check: valid`). A PDF it cannot measure is `failed` in pdfinfos only; its
download is left as it is.

No empty or corrupt file is kept here, so none goes to HuggingFace or archive.org (§5.6). The `.invalid.pdf` files of
before 0.26 were deleted (December 8); `make check` reports any empty or corrupt file it finds here.

**Again tomorrow:** a failed try (an error, an empty or a corrupt file) is tried again the next day, until the GR
has had `download_attempts` tries; then `make check` lists it for a person. A good PDF that comes on a later try
goes to HuggingFace that night, and to archive.org (§5.6).

**Sources only from the GR site,** never from archive.org or the Wayback Machine (one exception, decided once: the
5,869 GRs copied from archive.org, 0.29).

### 5.4 `hf_zip` and `push` (HuggingFace)

Not run in stages 1 and 2 (§10): until stage 3 the PDFs stay in `import/pdfs/` and the dataset is only read.
**Only PDFs `download` found valid** are packed: downloadinfo `success` with `pdf_check: valid` (§5.3). A PDF here
without it is left, to be downloaded again.

1. **`hf_zip`:** for each `import/pdfs/<dept>/<YYYY-MM>/` with good PDFs, the month's zip is brought into
   `LFS/mahGRs/pdfs/<dept>/` (`hf download --include "pdfs/<dept>/<YYYY-MM>.zip"`, when the files list names that
   month); the PDFs it lacks are added as **stored** members, names sorted, times fixed; members already there are
   never rewritten nor replaced; `<dept>_files.txt` and `<dept>_index.tsv` rewritten from the zips.
2. **One writer:** the dataset's `<dept>_files.txt` is downloaded again and compared with the one `hf_zip` started
   from; if another writer changed it, the push stops.
3. **`hf upload`** of the changed zips, files lists and indexes, then the infos, in commits of under 100 files (one
   `hf upload` a department; `hf upload-large-folder` if a commit would hold more).
4. **`hfinfo`** sets hfinfo from the files lists now on the dataset: a member listed is `success` (`path` the zip,
   `member`, `size`, `sha1`); only then are its PDFs removed from `import/pdfs/`.
5. **If HuggingFace fails** (an upload that does not return, or the files list changed), nothing is lost: the PDFs
   stay, hfinfo is not `success`, and the job keeps them in its artifact (§8.3) for the next run to push.

**The byte index, `pdfs/<dept>/<dept>_index.tsv`:** one per department, beside `<dept>_files.txt`, written in the
same commit. It is written whole, from all the department's zips at once: first in stage 1b, then by every `hf_zip`
(which has the department's zips, or their member lists, to hand). A line a PDF:

```
zip                         member                     start     end       size    sha1
pdfs/mahfin/2026-03.zip     202603121530451207.pdf     1048576   1302455   253880  OXNIHN3R6IOLFJXW2DCEV2AEH6NK63TT
```

`start` and `end` are the first and last byte of the member's data in the zip (stored, so the bytes are the PDF's
own). One HTTP range request (`Range: bytes=start-end`) to the zip's URL on HuggingFace then gives a single PDF,
without the rest of the zip: anyone can use it (archive.org's job does not yet: it fetches whole zips, §5.6). The
files list stays as it is: the departments' template reads it.

### 5.5 `wayback`

**Built December 4** (`wayback.py`, from `cabsec2`'s): Save Page Now 2 by jobs. A capture is submitted and its
`job_id` saved at once (`status: pending`); at most `wayback_in_flight` (4) jobs open, each asked about until done; a
job still open at the end of a run is asked about by the next, never submitted again. `make push_wayback CHECK=1` asks the
Wayback index (CDX) first and records a capture with the same bytes (its digest is our SHA-1 in base32) as
`found_existing`. A 429 or Save Page Now's open-session limit is waited out, not counted as a try; its daily limit
stops submitting for the day.

For each GR in scope without a Wayback copy, fewer than `wayback_attempts` tries (§7.5): the availability API first,
and a snapshot of the source URL already there is recorded (`found_existing: true`) and not saved again. Otherwise
Save Page Now 2: the job's id kept as `job_id` with `status: pending`, polled within the run and by the next run,
until `success` or `failed`; `job_id` cleared then. The Wayback Machine takes the URL, not our file, so a GR whose
download was empty or corrupt is saved too. Scope: the daily job, the GRs downloaded that day; the weekly job, every
GR without a copy, newest first. Once a GR has a copy, later snapshots are the Wayback Machine's own business.

### 5.6 `archive`

**Built December 4** (`archive.py`, from `cabsec2`'s, with the GR items' identifier, collection and metadata of
`mahgetNewGRs`). **archive.org first, the Wayback URL after:** `make push_archive` uploads, with the Wayback URL when there
is one and never waiting for it; `make archive_metadata` later writes only `wayback_url` to the items that lack it,
nothing else of an old item touched. Wayback and archive.org may run at the same time as each other and as
`download`: each writes only its own kind.

For each GR in scope, fewer than `archive_attempts` tries (§7.5), after the Wayback job (its URLs read from the
committed waybackinfos):

1. **No item yet** (looked up on archive.org first; an item that exists is only recorded): created with the PDF and
   the metadata: title, department, GR date, unique code, source URL, `pdf_check`, and the Wayback URL **if
   waybackinfo has one**; otherwise without, `wayback_url_added: false`. An empty or corrupt PDF is never uploaded
   (0.25): its archiveinfo is `skipped`, and it goes up once a good PDF has come. A file archive.org refuses is
   `rejected` at the first refusal, and not tried again.
2. **An item without the Wayback URL, which waybackinfo now has:** the metadata updated, the PDF not uploaded again;
   `wayback_url_added: true`.
3. **An item holding an empty or corrupt file, when a good PDF has come since:** the good PDF uploaded into the same
   item in its place; `pdf_replaced_at_utc`. Only old items hold one (uploaded before 0.25, by this repository or the
   old ones).

**Where its PDF comes from:** the job's artifact (§8.3), the day's PDFs; else, for a PDF already on HuggingFace, its
member in the month zip, the whole zip fetched into `LFS/mahGRs/` first (`push_archive --list-missing` names them;
the weekend's job fetches the newest 60 a run, §8.1). Never the GR site again. (The byte index, §5.4, would let one
range request fetch a single PDF; `push_archive` does not use it yet.)

### 5.7 The GRs already on HuggingFace

153,571 PDFs are in the dataset's month zips (§2). For each of them:

* **Known from the files lists,** not from the infos: `make import` fetches every `<dept>_files.txt` (34 small files,
  no zip), and `hfinfo` marks each listed member `success`. A GR listed is known whatever its other infos say.
* **Never downloaded from the portal again:** `download` skips a GR with hfinfo `success`, and
  `crawl`'s known-page stop counts it as known.
* **Never uploaded to HuggingFace again:** `hf_zip` adds only the members a zip lacks; a zip's existing members are not
  rewritten, so an unchanged month packs to the same bytes and `hf upload` sends nothing for it.
* **archive.org and the Wayback Machine still checked:** the Wayback Machine needs only the source URL. archive.org
  needs the PDF: taken from its month zip, fetched with `hf download --include "pdfs/<dept>/<YYYY-MM>.zip"` into
  `LFS/mahGRs/`, read without unpacking the rest, and the zip deleted when its month is done. In stages 1 and 2 this
  concerns the GRs from June 1, 2025 already on HuggingFace (about 11,000, most already on archive.org); older ones are
  the weekly job's, newest first.
* **A GR in a files list and also downloaded here** (listed again, or downloaded before a pull): the local copy is
  removed by `hf_zip`, the zip's member kept.

### 5.8 `snapshot` and `snapshot_compare`: the site, every six months

Every six months a full crawl (`crawl_both`: since 0.33 the whole listing, back to 1874, both languages) is made, not
to download, but to check that the infos still say what the site says.

* **`make snapshot RUNS="import/crawl/<run> ..."`** reads the runs' `rows.jsonl` and writes
  `import/snapshots/<YYYY-MM-DD>.jsonl.gz`, a line a GR the site listed, sorted by `record_key`, in urlinfos' words
  (`title_en`/`_mr`, `department_listed_en`/`_mr`, `source_url_en`/`_mr`, `gr_date`, `unique_code` as the site writes
  it, `department_code` by our rules), with `listings`, `runs`, and `seen_utc` (the listing page's fetch, to the
  second); and `<YYYY-MM-DD>.json` beside it (the runs, the GR dates covered, the counts). Keys are made exactly as
  `register` makes them, a run at a time, against the infos, which it only reads. **Write once:** a second snapshot of
  the same date is refused. December 2026's listing run alone: 54,785 GRs, 8.7 MB.
* **`make snapshot_compare [SNAPSHOT=…]`** (the newest by default) writes `import/logs/snapshot-<date>.md` and `.tsv`:
  on the site and not in the infos; in the infos and not on the site (only GRs within the dates the snapshot covers,
  known before its last page); and, for GRs in both, each field that differs. It changes nothing: a person decides,
  and a fix goes through `register` or a one-time program.

## 6. The infos: six kinds

`infos/<dept>/<kind>/<YYYY>.jsonl`, one line a GR, joined by `record_key`; every GR has a line in every kind from
`register` on. The old `uploadinfos` is split into four, so that each program writes only its own files and two jobs
can run their parts without touching each other's (§8.2).

Every line has `record_key`, `status`, `error`, `updated_at_utc`; every kind but pdfinfos (§6.1) also `attempts`
and `next_attempt_after_utc`. `status` is
one of `not_attempted`, `pending` (Wayback only), `success`, `failed`.

| Kind | Written by | Its own fields |
|---|---|---|
| `urlinfos` | register | `unique_code`, `title`, `department_listed`, `department_code`, `listed_in`, `gr_date`, `source_url`, `first_seen_crawl_date`, `last_seen_crawl_date`, `first_seen_run`, `created_at_utc` (no `status`); `unique_code_site` where the new site shows another code (0.33) |
| `downloadinfos` | download | `http_status`, `size`, `sha1`, `pdf_check` (`valid`, `empty`, `corrupt`), `url_fetched`, `downloaded_at_utc`, `source` |
| `pdfinfos` | pdfinfo | `page_count`, `word_count`, `pages_with_images`, `pages_with_large_images`, `fonts` (§6.1); no `attempts` |
| `hfinfos` | hfinfo | `path` (the zip), `member`, `size`, `sha1`, `commit`, `pushed_at_utc`, `checked_at_utc` |
| `waybackinfos` | wayback | `url` (the capture's page; its bytes are at the same URL with `id_` after the timestamp), `archive_time`, `sha1`, `length`, `mimetype`, `status_code`, `job_id` (while pending), `found_existing` |
| `archiveinfos` | archive | `identifier`, `url`, `sha1`, `pdf_check`, `wayback_url_added`, `uploaded_at_utc`, `metadata_updated_at_utc`, `pdf_replaced_at_utc`, `found_existing` |

**One hash everywhere: SHA-1, written in base32** (`OXNIHN3R6IOLFJXW2DCEV2AEH6NK63TT`), the form the Wayback Machine
gives and cannot change. archive.org's SHA-1 (hex) and the old records' (hex) are stored converted. So `check`
compares the same file on the three services with one field. SHA-1 here names public files and finds changed or
damaged copies; it is not a guard against forgery. (December 3: the 224 GRs with both an old SHA-1 and a Wayback
one all agree once converted.) `content_url` is dropped from waybackinfos: it is `url` with `id_` added.

No field sums up others (§N25): no `state`. The README's table counts each kind's `status` by department.

**No combined `uploadinfos` for now.** `template.mahdept`'s `make import` makes `sources.json` from the dataset's
urlinfos and `uploadinfos`; the old `uploadinfos` stay on the dataset as they are (up to February 5, 2026), and the
template is not changed now (D2).

### 6.1 pdfinfos

**pdfinfo** gives a quick, approximate picture of a PDF: its size in pages and words, and roughly how many pages need
OCR. One record per PDF.

| field | meaning |
|---|---|
| `record_key` | the GR's unique code |
| `status` | `success`, `failed` or `not_attempted` |
| `error` | why it failed, else empty |
| `updated_at_utc` | when the PDF was last measured |
| `page_count` | number of pages |
| `word_count` | words in the text layer, all pages (under 30 a page suggests a scan) |
| `pages_with_images` | pages with any image, logos and signatures included |
| `pages_with_large_images` | pages whose images together cover at least half the page: the estimate of pages needing OCR |
| `fonts` | a list of the fonts that have words, used to spot old 8-bit encodings |
| `fonts[].name` | font name, as the PDF gives it |
| `fonts[].word_count` | words in this font |
| `fonts[].script_word_counts` | those words by script, e.g. `{"Devanagari": 1124, "Latin": 4}` |

```json
{"record_key": "202401011303197721", "status": "success", "error": "",
 "updated_at_utc": "2026-02-16T12:52:42Z",
 "page_count": 2, "word_count": 1160,
 "pages_with_images": 0, "pages_with_large_images": 0,
 "fonts": [{"name": "ABCDEE+Sakal Marathi", "word_count": 1128,
            "script_word_counts": {"Devanagari": 1124, "Latin": 4}}]}
```

* **A failure is the file's:** `failed` with `error: empty` (0 bytes) or `error: corrupt` (it does not open, a PDF
  with no pages included, or reading it fails). The download is then failed too (§5.3), and pdfinfo is measured again when a new file comes. So
  pdfinfos has no `attempts` nor `next_attempt_after_utc`.
* **How it is measured, with pypdfium2 only** (no PyMuPDF): words are pdfium's text split on spaces, a word's font
  the font of its first character, its script the Unicode script most of its letters are in; `fonts` sorted by `word_count`, largest first; a page's large images: the area of its images'
  rectangles, clipped to the page and added up, against the page's area (overlaps counted twice: an estimate).
  `word_count` counts every word, including those whose font PDFs leave unnamed, so it can exceed the fonts' sum.
  pdfium's words are the words on the page; PyMuPDF's word finder split Devanagari words where glyphs sit oddly, so
  the old counts were more than double (December 3: 1,732 against 3,966, and 1,030 against 2,249, on two GRs).
* **8-bit fonts are spotted by name.** pdfium does not give a font's type, and the PDF's font flags are the same for
  the old 8-bit fonts and the Unicode ones (32 on every font tried), while the 8-bit fonts' text may come out as
  Devanagari. So `import/config/settings.yml` lists the 8-bit font families (`legacy_fonts`: `DVOT-`, `Kruti Dev`,
  `Shivaji`…, each with a comment), and `check` and the reports match `fonts[].name` against it, the `ABCDEE+`
  subset prefix ignored. A new 8-bit font is added to the list when a person finds one.
* **What the old pdfinfos had, and where it is now:** `file_size` is downloadinfos' `size`; `has_any_page_image` is
  `pages_with_images > 0`; `language` is read from the fonts' scripts when needed; `total_font_count`,
  `unresolved_word_count`, `created_at_utc`, `attempts` and `next_attempt_after_utc` are dropped; `fonts` is a list,
  no longer keyed by the PDF's internal font numbers, without the font's `type`.
* **Every pdfinfo is measured again in the new shape** in stage 1 (§10): the PDFs here in 1a, every PDF on HuggingFace
  in 1b, since `pages_with_large_images` needs the file. Until then the old lines stay as they were.

## 7. Failure: what may go wrong, and what happens

### 7.1 A record
* **Tries, counted:** every try adds one to `attempts`, whatever went wrong; a GR is tried at most once a day
  (`next_attempt_after_utc` is the next day), a download with one second go within the try (§5.3).
* **A limit a service:** `download_attempts` 10, `wayback_attempts` 5, `archive_attempts` 3 (§7.5). Past it, no
  program tries the GR again, and `make check` lists it. `MAX_ATTEMPTS=<n>` raises the limit for one run (the weekly
  job with `MAX_ATTEMPTS=13` tries again every GR under 13).
* **Ten tries are at least ten days,** so a site down for a day costs each GR one try, which the limit allows for.
* **One record never stops a run:** its error is recorded and the run goes on.

### 7.2 A service
* **Timeouts** on every request.
* **The circuit breaker:** after 10 failures in a row a program takes the service as down, stops, records it in its
  run log and exits 0, so the next steps still run; the next run starts afresh.
* **A 429's `Retry-After`** is obeyed.

### 7.3 A run
* **Stopped at any point** (the 6-hour limit, a crash, a cancel): infos are written atomically (a temporary file
  renamed) and saved every 50 records, so a run loses at most what it did since; a `.part` file is never taken for a
  PDF; a record is `success` only after its service said so.
* **Budgets:** `--budget`: no new record is started after it; each job's budget leaves 20 minutes for the commit.
* **Every job ends by saving:** its infos committed and its artifact uploaded even when a step failed
  (`if: !cancelled()`: not when the run is cancelled).
* **A crawl that fails fails the job** (0.33): `crawl` exits with 1 when it stops on an error or finds no table on
  page 1; `make crawl` still runs `register` on the pages read, the rest of the day's list still runs, and the list
  fails at the end. (December 25, 2026: the old crawl read 0 rows on the new site and the job showed green.)
* **One run of a job at a time:** each job has its own concurrency group (§8.2), never cancelling a run in progress;
  a run that comes while one is going waits for it. The daily job does not run on Sunday, the weekly job's day.
* **Small facts in git, large files in artifacts:** a job hands the next its results through committed infos (the
  Wayback URLs for archive.org's job), and its PDFs through an artifact (§8.3).

### 7.4 `make check`: the services are the truth
* hfinfo `success` ⇔ the member is in `<dept>_files.txt`, with the same size and SHA-1 as the index; a difference is
  set right in hfinfo.
* archiveinfo `success` ⇔ the item exists, its file's SHA-1 as recorded (sampled daily, all weekly); waybackinfo
  `success` ⇔ a snapshot exists.
* every record has a line in all six kinds, in the same department and year; no code twice; no `unknown` department.
* the GRs past a limit, listed by service, for a person.
* the counts by department and month: listed, downloaded, on HuggingFace, on archive.org, on the Wayback Machine.

### 7.5 `import/config/settings.yml`

The settings a person changes, each with a comment long enough to act on in a hurry, without reading the code:

```yaml
# How many tries a GR gets, a service each. A try is one attempt on one day: a download's try includes its one
# second go after 30 seconds. Every try counts, whatever went wrong (a 404, a timeout, an empty or corrupt file).
# A GR is tried at most once a day, so 10 tries take at least 10 days.
# At the limit the GR is not tried again by any job, and `make check` lists it under "past the limit".
# To try such GRs again for one run, without changing this file: make <target> MAX_ATTEMPTS=13
# (every GR with fewer than 13 tries is tried). Raise a value here only to change it for good.
download_attempts: 10   # downloads from the GR site (§5.3)
download_404_attempts: 3  # the same, when its last answer was a 404 (no such file)
wayback_attempts: 5     # Save Page Now requests to the Wayback Machine (§5.5)
archive_attempts: 3     # uploads to archive.org (§5.6)
```

The 8-bit font families (`legacy_fonts`, §6.1), the pauses (`pause_seconds`, exactly 1 second since December 5), the daily window (7 days), the weekly window (21 days), the circuit breaker (10), the
jobs' budgets and the artifacts' retention (14 days) are in the same file, each with its comment.

## 8. The jobs

The jobs start at stage 4 (§10), once HuggingFace, archive.org and the Wayback Machine agree with the infos.

### 8.1 When and what

**Built December 11 (0.27); first run by hand December 11; scheduled December 12 to 17; by hand since:** one workflow,
`.github/workflows/mahgrs.yml`, with two jobs a run, `fetch` then `archive`. The machines
are lightly loaded on weekdays; the deeper crawls and the backlog are the weekend's.

**The schedule is off** (0.32): its three lines are commented out in the workflow, and every run is started by hand
(Actions, `mahgrs`, Run workflow, mode `daily` or `weekly`), at the times below or whenever a person can. To switch it
on again, take the `#` off those lines; `run_timing.py` reads only lines not commented out, so each run says whether
there is a schedule. The table is what the schedule does when it is on.

| When (IST, cron in UTC) | `fetch` | then `archive` |
|---|---|---|
| Monday to Saturday 21:07 (`37 15 * * 1-6`) | `make import` (files lists and indexes), `make daily`: `crawl` (the last 7 days, `STOP_KNOWN=2`, English and Marathi) with `register`, `download` with `pdfinfo`, `push_hf`, `check`, `status` | `make daily_archive`: only the PDFs that `fetch` downloaded (from its artifact), up to 5 hours |
| Saturday and Sunday 09:07 (`37 3 * * 6,0`) | `make import`, `make weekly`: the same over the last 21 days with `MAX_ATTEMPTS=13`, then `hf_squash` | `make weekly_archive`: the backlog, the PDFs from the artifact and then from the newest 60 month zips, up to 4.5 hours; then `archive_metadata`, 30 minutes |
| By hand (`workflow_dispatch`) | `daily` or `weekly`; `dry_run` counts and commits nothing | can be left out |

Saturday and Sunday both run `weekly`, so a weekend dropped by GitHub is covered; the second finds little to do.

### 8.2 How the jobs keep out of each other's way

* **One writer a kind:** `fetch` commits urlinfos, downloadinfos, pdfinfos and hfinfos; `archive` commits
  archiveinfos only (`make ci_commit KINDS=...`: those infos, then `git pull --rebase --autostash` and the push, tried 3
  times). They never touch the same file, so the rebase cannot conflict.
* **Each job its own concurrency group** (`mahgrs-fetch`, `mahgrs-archive`, never cancelled): a slow archive.org night
  never holds up the next `fetch`. `archive` starts when `fetch` ends, even after a failed step.
* **Wayback is not scheduled:** Save Page Now refuses GitHub's addresses (punepmc). `make push_wayback` by hand.
* **Secrets:** orgpedia's organization secrets, this repository given access to each: `HF_WRITE_TOKEN` (write to
  `Orgpedia/mahGRs`, read by the programs as `HF_TOKEN`; both jobs), `IA_ACCESS_KEY` and `IA_SECRET_KEY` (`archive`).
  Each job checks its own first and stops with the secret's name if one is missing.
* **Only these jobs write once they are on:** no `push_hf`, `push_archive` or commit of infos from the Mac.
* **A failed `push_hf`** needs nothing: the downloaded GRs are neither on HuggingFace nor here on the next runner, so
  the next `fetch` downloads them again (within its 7 days; the weekend's 21).
* **`hf_squash`** (weekends, after `push_hf`): each daily push rewrites the current month's zips, and HuggingFace keeps
  every version; squashing the dataset's history to one commit frees them. It cannot be undone; the hfinfos name a
  path and member, never a revision, so readers must read `main`, never a pinned revision.

### 8.4 The download backfill: GRs older than the weekly window

**Built December 4 (`make backfill WHAT=download`, `backfill.py`); run after stage 3** (§10). GRs marked `to_remove` on
HuggingFace (empty or corrupt there, §10 1b) count as having no PDF, so the backfill fetches them too. The weekly job looks back only 3 weeks, so that it always finishes in
time; the GRs older than that whose PDF is nowhere (14,636 on December 4: 14,522 the old crawler never downloaded,
103 marked on HuggingFace but in no files list, the 71 found empty or corrupt on HuggingFace in 1b, and a few more)
are this job's, not the weekly job's.

| | |
|---|---|
| **Runs** | by hand (`workflow_dispatch`, or `make backfill WHAT=download` on the Mac), never on the daily and weekly jobs' days and hours: one run at a time, in the same concurrency group (§7.3) |
| **Does** | `download` (§5.3) of every GR dated before the weekly window with no PDF on HuggingFace or here, under `download_attempts`, newest first, a try a GR a day like every download; then `pdfinfo`, then `push`, as the daily `fetch` |
| **Budget** | 5.5 h a run; a run stops cleanly and the next goes on (one pass over 14,636 GRs at a 1 to 4 second pause was about 15 hours, December 4; the pause is 1 second since December 5) |
| **Done when** | every such GR is downloaded, or past its limit of tries and listed by `make check` for a person (many old URLs may answer 404) |

The archive.org copies of old GRs are the weekend `archive` job's, worked down newest first within its budget
(§8.1); the Wayback copies are by hand.


### 8.3 Artifacts: the PDFs between jobs

* **What:** `pdfs-<run_id>`, the PDFs that run's `fetch` downloaded, at their `import/pdfs/` paths; and the run's logs
  (`fetch-logs-`, `archive-logs-`). No PDF is ever committed.
* **Why:** `archive` uploads that day's PDFs without fetching them again from the site or from HuggingFace.
* **Kept 14 days** (`artifact_retention_days`), two weekends to look into a failed night; nothing deletes them (free
  for a public repository).
* **Facts stay in git:** an artifact holds files only; what was done with them is in the infos.

## 9. The old records (once)

**`make old_mahgetgr`:** `mahgetGR`'s `merged_fetch.json` into urlinfos (a GR not there yet; one already there gets
`listed_in` and `last_seen_crawl_date`), `wayback.json` into waybackinfos and `archive.json` into archiveinfos, where
they say more than the old infos. This gives the listing of June 1, 2025 to October 2, 2026 without crawling it: the
23,156 GRs of the window, the PDFs of those after February 5 not yet downloaded.

**`make old_infos`** also sets right two kinds of download outcome: 652 GRs on HuggingFace but marked not downloaded
become `success`; 4,079 marked downloaded but neither on HuggingFace nor kept become `not_attempted`, to download
again. The 10 GRs of `unknown` are given their department by their listed name (Home 1, Water Supply 8, Revenue 1).

**`make old_mah2024`:** see §2.2.

**Stage 0, run December 2** (`import/logs/check-stage0.md`): 172,210 records from `mahgetNewGRs` and 11,814 new from
`mahgetGR` (11,806 of 2026, 8 of 2020), 184,024 in all; every department name matched. For June 1, 2025 to October 2,
2026: 23,151 GRs, 11,345 on HuggingFace, 1,823 copied here from `mah2024`, 9,983 missing: 9,806 on archive.org,
112 on the Wayback Machine only, 65 on neither (the portal).

`make old_infos`: the dataset's `infos/<dept>/uploadinfos/` → `downloadinfos`, `hfinfos` (`path` the month zip,
`member` the PDF, from `<dept>_files.txt`: the files list decides `success`), `archiveinfos`, `waybackinfos`; `state`
dropped; urlinfos and pdfinfos copied as they are. Checked: 172,210 records in each kind, hfinfo `success` = the files
lists' 153,571 (§7.4). The old `uploadinfos` left on the dataset as they were (D2).

## 10. The stages: setup, to the daily job

Decided December 3: the infos are put fully in order before the daily job starts, not left to the weekly job; only
the Wayback Machine and archive.org are backfilled slowly. The dataset is only read until HuggingFace is written in
stage 3.

| Stage | Does | Runs | Done when |
|---|---|---|---|
| 0 | `make stage0`: the old records in the six kinds, the PDFs `mah2024` has (§9); `make import` and `hfinfo`; `make download` of the window's missing PDFs | done, December 2 and 3 | no problem in the check; 1,364 downloaded, 6 failed (404) |
| **1a** | **The PDFs here, in order:** `import/config/settings.yml`; `pdfinfo` (§6.1) over every PDF here, which sorts them valid, empty or corrupt; `download` brought to §5.3; SHA-1 in base32 for every PDF here and in place of the old hex ones (§6) | here, offline | every PDF here has downloadinfo `success` with `pdf_check` and `sha1`, and a pdfinfo in the new shape; the rest `.invalid.pdf`; committed |
| **1b** | **The PDFs on HuggingFace, in order, a department at a time, downloading only:** all the department's zips downloaded together (`hf download --include "pdfs/<dept>/*.zip"`); for every member its SHA-1 (checked against the old ones), its byte range and its pdfinfo; a member `pdfinfo` finds empty or corrupt is to come off HuggingFace (the rule of §5.3: its bytes kept as `.invalid.pdf` for archive.org, its download failed, to be fetched again from the site); a member not named `<record_key>.pdf` (the six of §5.2) is to be renamed. A zip needing either is rewritten here, corrected (names sorted, times fixed, stored), and **kept in `LFS/mahGRs/`**, listed in `LFS/mahGRs/to_upload.txt`; a zip needing nothing is deleted. The department's `<dept>_index.tsv` and, if changed, `<dept>_files.txt` written in `LFS/mahGRs/` from the corrected zips. About 138 GB downloaded in all, the largest department 11.4 GB, 374 GB free (December 3). A department finished is recorded, so a stopped run goes on with the next. **Nothing is uploaded to HuggingFace and nothing committed to git** until a person has reviewed 1b | the Mac, or here with HuggingFace allowed | every GR on HuggingFace has hfinfo `sha1`, a pdfinfo in the new shape and a line in its department's index; the corrected zips listed; reviewed |
| 2 | **The crawl from October 1, 2026:** `crawl.py` and `parse.py` (§5.1), a trial of 2 or 3 pages, then the crawl to October 1; `register`, `download`, `pdfinfo` of the new GRs | the Mac | each department's count by month from October 2026: listed = downloaded |
| 3 | **All five kinds in order:** the window's GRs on the Wayback Machine and archive.org (`wayback.py`, `archive.py`) | the Mac | waybackinfos and archiveinfos `success` (or past their limits, listed) for June 1, 2025 on |
| 3b | **HuggingFace written, once, after stage 3:** the corrected zips of 1b (`to_upload.txt`), every department's index and files list, then the PDFs here packed into their month zips (`hf_zip`, `push`), then the infos | the Mac | §7.4 in full: HuggingFace, archive.org and the Wayback Machine agree with the infos |
| 3c | **The download backfill (§8.4):** the 14,636 old GRs with no PDF anywhere, from the site, run by hand over several runs | the Mac or GitHub Actions | each downloaded, or past its limit and listed |
| 4 | **The jobs:** daily and weekly switched on (§8); the Wayback Machine and archive.org for GRs before June 2025 backfilled by the weekly job, newest first | GitHub Actions | |

Decided December 3: an empty or corrupt member found in 1b comes off HuggingFace, and the six members named by the
portal's code are renamed `<record_key>.pdf`, both in corrected zips prepared in 1b; every HuggingFace write (those
zips, the indexes, the new PDFs, the infos) is done once, in 3b, after stage 3; git is committed after 1b is reviewed.
Decided December 4: the GRs with no PDF anywhere that are older than the weekly window (14,636: the 14,522 the old
crawler never downloaded, the 103 in no files list, the 71 found empty or corrupt in 1b) are left to the download
backfill job (§8.4), taken up after stage 3.

## 11. Decisions

| # | Question | Proposed |
|---|---|---|
| D1 | The infos in git or on the dataset | Decided December 2: **in git**, as they were designed to be; copied to the dataset at each push from stage 3. The PDFs are never in git |
| D2 | The departments' repositories read `uploadinfos` (template.mahdept's `make import` and `sources.json`) | Decided December 2: the template is not changed now; the six kinds kept apart; no combined `uploadinfos` for now. To decide before stage 3: whether the departments need `uploadinfos` for the GRs after February 5, 2026 (`sources.json` may hold what they need) |
| D3 | The listing pages kept | Yes, `crawl/<YYYY-MM>.zip` on the dataset: small, and the evidence of what the portal listed and when |
| D4 | The 36/56 mix-up in the department list (English: 36 Marketing, 56 Textiles; Marathi the other way), and names on two codes | Decided December 2: the dropdown by code only (§5.1); the depts files' names for 36 and 56 corrected from the first GRs seen under each code |
| D6 | One hash | Decided December 3: SHA-1 in base32, as the Wayback Machine gives it (§6) |
| D7 | PDFs when HuggingFace fails a night | Decided December 3: kept as a GitHub Actions artifact, not committed; pushed by the next run (§8.3) |
| D8 | Tries | Decided December 3: one a day, every one counted; download 10, Wayback 5, archive.org 3, in `import/config/settings.yml` (§7) |
| D9 | Empty and corrupt downloads | Decided December 3: tried again; kept for archive.org, never on HuggingFace; archive.org's file replaced when a good one comes; the Wayback Machine left to its own snapshots (§5.3, §5.6). Since 0.25 and 0.26: archive.org takes none (`skipped`), and `download` keeps none |
| D10 | The byte index | Decided December 3: one file a department, `<dept>_index.tsv`, beside the files list (§5.4) |
| D5 | The 18,639 old GRs with no PDF on the dataset | After stage 3: `register` takes them from the old infos into `pdfs.txt`; downloaded from the GR site; a GR it no longer serves listed for a person |

## 12. Next steps

The stages of §10, from 1a. Stage 0 is done.
