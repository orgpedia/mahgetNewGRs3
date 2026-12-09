# mahgetNewGRs3

The Maharashtra GR crawler: the GRs listed on `gr.maharashtra.gov.in`, their PDFs, and their copies on
HuggingFace (`Orgpedia/mahGRs`), archive.org and the Wayback Machine. A fetcher built on `import.md` 1.2
(orgpedia/doc, `specs/import.md`); its own decisions in `SPEC.md`. The import package and its command are
`mahgetgrs_import`; everything of it is under `import/`.

## Running

```
make install          # uv sync (Python 3.12)
make test
make import           # the files lists from HuggingFace; hfinfos set from them
make crawl SINCE=2026-12-01      # the listing back to SINCE, then register
make download SINCE=2026-12-01   # the missing PDFs, each checked as it comes; then pdfinfo
make publish SINCE=2025-06-01    # push_hf, push_wayback, push_archive
make backfill WHAT=crawl|download|wayback|archive
make check; make status
```

`make help` lists every command, this repository's own ones too (the stages, the one-time imports, hfscan). The old repositories are expected beside this one (`../mahgetNewGRs`,
`../mahgetGR`, `../mah2024`); set `OLD_NEWGRS`, `MAHGETGR` or `MAH2024` otherwise.

## Status

<!-- status: written by `make status` -->

As of 2026-12-08T13:56:12Z.

| department | GRs | on HuggingFace | downloaded here | on the Wayback Machine | on archive.org | download failed |
|---|---:|---:|---:|---:|---:|---:|
| mahadmin | 14587 | 12506 | 842 | 2525 | 13716 | 1239 |
| mahagri | 8666 | 7957 | 291 | 1530 | 8344 | 418 |
| mahagri2026 | 177 | 0 | 174 | 175 | 177 | 3 |
| mahahdf2026 | 50 | 0 | 50 | 48 | 50 | 0 |
| mahbah | 1928 | 1652 | 184 | 1235 | 1911 | 92 |
| mahcoop | 5585 | 5095 | 266 | 1112 | 5529 | 224 |
| mahcoop2026 | 93 | 0 | 93 | 91 | 93 | 0 |
| mahcult2026 | 195 | 0 | 195 | 192 | 195 | 0 |
| mahdis | 812 | 173 | 625 | 710 | 802 | 14 |
| mahedu | 9750 | 6216 | 3182 | 2067 | 6883 | 352 |
| mahedu2026 | 229 | 0 | 229 | 223 | 229 | 0 |
| mahenergy2026 | 66 | 0 | 66 | 66 | 66 | 0 |
| mahenv | 1209 | 983 | 188 | 634 | 1177 | 38 |
| mahfda2026 | 21 | 0 | 21 | 21 | 21 | 0 |
| mahfin | 5811 | 4803 | 192 | 473 | 5037 | 816 |
| mahfood | 3095 | 2004 | 195 | 609 | 1966 | 896 |
| mahforest2026 | 199 | 0 | 199 | 195 | 199 | 0 |
| mahhea | 11380 | 10543 | 647 | 2114 | 11240 | 190 |
| mahhome | 11319 | 10283 | 676 | 2216 | 11099 | 360 |
| mahhouse | 934 | 804 | 58 | 187 | 867 | 72 |
| mahind | 4726 | 4225 | 306 | 1112 | 4652 | 195 |
| mahind2026 | 64 | 0 | 64 | 64 | 64 | 0 |
| mahipr2026 | 36 | 0 | 36 | 32 | 36 | 0 |
| mahit | 495 | 429 | 62 | 63 | 485 | 4 |
| mahlabour2026 | 27 | 0 | 27 | 27 | 27 | 0 |
| mahlaw | 4388 | 3833 | 357 | 1172 | 4261 | 198 |
| mahmar | 818 | 696 | 70 | 184 | 781 | 52 |
| mahmed | 2712 | 1843 | 820 | 962 | 2192 | 49 |
| mahmed2026 | 168 | 0 | 168 | 165 | 168 | 0 |
| mahmin | 2139 | 1960 | 134 | 423 | 2125 | 45 |
| mahmkt2026 | 40 | 0 | 40 | 35 | 40 | 0 |
| mahpar | 218 | 196 | 8 | 24 | 186 | 14 |
| mahplan | 4247 | 3152 | 342 | 957 | 3563 | 753 |
| mahprotocol2026 | 11 | 0 | 11 | 11 | 11 | 0 |
| mahpwd | 5930 | 5455 | 366 | 1026 | 5861 | 109 |
| mahrelief2026 | 144 | 0 | 144 | 144 | 144 | 0 |
| mahrev | 15390 | 12898 | 880 | 4558 | 14040 | 1612 |
| mahrev2026 | 442 | 0 | 440 | 426 | 442 | 2 |
| mahrural | 10307 | 9364 | 668 | 2187 | 9902 | 275 |
| mahsanit | 17103 | 12552 | 724 | 4831 | 14202 | 3827 |
| mahskill | 2099 | 1760 | 274 | 586 | 2067 | 65 |
| mahsoc | 5199 | 4459 | 340 | 1086 | 5101 | 400 |
| mahsoil | 4739 | 803 | 3373 | 1085 | 1584 | 563 |
| mahsports2026 | 60 | 0 | 60 | 58 | 60 | 0 |
| mahtech | 7633 | 6379 | 1057 | 2600 | 7609 | 197 |
| mahtex2026 | 58 | 0 | 58 | 54 | 58 | 0 |
| mahtour | 3212 | 2496 | 404 | 1532 | 3072 | 312 |
| mahtour2026 | 27 | 0 | 27 | 26 | 27 | 0 |
| mahtransport2026 | 105 | 0 | 105 | 105 | 105 | 0 |
| mahtrib | 5248 | 4501 | 322 | 893 | 5122 | 425 |
| mahurb | 9385 | 7750 | 995 | 2665 | 8782 | 640 |
| mahwater | 8249 | 7304 | 440 | 1410 | 7419 | 505 |
| mahwom | 3001 | 2440 | 285 | 817 | 2967 | 276 |
| **all** | **194526** | **157514** | **21780** | **47743** | **176756** | **15232** |

<!-- /status -->
