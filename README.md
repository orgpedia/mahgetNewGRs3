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

## The jobs

`.github/workflows/mahgrs.yml` (`SPEC.md` §8): `fetch` (`make daily`, or `make weekly` at weekends), then `archive`
(archive.org). The schedule is off since December 17, 2026: start a run by hand (Actions, mahgrs, Run workflow; mode
`daily` or `weekly`). Each job commits its own infos; the Wayback Machine is by hand (`make push_wayback`).

Since December 27, 2026 the crawl reads the new GR site (https://gr.maharashtra.gov.in/gr) with plain HTTP, no
browser, in English and Marathi. For a GR we already hold it keeps our titles, department names and links, and writes
where the site differs to the run's `differs.tsv` (`SPEC.md` §5.1, §5.2).

## Status

Refreshed by hand: `make status`, then commit `README.md` (the jobs write it on their runner, and commit only the
infos).

<!-- status: written by `make status` -->

As of 2026-12-23T10:00:03Z.

| department | GRs | on HuggingFace | downloaded here | on the Wayback Machine | on archive.org | download failed |
|---|---:|---:|---:|---:|---:|---:|
| mahadmin | 14617 | 13399 | 0 | 2725 | 13760 | 1218 |
| mahagri | 8666 | 8252 | 0 | 1616 | 8351 | 414 |
| mahagri2026 | 192 | 192 | 0 | 185 | 192 | 0 |
| mahahdf2026 | 51 | 51 | 0 | 51 | 51 | 0 |
| mahbah | 1932 | 1844 | 0 | 1291 | 1923 | 88 |
| mahcoop | 5585 | 5364 | 0 | 1197 | 5536 | 221 |
| mahcoop2026 | 95 | 95 | 0 | 95 | 95 | 0 |
| mahcult2026 | 242 | 242 | 0 | 214 | 242 | 0 |
| mahdis | 866 | 852 | 0 | 781 | 866 | 14 |
| mahedu | 9750 | 9429 | 0 | 2216 | 9667 | 321 |
| mahedu2026 | 244 | 244 | 0 | 236 | 244 | 0 |
| mahenergy2026 | 68 | 68 | 0 | 68 | 68 | 0 |
| mahenv | 1212 | 1174 | 0 | 663 | 1180 | 38 |
| mahfda2026 | 21 | 21 | 0 | 21 | 21 | 0 |
| mahfin | 5815 | 5001 | 0 | 502 | 5047 | 814 |
| mahfood | 3098 | 2204 | 0 | 635 | 1976 | 894 |
| mahforest2026 | 206 | 206 | 0 | 201 | 206 | 0 |
| mahhea | 11389 | 11201 | 0 | 2272 | 11263 | 188 |
| mahhome | 11332 | 10985 | 0 | 2369 | 11132 | 347 |
| mahhouse | 938 | 866 | 0 | 198 | 877 | 72 |
| mahind | 4726 | 4536 | 0 | 1211 | 4659 | 190 |
| mahind2026 | 72 | 72 | 0 | 66 | 72 | 0 |
| mahipr2026 | 40 | 40 | 0 | 36 | 40 | 0 |
| mahit | 500 | 496 | 0 | 67 | 490 | 4 |
| mahlabour2026 | 28 | 28 | 0 | 28 | 28 | 0 |
| mahlaw | 4394 | 4200 | 0 | 1232 | 4269 | 194 |
| mahmar | 821 | 769 | 0 | 194 | 784 | 52 |
| mahmed | 2712 | 2664 | 0 | 1020 | 2681 | 48 |
| mahmed2026 | 173 | 173 | 0 | 171 | 173 | 0 |
| mahmin | 2147 | 2102 | 0 | 468 | 2136 | 45 |
| mahmkt2026 | 42 | 42 | 0 | 41 | 42 | 0 |
| mahpar | 218 | 204 | 0 | 25 | 186 | 14 |
| mahplan | 4316 | 3565 | 0 | 1048 | 3637 | 751 |
| mahprotocol2026 | 11 | 11 | 0 | 11 | 11 | 0 |
| mahpwd | 5939 | 5831 | 0 | 1099 | 5873 | 108 |
| mahrelief2026 | 153 | 153 | 0 | 151 | 153 | 0 |
| mahrev | 15390 | 13782 | 0 | 4901 | 14065 | 1608 |
| mahrev2026 | 496 | 496 | 0 | 455 | 462 | 0 |
| mahrural | 10377 | 10104 | 0 | 2395 | 9980 | 273 |
| mahsanit | 17108 | 13288 | 0 | 5549 | 14420 | 3820 |
| mahskill | 2101 | 2036 | 0 | 620 | 2071 | 65 |
| mahsoc | 5214 | 4817 | 0 | 1229 | 5124 | 397 |
| mahsoil | 4750 | 4187 | 0 | 1187 | 4187 | 563 |
| mahsports2026 | 69 | 69 | 0 | 66 | 69 | 0 |
| mahtech | 7639 | 7452 | 0 | 2744 | 7618 | 187 |
| mahtex2026 | 62 | 62 | 0 | 58 | 62 | 0 |
| mahtour | 3212 | 2909 | 0 | 1643 | 3086 | 303 |
| mahtour2026 | 29 | 29 | 0 | 29 | 29 | 0 |
| mahtransport2026 | 132 | 132 | 0 | 132 | 132 | 0 |
| mahtrib | 5263 | 4854 | 0 | 968 | 5138 | 409 |
| mahurb | 9458 | 8832 | 0 | 2916 | 8973 | 626 |
| mahwater | 8254 | 7767 | 0 | 1504 | 7428 | 487 |
| mahwom | 3011 | 2766 | 0 | 881 | 2978 | 245 |
| **all** | **195176** | **180158** | **0** | **51681** | **183753** | **15018** |

<!-- /status -->
