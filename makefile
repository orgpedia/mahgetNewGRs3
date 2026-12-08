.DEFAULT_GOAL := help

# Where the old records are (SPEC.md §9)
OLD_NEWGRS ?= ../mahgetNewGRs
MAHGETGR ?= ../mahgetGR
MAH2024 ?= ../mah2024
SINCE ?= 2025-06-01

RUN := uv run mahgetGRs
DATASET := Orgpedia/mahGRs
LFS := LFS/mahGRs

.PHONY: help install test old_infos old_mahgetgr old_mah2024 stage0 pull hfinfo install_browser crawl register stage2 download pdfinfo backfill crawl_both crawl_dates recon marathi_names fill_missing refile_by_code refile_unknown hf_zip check_lfs copy_hdd wayback archive archive_wayback hfscan scan_titles check

help:
	@echo 'make install        uv sync'
	@echo 'make test           the tests'
	@echo 'make stage0         old_infos old_mahgetgr old_mah2024 check (SPEC.md §10)'
	@echo 'make old_infos      mahgetNewGRs'"'"'s infos → import/infos/ (once; FORCE=1 to write over)'
	@echo 'make old_mahgetgr   mahgetGR'"'"'s listing, Wayback and archive.org records (once)'
	@echo 'make old_mah2024    the PDFs in mah2024 we lack → import/pdfs/ (again as mah2024 grows)'
	@echo 'make pull           the files lists from HuggingFace (no zips), then hfinfo'
	@echo 'make hfinfo         hfinfos from the files lists in LFS/'
	@echo 'make install_browser Chromium for the crawl (once)'
	@echo 'make crawl          the listing from page 1 back to SINCE (STOP_KNOWN=, MAX_PAGES=, HEADED=1)'
	@echo 'make register       the latest crawl'"'"'s rows into the infos'
	@echo 'make stage2         crawl, register, download and pdfinfo from SINCE=2026-10-01 (SPEC.md §10)'
	@echo 'make download       the missing PDFs from the GR site, from SINCE, newest first (MAX=, BUDGET=, MAX_ATTEMPTS=)'
	@echo 'make pdfinfo        measure the PDFs here; empty or corrupt ones set aside (MAX=, BUDGET=, FORCE=1)'
	@echo 'make backfill       old GRs with no PDF anywhere, from the site, by hand; never with the jobs (BUDGET=, MAX=, MAX_ATTEMPTS=, DRY_RUN=1)'
	@echo 'make wayback        Wayback captures from SINCE, newest first (CHECK=1 asks the index first; BUDGET=, MAX=)'
	@echo 'make archive        archive.org items from SINCE: upload, replace bad files (BUDGET=, MAX=)'
	@echo 'make archive_wayback the Wayback URL added to archive.org items that lack it'
	@echo 'make hfscan         stage 1b: HuggingFace PDFs measured and indexed, a department at a time (DEPT=, downloads only)'
	@echo 'make check          the infos checked; report in logs/ (SINCE=2025-06-01)'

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

pull:
	@if [ -s $(LFS)/to_upload.txt ] && [ -z "$(FORCE)" ]; then echo "pull: $(LFS)/to_upload.txt lists files not pushed yet; pulling would overwrite them (FORCE=1 to pull anyway)"; exit 1; fi
	uv run hf download $(DATASET) --repo-type dataset --local-dir $(LFS) --include "pdfs/*/*_files.txt"
	$(MAKE) hfinfo

hfinfo:
	$(RUN) hfinfo --lfs $(LFS)

install_browser:
	uv run playwright install chromium

crawl:
	$(RUN) crawl $(if $(RESUME),--resume $(RESUME),--since $(SINCE)) $(if $(LANGS),--langs $(LANGS),) $(if $(START_PAGE),--start-page $(START_PAGE),) $(if $(BUDGET),--budget $(BUDGET),) $(if $(STOP_KNOWN),--stop-known $(STOP_KNOWN),) $(if $(MAX_PAGES),--max-pages $(MAX_PAGES),) $(if $(HEADED),--headed,) $(if $(JOB),--job $(JOB),)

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

pdfinfo:
	$(RUN) pdfinfo $(if $(MAX),--max $(MAX),) $(if $(BUDGET),--budget $(BUDGET),) $(if $(FORCE),--force,)

backfill:
	$(RUN) backfill $(if $(MAX),--max $(MAX),) $(if $(BUDGET),--budget $(BUDGET),) $(if $(MAX_ATTEMPTS),--max-attempts $(MAX_ATTEMPTS),) $(if $(DRY_RUN),--dry-run,)

marathi_names:
	$(RUN) marathi_names $(if $(DRY_RUN),--dry-run,)

fill_missing:
	$(RUN) fill_missing $(if $(DRY_RUN),--dry-run,)

refile_by_code:
	$(RUN) refile_by_code $(if $(DRY_RUN),--dry-run,)

refile_unknown:
	$(RUN) refile_unknown $(if $(DRY_RUN),--dry-run,) $(if $(FORCE),--force,)

wayback:
	$(RUN) wayback --since $(SINCE) $(if $(UNTIL),--until $(UNTIL),) $(if $(CHECK),--check,) $(if $(MAX),--max $(MAX),) $(if $(BUDGET),--budget $(BUDGET),) $(if $(MAX_ATTEMPTS),--max-attempts $(MAX_ATTEMPTS),) $(if $(DRY_RUN),--dry-run,)

archive:
	$(RUN) archive --since $(SINCE) $(if $(UNTIL),--until $(UNTIL),) --local-only $(if $(MAX),--max $(MAX),) $(if $(BUDGET),--budget $(BUDGET),) $(if $(MAX_ATTEMPTS),--max-attempts $(MAX_ATTEMPTS),) $(if $(DRY_RUN),--dry-run,)
	@$(if $(or $(DRY_RUN),$(LOCAL_ONLY)),true || ,)zips="$$($(RUN) archive --since $(SINCE) $(if $(UNTIL),--until $(UNTIL),) --list-missing | grep '^pdfs/')"; \
	for z in $$zips; do uv run hf download $(DATASET) --repo-type dataset --local-dir $(LFS) --include "$$z"; done
	$(if $(LOCAL_ONLY),@true,$(RUN) archive --since $(SINCE) $(if $(UNTIL),--until $(UNTIL),) $(if $(MAX),--max $(MAX),) $(if $(BUDGET),--budget $(BUDGET),) $(if $(MAX_ATTEMPTS),--max-attempts $(MAX_ATTEMPTS),) $(if $(DRY_RUN),--dry-run,))

archive_wayback:
	$(RUN) archive --since $(SINCE) $(if $(UNTIL),--until $(UNTIL),) --add-wayback $(if $(MAX),--max $(MAX),) $(if $(BUDGET),--budget $(BUDGET),) $(if $(DRY_RUN),--dry-run,)

# The valid PDFs here into the month zips in LFS/ (not pushed): the zips the dataset has and LFS/ lacks are fetched
# first. DRY_RUN=1 counts.
hf_zip:
	@$(if $(DRY_RUN),true || ,)zips="$$($(RUN) hf_zip --list-missing --lfs $(LFS) | grep '^pdfs/')"; \
	for z in $$zips; do uv run hf download $(DATASET) --repo-type dataset --local-dir $(LFS) --include "$$z"; done
	$(RUN) hf_zip --lfs $(LFS) $(if $(DRY_RUN),--dry-run,)

# LFS/mahGRs checked before a push (report: logs/check-lfs.md); QUICK=1 skips the members' SHA-1s.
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
