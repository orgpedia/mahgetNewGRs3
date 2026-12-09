# The import part's make targets (doc/specs/import.md 1.2 §I6), included by the top makefile and run from the
# repository's top. The story: install, import, crawl, download, publish (push_hf, push_wayback, push_archive).
# Beside it: help, test, check, status, daily, weekly, backfill WHAT=, archive_metadata. The rest are this
# repository's own (SPEC.md §4): the stages, the one-time imports, the Part 1 and 2 crawls, hfscan.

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

.PHONY: help install test import pull_hf hfinfo crawl register download pdfinfo publish push_hf hf_zip check_lfs \
        push_wayback push_archive archive_metadata backfill check status daily weekly \
        old_infos old_mahgetgr old_mah2024 stage0 stage2 install_browser crawl_both crawl_dates recon marathi_names \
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
	@echo '  make daily | weekly   crawl, download, publish, check, status over the last $(DAILY_DAYS) | $(WEEKLY_DAYS) days'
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
	uv run hf download $(DATASET) --repo-type dataset --local-dir $(LFS) --include "pdfs/*/*_files.txt"
	$(MAKE) --no-print-directory hfinfo

hfinfo:
	$(RUN) hfinfo --lfs $(LFS)

install_browser:
	uv run playwright install chromium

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

# hf_zip (the zips the dataset has and LFS/ lacks fetched first), check_lfs, then one commit: the zips and files lists
# of to_upload.txt and every department's index (an index's byte ranges hold only for the zips sent with it; stage 1b
# wrote all 33), the paths of to_delete.txt removed; then the files lists read back, hfinfo `packed` ->
# `success`, the pushed PDFs removed from import/pdfs/; then the infos. Not run yet (December 8): try it with DRY_RUN=1.
push_hf: hf_zip check_lfs
	@if [ ! -s $(LFS)/to_upload.txt ] && [ ! -s $(LFS)/to_delete.txt ]; then echo 'push_hf: nothing packed to push'; else \
	  $(if $(DRY_RUN),echo would run:) $(LOAD_ENV) $(HF) upload $(DATASET) $(LFS) . --repo-type dataset \
	    $$(sed 's/^/--include=/' $(LFS)/to_upload.txt) '--include=pdfs/*/*_index.tsv' \
	    $$( [ -s $(LFS)/to_delete.txt ] && sed 's/^/--delete=/' $(LFS)/to_delete.txt) \
	    --commit-message "PDFs: $$(date -u +%Y-%m-%d)" && \
	  $(if $(DRY_RUN),true,mv $(LFS)/to_upload.txt $(LFS)/pushed-$$(date -u +%Y%m%dT%H%M).txt; rm -f $(LFS)/to_delete.txt); fi
	$(if $(DRY_RUN),@true,$(LOAD_ENV) $(HF) download $(DATASET) --repo-type dataset --local-dir $(LFS) --include "pdfs/*/*_files.txt")
	$(if $(DRY_RUN),@true,$(RUN) hfinfo --lfs $(LFS) --pushed)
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
	@$(if $(or $(DRY_RUN),$(LOCAL_ONLY)),true || ,)zips="$$($(RUN) push_archive --since $(SINCE) $(if $(UNTIL),--until $(UNTIL),) --list-missing | grep '^pdfs/')"; \
	for z in $$zips; do uv run hf download $(DATASET) --repo-type dataset --local-dir $(LFS) --include "$$z"; done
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

# -- the jobs' lists (import.md §I7a); a step that fails does not stop the rest, and the job fails at the end
daily:
	@rc=0; for t in "crawl SINCE=$(call DAYS_AGO,$(DAILY_DAYS)) STOP_KNOWN=2" "download SINCE=$(call DAYS_AGO,$(DAILY_DAYS))" \
	    "publish SINCE=$(call DAYS_AGO,$(DAILY_DAYS))" check status; do $(MAKE) --no-print-directory $$t || rc=1; done; exit $$rc

weekly:
	@rc=0; for t in "crawl SINCE=$(call DAYS_AGO,$(WEEKLY_DAYS))" "download SINCE=$(call DAYS_AGO,$(WEEKLY_DAYS)) MAX_ATTEMPTS=13" \
	    "publish SINCE=1900-01-01" "archive_metadata SINCE=1900-01-01" check status; do $(MAKE) --no-print-directory $$t || rc=1; \
	    done; exit $$rc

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
