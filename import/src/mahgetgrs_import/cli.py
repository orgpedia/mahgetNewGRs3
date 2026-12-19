"""``mahgetgrs_import <program> [options]``: one subcommand a program, named as its make target (import.md 1.2 §I6;
SPEC.md §4). Run from the repository's top."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

from mahgetgrs_import.lib.depts import Depts
from mahgetgrs_import.lib.settings import load_settings


def _print_counts(title: str, counts) -> None:
    print(title)
    for key, value in sorted(counts.items()):
        print(f"  {key}: {value}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mahgetgrs_import", description=__doc__)
    parser.add_argument("--config", default="import/config", help="the folder of settings.yml and the depts files")
    parser.add_argument("--infos", default="import/infos", help="the infos' root")
    parser.add_argument("--pdfs", default="import/pdfs", help="the downloaded PDFs' root")
    sub = parser.add_subparsers(dest="program", required=True)

    p = sub.add_parser("old_infos", help="mahgetNewGRs's infos → the six kinds (once)")
    p.add_argument("--old-repo", required=True, type=Path)
    p.add_argument("--force", action="store_true", help="write over infos already there")

    p = sub.add_parser("old_mahgetgr", help="mahgetGR's listing, Wayback and archive.org records (once)")
    p.add_argument("--mahgetgr", required=True, type=Path)

    p = sub.add_parser("old_mah2024", help="the PDFs mah2024 has and we lack (run again as it grows)")
    p.add_argument("--mah2024", required=True, type=Path)
    p.add_argument("--budget", type=float, default=0, help="seconds; stop starting copies after them (0: no limit)")

    p = sub.add_parser("rekey_nondigit", help="digits-only record_keys for the GRs whose key is a name (once)")

    p = sub.add_parser("marathi_names", help="the portal's Marathi department names into names_listed (once)")
    p.add_argument("--page", type=Path, help="a listing page saved in Marathi (default: the newest crawl's)")
    p.add_argument("--lang", default="mr", choices=("mr", "en"), help="the page's language")
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("refile_by_code", help="Marketing/Textiles GRs filed by the swapped English label, moved (once)")
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("refile_unknown", help="the GRs under unknown moved to their departments (once)")
    p.add_argument("--force", action="store_true", help="even if files under unknown/ were written just now")
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("convert_hashes", help="SHA-1 in base32 everywhere (once)")
    p.add_argument("--dept", action="append", help="only these departments' downloadinfos (repeatable)")

    p = sub.add_parser("hfinfo", help="hfinfos from the dataset's files lists (after make import)")
    p.add_argument("--lfs", default="LFS/mahGRs", type=Path)
    p.add_argument("--pushed", action="store_true", help="after make push_hf: packed GRs the lists name become success")

    p = sub.add_parser("download", help="the missing PDFs from the GR site, a try a GR a day, newest first")
    p.add_argument("--since", default="2025-06-01")
    p.add_argument("--max", type=int, default=0, help="at most this many GRs (0: all)")
    p.add_argument("--budget", type=float, default=0, help="seconds; no new GR started after them (0: no limit)")
    p.add_argument("--max-attempts", type=int, default=0, help="this run's limit of tries (0: config/settings.yml's)")
    p.add_argument("--dry-run", action="store_true", help="only count what would be fetched")

    p = sub.add_parser("pdfinfo", help="measure the PDFs here (pypdfium2): the check before the push")
    p.add_argument("--since", default="")
    p.add_argument("--max", type=int, default=0)
    p.add_argument("--budget", type=float, default=0)
    p.add_argument("--force", action="store_true", help="measure again PDFs already measured")

    p = sub.add_parser("hfscan", help="stage 1b: every PDF on HuggingFace measured and indexed, a department at a time")
    p.add_argument("--dept", action="append", help="these departments only (repeatable); default every one")
    p.add_argument("--lfs", default="LFS/mahGRs", type=Path)
    p.add_argument("--no-download", action="store_true", help="use the zips already in LFS/")
    p.add_argument("--keep-zips", action="store_true", help="keep every zip, not only the corrected ones")
    p.add_argument("--budget", type=float, default=0, help="seconds; no new department started after them")

    p = sub.add_parser("crawl", help="the GR site's listing, page after page, into import/crawl/<run_id>/")
    p.add_argument("--since", default="", help="stop at a page whose every row is older (YYYY-MM-DD)")
    p.add_argument("--langs", default="en", help="the listing's languages, in step: en, mr or en,mr")
    p.add_argument("--resume", type=Path, help="a stopped run's folder: go on from the last page it finished")
    p.add_argument("--start-page", type=int, default=0, help="start at this page (the Page No. box), not page 1")
    p.add_argument("--from-date", default="", help="a GR date window, YYYY-MM-DD (with --to-date): no captcha")
    p.add_argument("--to-date", default="")
    p.add_argument("--stop-known", type=int, default=0, help="stop after this many pages in a row of known GRs (0: off)")
    p.add_argument("--max-pages", type=int, default=0)
    p.add_argument("--budget", type=float, default=0)
    p.add_argument("--job", default="crawl", help="the run's name in its run_id")
    p.add_argument("--headed", action="store_true", help="show the browser")
    p.add_argument("--crawl-root", default="import/crawl", type=Path)

    p = sub.add_parser("snapshot", help="what the site listed at a full crawl: one write-once gzipped file")
    p.add_argument("runs", nargs="+", type=Path, help="the full crawl's run folders (import/crawl/<run>)")
    p.add_argument("--date", default="", help="the snapshot's date (default: the latest run's)")
    p.add_argument("--out", default="import/snapshots", type=Path)

    p = sub.add_parser("snapshot_compare", help="a snapshot against the infos: a report, nothing changed")
    p.add_argument("snapshot", type=Path, help="import/snapshots/<YYYY-MM-DD>.jsonl.gz")

    p = sub.add_parser("recon", help="a visible browser on the GR site; every page you load is saved (Part 2 recon)")
    p.add_argument("--crawl-root", default="import/crawl", type=Path)

    p = sub.add_parser("register", help="a crawl's rows into the infos (the latest crawl unless --run)")
    p.add_argument("--run", type=Path)
    p.add_argument("--crawl-root", default="import/crawl", type=Path)

    p = sub.add_parser("backfill", help="the old GRs with no PDF anywhere, from the site (SPEC.md §8.4); by hand")
    p.add_argument("--max", type=int, default=0)
    p.add_argument("--budget", type=float, default=0, help="seconds; no new GR started after them")
    p.add_argument("--max-attempts", type=int, default=0)
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("scan_titles", help="which titles, in which language, a folder of saved listing pages holds")
    p.add_argument("--folder", required=True, type=Path)

    p = sub.add_parser("push_wayback", help="Wayback Machine captures (Save Page Now 2), newest first")
    p.add_argument("--since", default="2025-06-01")
    p.add_argument("--until", default="")
    p.add_argument("--max", type=int, default=0)
    p.add_argument("--budget", type=float, default=0)
    p.add_argument("--max-attempts", type=int, default=0)
    p.add_argument("--check", action="store_true", help="ask the Wayback index first; record captures found there")
    p.add_argument("--force", action="store_true", help="send GRs tried today again (the limit of tries holds)")
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("push_archive", help="archive.org items: upload, replace bad files; --add-wayback adds Wayback URLs")
    p.add_argument("--since", default="2025-06-01")
    p.add_argument("--until", default="")
    p.add_argument("--max", type=int, default=0)
    p.add_argument("--budget", type=float, default=0)
    p.add_argument("--max-attempts", type=int, default=0)
    p.add_argument("--lfs", default="LFS/mahGRs", type=Path)
    p.add_argument("--add-wayback", action="store_true", help="only add the Wayback URL to items without it")
    p.add_argument("--list-missing", action="store_true", help="print the dataset zips holding GRs to upload")
    p.add_argument("--local-only", action="store_true", help="only the PDFs downloaded here, none from HF zips")
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("hf_zip", help="the valid PDFs here into the dataset's month zips in LFS/ (not pushed)")
    p.add_argument("--lfs", default="LFS/mahGRs", type=Path)
    p.add_argument("--list-missing", action="store_true", help="print the dataset zips to fetch first")
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("check_lfs", help="LFS/mahGRs checked before a push: zips, lists, indexes, infos")
    p.add_argument("--lfs", default="LFS/mahGRs", type=Path)
    p.add_argument("--no-hashes", action="store_true", help="ranges and sizes only, not every member's SHA-1")
    p.add_argument("--report", default="import/logs/check-lfs.md", type=Path)

    p = sub.add_parser("hf_manifest", help="the dataset's lists and indexes by SHA-1: --write after import, "
                                          "--compare DIR before a push (one writer)")
    p.add_argument("--lfs", default="LFS/mahGRs", type=Path)
    p.add_argument("--write", action="store_true")
    p.add_argument("--compare", type=Path, help="a folder holding the lists and indexes just fetched again")

    p = sub.add_parser("stale_zips", help="zips in LFS/ older than the indexes just fetched renamed .stale "
                                         "(make import)")
    p.add_argument("--lfs", default="LFS/mahGRs", type=Path)
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("copy_hdd", help="the PDFs here copied to the attached drive, the dataset's layout")
    p.add_argument("--hdd", default="/Volumes/4TB/orgpedia/LFS/mahGRs", type=Path)
    p.add_argument("--dry-run", action="store_true")

    sub.add_parser("status", help="the counts by department, into README.md")

    p = sub.add_parser("hf_squash", help="the dataset's history squashed into one commit (cannot be undone)")
    p.add_argument("--dataset", default="Orgpedia/mahGRs")
    p.add_argument("--dry-run", action="store_true")
    sub.add_parser("to_import_1_2", help="(once) the infos and files of SPEC 0.25 brought to import.md 1.2")

    p = sub.add_parser("check", help="the infos checked; a report of where the PDFs are")
    p.add_argument("--since", default="2025-06-01")
    p.add_argument("--report", type=Path, help="write the report here (default import/logs/check-<time>.md)")

    args = parser.parse_args(argv)
    depts = Depts(args.config)
    infos, pdfs = Path(args.infos), Path(args.pdfs)

    if args.program == "old_infos":
        from mahgetgrs_import.onetime import import_old_infos
        _print_counts("old_infos", import_old_infos.run(args.old_repo, infos, depts, force=args.force))
    elif args.program == "old_mahgetgr":
        from mahgetgrs_import.onetime import import_mahgetgr
        _print_counts("old_mahgetgr", import_mahgetgr.run(args.mahgetgr, infos, depts))
    elif args.program == "old_mah2024":
        from mahgetgrs_import.onetime import import_mah2024
        _print_counts("old_mah2024", import_mah2024.run(args.mah2024, infos, pdfs, args.budget))
    elif args.program == "rekey_nondigit":
        from mahgetgrs_import.onetime import rekey_nondigit
        _print_counts("rekey_nondigit", rekey_nondigit.run(infos))
    elif args.program == "marathi_names":
        from mahgetgrs_import.onetime import marathi_names
        _print_counts("marathi_names", marathi_names.run(Path(args.config), Path("import/crawl"), args.page, args.dry_run,
                                                          args.lang))
    elif args.program == "refile_by_code":
        from mahgetgrs_import.onetime import refile_by_code
        _print_counts("refile_by_code", refile_by_code.run(infos, pdfs, Path(args.config), dry_run=args.dry_run))
    elif args.program == "refile_unknown":
        from mahgetgrs_import.onetime import refile_unknown
        _print_counts("refile_unknown", refile_unknown.run(infos, pdfs, args.config, args.dry_run, args.force))
    elif args.program == "convert_hashes":
        from mahgetgrs_import.onetime import convert_hashes
        _print_counts("convert_hashes", convert_hashes.run(infos, pdfs, set(args.dept) if args.dept else None))
    elif args.program == "hfinfo":
        from mahgetgrs_import import hfinfo
        _print_counts("hfinfo", hfinfo.run(args.lfs, infos, pdfs, args.pushed))
    elif args.program == "download":
        from mahgetgrs_import import download
        _print_counts("download", download.run(infos, pdfs, load_settings(args.config), args.since, args.max,
                                                args.budget, args.max_attempts, args.dry_run))
    elif args.program == "pdfinfo":
        from mahgetgrs_import import pdfinfo
        _print_counts("pdfinfo", pdfinfo.run(infos, pdfs, args.since, args.max, args.budget, args.force))
    elif args.program == "hfscan":
        from mahgetgrs_import import hfscan
        departments = args.dept or sorted(p.name for p in (args.lfs / "pdfs").iterdir()
                                          if p.is_dir() and p.name in depts.entries)
        _print_counts("hfscan", hfscan.run(args.lfs, infos, pdfs, departments, not args.no_download,
                                           args.keep_zips, args.budget))
    elif args.program == "crawl":
        from mahgetgrs_import import crawl
        if not args.since and not args.resume and not args.from_date:
            parser.error("crawl: --since is needed (or --resume)")
        crawl.crawl(args.crawl_root, infos, load_settings(args.config), args.since, args.stop_known, args.max_pages,
                    args.budget, args.job, args.headed, tuple(args.langs.split(",")), args.resume, args.start_page, args.from_date, args.to_date)
    elif args.program == "snapshot":
        from mahgetgrs_import import snapshot
        _print_counts("snapshot", snapshot.run(args.runs, infos, depts, args.out, args.date))
    elif args.program == "snapshot_compare":
        from mahgetgrs_import import snapshot
        _print_counts("snapshot_compare", snapshot.compare(args.snapshot, infos, Path("import/logs")))
    elif args.program == "recon":
        from mahgetgrs_import import recon
        recon.run(args.crawl_root)
    elif args.program == "register":
        from mahgetgrs_import import register
        run_dir = args.run or register.latest_run(args.crawl_root)
        _print_counts(f"register {run_dir.name}", register.run(run_dir, infos, depts))
    elif args.program == "backfill":
        from mahgetgrs_import import backfill
        _print_counts("backfill", backfill.run(infos, pdfs, load_settings(args.config), args.max, args.budget,
                                               args.max_attempts, args.dry_run))
    elif args.program == "scan_titles":
        import json as _json
        from mahgetgrs_import.onetime import scan_titles
        print(_json.dumps(scan_titles.run(args.folder, infos), ensure_ascii=False, indent=1))
    elif args.program == "push_wayback":
        from mahgetgrs_import import push_wayback as wayback
        _print_counts("push_wayback", wayback.run(infos, load_settings(args.config), args.since, args.until, args.max,
                                             args.budget, args.max_attempts, args.dry_run, args.check, args.force))
    elif args.program == "push_archive":
        from mahgetgrs_import import push_archive as archive
        _print_counts("push_archive", archive.run(infos, pdfs, args.lfs, load_settings(args.config), args.since,
                                             args.until, args.max, args.budget, args.max_attempts, args.dry_run,
                                             args.add_wayback, args.list_missing, args.local_only,
                                             Path(args.config)))
    elif args.program == "hf_zip":
        from mahgetgrs_import import hf_zip
        _print_counts("hf_zip", hf_zip.run(infos, pdfs, args.lfs, args.dry_run, args.list_missing))
    elif args.program == "check_lfs":
        from mahgetgrs_import import check_lfs
        problems, counts = check_lfs.run(infos, args.lfs, args.report, not args.no_hashes)
        _print_counts("check_lfs", counts)
        print(f"check_lfs: {'problems: ' + '; '.join(problems) if problems else 'no problems'}; see {args.report}")
        return 1 if problems else 0
    elif args.program == "hf_manifest":
        from mahgetgrs_import import check_lfs
        if args.compare:
            differences = check_lfs.manifest_compare(args.lfs, args.compare)
            for d in differences[:20]:
                print(f"push_hf: {d}")
            if differences:
                print(f"push_hf: STOPPED, {len(differences)} difference(s): another push reached the dataset after "
                      "`make import`. Run `make import`, then `make push_hf` again (hf_zip starts from the new lists).")
                return 1
            print("push_hf: the dataset's lists and indexes are as `make import` fetched them: one writer")
        if args.write:
            print(f"hf_manifest: {check_lfs.manifest_write(args.lfs)} lists and indexes recorded")
    elif args.program == "stale_zips":
        from mahgetgrs_import import check_lfs
        _print_counts("stale_zips", check_lfs.stale_zips(args.lfs, args.dry_run))
    elif args.program == "copy_hdd":
        from mahgetgrs_import import copy_hdd
        _print_counts("copy_hdd", copy_hdd.run(infos, pdfs, args.hdd, args.dry_run))
    elif args.program == "status":
        from mahgetgrs_import import status
        print(status.run(infos))
    elif args.program == "hf_squash":
        from mahgetgrs_import import hf_squash
        _print_counts("hf_squash", hf_squash.run(args.dataset, args.dry_run))
    elif args.program == "to_import_1_2":
        from mahgetgrs_import.onetime import to_import_1_2
        _print_counts("to_import_1_2", to_import_1_2.run(infos, pdfs))
    elif args.program == "check":
        from mahgetgrs_import import check
        problems, report = check.run(infos, pdfs, depts, args.since)
        path = args.report or Path("import/logs") / f"check-{datetime.now(timezone.utc):%Y-%m-%dT%H%M}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(report + "\n", encoding="utf-8")
        print(report)
        print(f"\nreport: {path}")
        return 1 if problems else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
