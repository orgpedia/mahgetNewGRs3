.DEFAULT_GOAL := help

# Where the old records are (SPEC.md §9)
OLD_NEWGRS ?= ../mahgetNewGRs
MAHGETGR ?= ../mahgetGR
MAH2024 ?= ../mah2024
SINCE ?= 2025-06-01

RUN := uv run mahgetGRs
DATASET := Orgpedia/mahGRs
LFS := LFS/mahGRs

.PHONY: help install test old_infos old_mahgetgr old_mah2024 stage0 pull hfinfo download pdfinfo hfscan check

help:
	@echo 'make install        uv sync'
	@echo 'make test           the tests'
	@echo 'make stage0         old_infos old_mahgetgr old_mah2024 check (SPEC.md §10)'
	@echo 'make old_infos      mahgetNewGRs'"'"'s infos → import/infos/ (once; FORCE=1 to write over)'
	@echo 'make old_mahgetgr   mahgetGR'"'"'s listing, Wayback and archive.org records (once)'
	@echo 'make old_mah2024    the PDFs in mah2024 we lack → import/pdfs/ (again as mah2024 grows)'
	@echo 'make pull           the files lists from HuggingFace (no zips), then hfinfo'
	@echo 'make hfinfo         hfinfos from the files lists in LFS/'
	@echo 'make download       the missing PDFs from the GR site, from SINCE, newest first (MAX=, BUDGET=, MAX_ATTEMPTS=)'
	@echo 'make pdfinfo        measure the PDFs here; empty or corrupt ones set aside (MAX=, BUDGET=, FORCE=1)'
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
	uv run hf download $(DATASET) --repo-type dataset --local-dir $(LFS) --include "pdfs/*/*_files.txt"
	$(MAKE) hfinfo

hfinfo:
	$(RUN) hfinfo --lfs $(LFS)

download:
	$(RUN) download --since $(SINCE) $(if $(MAX),--max $(MAX),) $(if $(BUDGET),--budget $(BUDGET),) $(if $(MAX_ATTEMPTS),--max-attempts $(MAX_ATTEMPTS),) $(if $(DRY_RUN),--dry-run,)

pdfinfo:
	$(RUN) pdfinfo $(if $(MAX),--max $(MAX),) $(if $(BUDGET),--budget $(BUDGET),) $(if $(FORCE),--force,)

hfscan:
	$(RUN) hfscan $(foreach d,$(DEPT),--dept $(d)) $(if $(BUDGET),--budget $(BUDGET),)

check:
	$(RUN) check --since $(SINCE)
