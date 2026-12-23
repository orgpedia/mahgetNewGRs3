# The import part's make targets (doc/specs/import.md 1.3 §I6), included by the top makefile and run from the
# repository's top. The story: install, import, crawl, download, publish (push_hf, push_wayback, push_archive).
# Beside it: help, test, check, status, daily, weekly, daily_archive, weekly_archive, hf_squash, ci_commit,
# backfill WHAT=, archive_metadata. The jobs (.github/workflows/mahgrs.yml) run daily or weekly, then
# daily_archive or weekly_archive. The rest are this repository's own (SPEC.md §4): the stages, the one-time
# imports, the Part 1 and 2 crawls, hfscan.

# Where the old records are (SPEC.md §9)
OLD_NEWGRS ?= ../mahgetNewGRs
MAHGETGR ?= ../mahgetGR
MAH2024 ?= ../mah2024
SINCE ?= 2025-06-01

RUN := uv run mahgetgrs_import
HF := uv run hf
DATASET := Orgpedia/mahGRs
LFS := LFS/mahGRs
LOAD_ENV := set -a; [ -f .env ] && . ./.env; set +a;
DAYS_AGO = $(shell python3 -c 'import datetime,sys; print(datetime.date.today() - datetime.timedelta(days=int(sys.argv[1])))' $(1))
DAILY_DAYS := 7
WEEKLY_DAYS := 21
# The jobs' crawl reads the listing in both languages, page N in English then in Marathi, so every GR gets its
# Marathi title, department name and link (title_mr, department_listed_mr, source_url_mr) as well as the English
# ones (SPEC.md §5.1, §5.2). Each page is read twice. CRAWL_LANGS=en for one run in English only.
CRAWL_LANGS ?= en,mr
# The archive job (import.md 1.3 §I7a): seconds before no new GR is started, out of GitHub's 6 hours a job; and
# the weekend backlog's month zips fetched from HuggingFace a run, newest first (about 15 MB each, at most 143).
ARCHIVE_BUDGET := 18000
ARCHIVE_ZIPS := 60

.PHONY: help install test import pull_hf hfinfo crawl register download pdfinfo publish push_hf hf_zip check_lfs \
        push_wayback push_archive archive_metadata backfill check status daily weekly \
        daily_archive weekly_archive hf_squash ci_commit \
        old_infos old_mahgetgr old_mah2024 stage0 stage2 install_browser crawl_both crawl_dates recon snapshot snapshot_compare marathi_names \
        refile_by_code refile_unknown copy_hdd hfscan scan_titles to_import_1_2

help:
	@echo 'The story (import.md §I6):'
	@echo '  make install          uv sync'
	@echo '  make import           pull_hf: the files lists from HuggingFace (no zips), then hfinfo'
	@echo '  make crawl            the listing from page 1 back to SINCE (STOP_KNOWN=, MAX_PAGES=, HEADED=1), then register'
	@echo '  make download         the missing PDFs from the GR site, from SINCE, newest first, each checked as it comes;'
	@echo '                        then pdfinfo (MAX=, BUDGET=, MAX_ATTEMPTS=)'
	@echo '  make publish          push_hf, push_wayback, push_archive; one failing does not stop the rest'
	@echo 'Beside it:'
	@echo '  make push_hf          hf_zip, check_lfs, then the changed zips, lists and indexes and the infos to HuggingFace'
	@echo '  make push_wayback     Wayback captures from SINCE, newest first (CHECK=1 asks the index first; BUDGET=, MAX=)'
	@echo '  make push_archive     archive.org items from SINCE: upload, replace bad files (BUDGET=, MAX=, LOCAL_ONLY=1)'
	@echo '  make archive_metadata the Wayback URL added to archive.org items that lack it; moved GRs'"'"' details'
	@echo '  make backfill WHAT=crawl|download|wayback|archive   the backlog, by hand, never with the jobs'
	@echo '  make check            the infos checked; report in import/logs/ (SINCE=2025-06-01)'
	@echo '  make status           the counts, into README.md'
	@echo '  make daily            crawl (last $(DAILY_DAYS) days, STOP_KNOWN=2, in $(CRAWL_LANGS)), download, push_hf,'
	@echo '                        check, status (CRAWL_LANGS=en: English only)'
	@echo '  make weekly           crawl (in $(CRAWL_LANGS)) and download over $(WEEKLY_DAYS) days (MAX_ATTEMPTS=13), push_hf,'
	@echo '                        hf_squash, check, status'
	@echo '  make daily_archive    archive.org: only the PDFs here (the day'"'"'s, in the job), BUDGET=$(ARCHIVE_BUDGET) s'
	@echo '  make weekly_archive   archive.org: the backlog, $(ARCHIVE_ZIPS) month zips a run (ARCHIVE_ZIPS=), then'
	@echo '                        archive_metadata'
	@echo '  make hf_squash        the dataset'"'"'s history squashed into one commit; cannot be undone (DRY_RUN=1)'
	@echo '  make ci_commit KINDS="urlinfos ..."   the jobs: those infos committed and pushed (MSG=)'
	@echo 'Its own (SPEC.md §4): stage0, stage2, old_infos, old_mahgetgr, old_mah2024, crawl_both, crawl_dates, recon,'
	@echo '  marathi_names, refile_by_code, refile_unknown, hfscan, copy_hdd, scan_titles, install_browser,'
	@echo '  to_import_1_2 (once)'


install:
	uv sync

test:
	uv run pytest -q

old_infos:
	$(RUN) old_infos --old-repo $(OLD_NEWGRS) $(if $(FORCE),--force,)

old_mahgetgr:
	$(RUN) old_mahgetgr --mahgetgr $(MAHGETGR)

old_mah2024:
	$(RUN) old_mah2024 --mah2024 $(MAH2024) $(if $(BUDGET),--budget $(BUDGET),)

stage0: old_infos old_mahgetgr old_mah2024 check

# -- the story

import: pull_hf

pull_hf:
	@if [ -s $(LFS)/to_upload.txt ] && [ -z "$(FORCE)" ]; then echo "pull: $(LFS)/to_upload.txt lists files not pushed yet; pulling would overwrite them (FORCE=1 to pull anyway)"; exit 1; fi
	uv run hf download $(DATASET) --repo-type dataset --local-dir $(LFS) --include "pdfs/*/*_files.txt" --include "pdfs/*/*_index.tsv"
	$(RUN) stale_zips --lfs $(LFS)
	$(RUN) hf_manifest --lfs $(LFS) --write
	$(MAKE) --no-print-directory hfinfo

hfinfo:
	$(RUN) hfinfo --lfs $(LFS)

# DEPS=1 also installs the system libraries Chromium needs (the jobs, on a fresh Ubuntu runner)
install_browser:
	uv run playwright install $(if $(DEPS),--with-deps,) chromium

crawl:
	$(RUN) crawl $(if $(RESUME),--resume $(RESUME),--since $(SINCE)) $(if $(LANGS),--langs $(LANGS),) $(if $(START_PAGE),--start-page $(START_PAGE),) $(if $(BUDGET),--budget $(BUDGET),) $(if $(STOP_KNOWN),--stop-known $(STOP_KNOWN),) $(if $(MAX_PAGES),--max-pages $(MAX_PAGES),) $(if $(HEADED),--headed,) $(if $(JOB),--job $(JOB),)
	$(RUN) register

register:
	$(RUN) register $(if $(RUN_DIR),--run $(RUN_DIR),)

# Part 1: the listing in English and Marathi, December 7, 2023 (its first page) to today; about 5,500 page pairs.
# Stop it any time: make crawl_both RESUME=import/crawl/<run> goes on; make register after each session.
crawl_both:
	$(RUN) crawl $(if $(RESUME),--resume $(RESUME),--since 2023-12-01 --langs en,mr --job both) $(if $(BUDGET),--budget $(BUDGET),) $(if $(START_PAGE),--start-page $(START_PAGE),) $(if $(HEADED),--headed,)

# Part 2: by GR date, April 11, 1908 to December 7, 2023 (the listing's last day), both languages, no captcha
# (dates, Next, Previous). FROM= TO= for another window; RESUME= goes on.
crawl_dates:
	$(RUN) crawl $(if $(RESUME),--resume $(RESUME),--from-date $(or $(FROM),1908-04-11) --to-date $(or $(TO),2023-12-07) --langs en,mr --job dates) $(if $(BUDGET),--budget $(BUDGET),) $(if $(MAX_PAGES),--max-pages $(MAX_PAGES),) $(if $(START_PAGE),--start-page $(START_PAGE),) $(if $(HEADED),--headed,)

# Part 2 recon: a visible browser; do one search by hand in each language, page, jump; every page is saved.
recon:
	$(RUN) recon

# Every six months, after a full crawl (crawl_both, then crawl_dates): what the site listed, one write-once file
# (RUNS="import/crawl/<listing run> import/crawl/<dates run>"), then compared with the infos (SNAPSHOT=…, the newest
# by default): a report in import/logs/, nothing changed.
snapshot:
	$(RUN) snapshot $(RUNS)

snapshot_compare:
	$(RUN) snapshot_compare $(or $(SNAPSHOT),$$(ls import/snapshots/*.jsonl.gz | tail -1))

STAGE2_SINCE ?= 2026-10-01
stage2:
	$(RUN) crawl --since $(STAGE2_SINCE) --job stage2
	$(RUN) register
	$(RUN) download --since $(STAGE2_SINCE)
	$(RUN) pdfinfo --since $(STAGE2_SINCE)

download:
	$(RUN) download --since $(SINCE) $(if $(MAX),--max $(MAX),) $(if $(BUDGET),--budget $(BUDGET),) $(if $(MAX_ATTEMPTS),--max-attempts $(MAX_ATTEMPTS),) $(if $(DRY_RUN),--dry-run,)
	$(if $(DRY_RUN),@true,$(RUN) pdfinfo --since $(SINCE))

publish:
	@rc=0; for t in push_hf push_wayback push_archive; do $(MAKE) --no-print-directory $$t || rc=1; done; exit $$rc

# hf_zip (the zips the dataset has and LFS/ lacks fetched first), check_lfs, then one commit: the zips, files lists
# and indexes of to_upload.txt (an index's byte ranges hold only for the zips sent with it), the paths of
# to_delete.txt removed; then the files lists read back, hfinfo `packed` ->
# `success`, the pushed PDFs removed from import/pdfs/; then the infos. Run by every fetch job since December 11;
# DRY_RUN=1 shows what it would send.
# One writer (SPEC.md §5.4): just before the upload, the dataset's lists and indexes are fetched again and must be
# as `make import` fetched them; if another push came in between, this one stops instead of writing over it.
# Only the lists and indexes hf_zip changed are uploaded (to_upload.txt), never all of them.
push_hf: hf_zip check_lfs
	@if [ ! -s $(LFS)/to_upload.txt ] && [ ! -s $(LFS)/to_delete.txt ]; then echo 'push_hf: nothing packed to push'; else \
	  fresh=$$(mktemp -d) && \
	  $(LOAD_ENV) $(HF) download $(DATASET) --repo-type dataset --local-dir $$fresh --include "pdfs/*/*_files.txt" --include "pdfs/*/*_index.tsv" >/dev/null && \
	  $(RUN) hf_manifest --lfs $(LFS) --compare $$fresh && rm -rf $$fresh && \
	  $(if $(DRY_RUN),echo would run:) $(LOAD_ENV) $(HF) upload $(DATASET) $(LFS) . --repo-type dataset \
	    $$(sed 's/^/--include=/' $(LFS)/to_upload.txt) \
	    $$( [ -s $(LFS)/to_delete.txt ] && sed 's/^/--delete=/' $(LFS)/to_delete.txt) \
	    --commit-message "PDFs: $$(date -u +%Y-%m-%d)" && \
	  $(if $(DRY_RUN),true,mv $(LFS)/to_upload.txt $(LFS)/pushed-$$(date -u +%Y%m%dT%H%M).txt; rm -f $(LFS)/to_delete.txt); fi
	$(if $(DRY_RUN),@true,$(LOAD_ENV) $(HF) download $(DATASET) --repo-type dataset --local-dir $(LFS) --include "pdfs/*/*_files.txt")
	$(if $(DRY_RUN),@true,$(RUN) hfinfo --lfs $(LFS) --pushed)
	$(if $(DRY_RUN),@true,$(RUN) hf_manifest --lfs $(LFS) --write)
	$(if $(DRY_RUN),@true,$(LOAD_ENV) $(HF) upload $(DATASET) import/infos infos --repo-type dataset --include '*.jsonl' \
	    --commit-message "infos: after git $$(git rev-parse --short HEAD)")

pdfinfo:
	$(RUN) pdfinfo $(if $(MAX),--max $(MAX),) $(if $(BUDGET),--budget $(BUDGET),) $(if $(FORCE),--force,)

marathi_names:
	$(RUN) marathi_names $(if $(DRY_RUN),--dry-run,)

refile_by_code:
	$(RUN) refile_by_code $(if $(DRY_RUN),--dry-run,)

refile_unknown:
	$(RUN) refile_unknown $(if $(DRY_RUN),--dry-run,) $(if $(FORCE),--force,)

push_wayback:
	$(RUN) push_wayback --since $(SINCE) $(if $(UNTIL),--until $(UNTIL),) $(if $(CHECK),--check,) $(if $(MAX),--max $(MAX),) $(if $(BUDGET),--budget $(BUDGET),) $(if $(MAX_ATTEMPTS),--max-attempts $(MAX_ATTEMPTS),) $(if $(DRY_RUN),--dry-run,)

push_archive:
	$(RUN) push_archive --since $(SINCE) $(if $(UNTIL),--until $(UNTIL),) --local-only $(if $(MAX),--max $(MAX),) $(if $(BUDGET),--budget $(BUDGET),) $(if $(MAX_ATTEMPTS),--max-attempts $(MAX_ATTEMPTS),) $(if $(DRY_RUN),--dry-run,)
	@$(if $(or $(DRY_RUN),$(LOCAL_ONLY)),true || ,)zips="$$($(RUN) push_archive --since $(SINCE) $(if $(UNTIL),--until $(UNTIL),) --list-missing | grep '^pdfs/' | sort -t/ -k3,3r $(if $(ZIPS),| head -n $(ZIPS)))"; \
	for z in $$zips; do uv run hf download $(DATASET) --repo-type dataset --local-dir $(LFS) --include "$$z" >/dev/null || exit 1; done
	$(if $(LOCAL_ONLY),@true,$(RUN) push_archive --since $(SINCE) $(if $(UNTIL),--until $(UNTIL),) $(if $(MAX),--max $(MAX),) $(if $(BUDGET),--budget $(BUDGET),) $(if $(MAX_ATTEMPTS),--max-attempts $(MAX_ATTEMPTS),) $(if $(DRY_RUN),--dry-run,))

archive_metadata:
	$(RUN) push_archive --since $(SINCE) $(if $(UNTIL),--until $(UNTIL),) --add-wayback $(if $(MAX),--max $(MAX),) $(if $(BUDGET),--budget $(BUDGET),) $(if $(DRY_RUN),--dry-run,)

# The valid PDFs here into the month zips in LFS/ (not pushed): the zips the dataset has and LFS/ lacks are fetched
# first. DRY_RUN=1 counts.
hf_zip:
	@$(if $(DRY_RUN),true || ,)zips="$$($(RUN) hf_zip --list-missing --lfs $(LFS) | grep '^pdfs/')"; \
	for z in $$zips; do uv run hf download $(DATASET) --repo-type dataset --local-dir $(LFS) --include "$$z"; done
	$(RUN) hf_zip --lfs $(LFS) $(if $(DRY_RUN),--dry-run,)

# LFS/mahGRs checked before a push (report: import/logs/check-lfs.md); QUICK=1 skips the members' SHA-1s.
check_lfs:
	$(RUN) check_lfs --lfs $(LFS) $(if $(QUICK),--no-hashes,)

# The PDFs here copied to the attached drive (HDD=, default /Volumes/4TB/orgpedia/LFS/mahGRs): only what it lacks.
copy_hdd:
	$(RUN) copy_hdd $(if $(HDD),--hdd $(HDD),) $(if $(DRY_RUN),--dry-run,)

hfscan:
	$(RUN) hfscan $(foreach d,$(DEPT),--dept $(d)) $(if $(BUDGET),--budget $(BUDGET),)

scan_titles:
	$(RUN) scan_titles --folder $(FOLDER)

check:
	$(RUN) check --since $(SINCE)

status:
	$(RUN) status

# -- the jobs' lists (import.md 1.3 §I7a); a step that fails does not stop the rest, and the list fails at the end.
# Archive.org is not in them: it is a job of its own after them (daily_archive, weekly_archive), so a bad day there
# never holds up the PDFs. Wayback is by hand only (make push_wayback, make backfill WHAT=wayback).
daily:
	@rc=0; for t in "crawl SINCE=$(call DAYS_AGO,$(DAILY_DAYS)) STOP_KNOWN=2 LANGS=$(CRAWL_LANGS)" "download SINCE=$(call DAYS_AGO,$(DAILY_DAYS))" \
	    push_hf check status; do $(MAKE) --no-print-directory $$t || rc=1; done; exit $$rc

weekly:
	@rc=0; for t in "crawl SINCE=$(call DAYS_AGO,$(WEEKLY_DAYS)) LANGS=$(CRAWL_LANGS)" "download SINCE=$(call DAYS_AGO,$(WEEKLY_DAYS)) MAX_ATTEMPTS=13" \
	    push_hf hf_squash check status; do $(MAKE) --no-print-directory $$t || rc=1; done; exit $$rc

# Only the PDFs here: in the job, the day's downloads, brought from the fetch job's artifact. The rest wait for
# the weekend.
daily_archive:
	$(MAKE) --no-print-directory push_archive SINCE=1900-01-01 LOCAL_ONLY=1 BUDGET=$(or $(BUDGET),$(ARCHIVE_BUDGET))

# The backlog, in one budget: the PDFs here first, then those in the newest ARCHIVE_ZIPS month zips (fetched from
# HuggingFace) with the time left; what it leaves goes to the next weekend. Then the Wayback URLs and moved GRs'
# details (30 minutes).
weekly_archive:
	@rc=0; budget=$$(( $(or $(BUDGET),$(ARCHIVE_BUDGET)) - 1800 )); start=$$(date +%s); \
	$(RUN) push_archive --since 1900-01-01 --local-only --budget $$budget $(if $(DRY_RUN),--dry-run,) || rc=1; \
	if [ -n "$(DRY_RUN)" ]; then echo "weekly_archive: dry run: no zips fetched; counted from the zips in $(LFS)"; else \
	  zips="$$($(RUN) push_archive --since 1900-01-01 --list-missing | grep '^pdfs/' | sort -t/ -k3,3r | head -n $(ARCHIVE_ZIPS))"; \
	  for z in $$zips; do $(HF) download $(DATASET) --repo-type dataset --local-dir $(LFS) --include "$$z" >/dev/null || rc=1; done; fi; \
	left=$$(( budget - $$(date +%s) + start )); \
	if [ $$left -gt 300 ]; then $(RUN) push_archive --since 1900-01-01 --budget $$left $(if $(DRY_RUN),--dry-run,) || rc=1; \
	else echo "weekly_archive: budget spent before the zips' PDFs"; fi; \
	$(RUN) push_archive --since 1900-01-01 --add-wayback --budget 1800 $(if $(DRY_RUN),--dry-run,) || rc=1; exit $$rc

hf_squash:
	$(LOAD_ENV) $(RUN) hf_squash --dataset $(DATASET) $(if $(DRY_RUN),--dry-run,)

# The jobs' commit: only the infos of KINDS (each job writes its own kinds, so two jobs never touch the same
# file), then a rebase on what was pushed meanwhile and the push, tried 3 times. Other changes (README.md from
# status) are left as they are.
ci_commit:
	@test -n "$(KINDS)" || { echo 'ci_commit: KINDS="urlinfos downloadinfos ..."'; exit 2; }
	@dirs="$$(ls -d $(foreach k,$(KINDS),import/infos/*/$(k)) 2>/dev/null)"; [ -z "$$dirs" ] || git add -A -- $$dirs
	@if git diff --cached --quiet; then echo 'ci_commit: nothing to commit'; else \
	  git commit -q -m "$(or $(MSG),infos: $(KINDS))" && \
	  for i in 1 2 3; do git pull -q --rebase --autostash && git push -q && exit 0; echo "ci_commit: push $$i failed"; sleep 20; done; exit 1; fi

backfill:
ifeq ($(WHAT),crawl)
	$(MAKE) --no-print-directory crawl_dates
else ifeq ($(WHAT),download)
	$(RUN) backfill $(if $(MAX),--max $(MAX),) $(if $(BUDGET),--budget $(BUDGET),) $(if $(MAX_ATTEMPTS),--max-attempts $(MAX_ATTEMPTS),) $(if $(DRY_RUN),--dry-run,)
else ifeq ($(WHAT),wayback)
	$(MAKE) --no-print-directory push_wayback SINCE=1900-01-01
else ifeq ($(WHAT),archive)
	$(MAKE) --no-print-directory push_archive SINCE=1900-01-01
else
	@echo 'backfill: WHAT=crawl|download|wayback|archive'; exit 2
endif

to_import_1_2:
	$(RUN) to_import_1_2
