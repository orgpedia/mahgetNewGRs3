.DEFAULT_GOAL := help

# Where the old records are (SPEC.md §9)
OLD_NEWGRS ?= ../mahgetNewGRs
MAHGETGR ?= ../mahgetGR
MAH2024 ?= ../mah2024
SINCE ?= 2025-06-01

RUN := uv run mahgetGRs

.PHONY: help install test old_infos old_mahgetgr old_mah2024 stage0 check

help:
	@echo 'make install        uv sync'
	@echo 'make test           the tests'
	@echo 'make stage0         old_infos old_mahgetgr old_mah2024 check (SPEC.md §10)'
	@echo 'make old_infos      mahgetNewGRs'"'"'s infos → import/infos/ (once; FORCE=1 to write over)'
	@echo 'make old_mahgetgr   mahgetGR'"'"'s listing, Wayback and archive.org records (once)'
	@echo 'make old_mah2024    the PDFs in mah2024 we lack → import/pdfs/ (again as mah2024 grows)'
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

check:
	$(RUN) check --since $(SINCE)
