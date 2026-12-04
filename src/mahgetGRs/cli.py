"""``mahgetGRs <program> [options]``: one subcommand a program (SPEC.md §4)."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

from mahgetGRs.lib.depts import Depts
from mahgetGRs.lib.settings import load_settings


def _print_counts(title: str, counts) -> None:
    print(title)
    for key, value in sorted(counts.items()):
        print(f"  {key}: {value}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mahgetGRs", description=__doc__)
    parser.add_argument("--config", default="config", help="the folder of depts.yml and depts-new.yml")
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

    p = sub.add_parser("convert_hashes", help="SHA-1 in base32 everywhere (once)")
    p.add_argument("--dept", action="append", help="only these departments' downloadinfos (repeatable)")

    p = sub.add_parser("hfinfo", help="hfinfos from the dataset's files lists (after make pull)")
    p.add_argument("--lfs", default="LFS/mahGRs", type=Path)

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

    p = sub.add_parser("check", help="the infos checked; a report of where the PDFs are")
    p.add_argument("--since", default="2025-06-01")
    p.add_argument("--report", type=Path, help="write the report here (default logs/check-<time>.md)")

    args = parser.parse_args(argv)
    depts = Depts(args.config)
    infos, pdfs = Path(args.infos), Path(args.pdfs)

    if args.program == "old_infos":
        from mahgetGRs.onetime import import_old_infos
        _print_counts("old_infos", import_old_infos.run(args.old_repo, infos, depts, force=args.force))
    elif args.program == "old_mahgetgr":
        from mahgetGRs.onetime import import_mahgetgr
        _print_counts("old_mahgetgr", import_mahgetgr.run(args.mahgetgr, infos, depts))
    elif args.program == "old_mah2024":
        from mahgetGRs.onetime import import_mah2024
        _print_counts("old_mah2024", import_mah2024.run(args.mah2024, infos, pdfs, args.budget))
    elif args.program == "rekey_nondigit":
        from mahgetGRs.onetime import rekey_nondigit
        _print_counts("rekey_nondigit", rekey_nondigit.run(infos))
    elif args.program == "convert_hashes":
        from mahgetGRs.onetime import convert_hashes
        _print_counts("convert_hashes", convert_hashes.run(infos, pdfs, set(args.dept) if args.dept else None))
    elif args.program == "hfinfo":
        from mahgetGRs import hfinfo
        _print_counts("hfinfo", hfinfo.run(args.lfs, infos, pdfs))
    elif args.program == "download":
        from mahgetGRs import download
        _print_counts("download", download.run(infos, pdfs, load_settings(args.config), args.since, args.max,
                                                args.budget, args.max_attempts, args.dry_run))
    elif args.program == "pdfinfo":
        from mahgetGRs import pdfinfo
        _print_counts("pdfinfo", pdfinfo.run(infos, pdfs, args.since, args.max, args.budget, args.force))
    elif args.program == "hfscan":
        from mahgetGRs import hfscan
        departments = args.dept or sorted(p.name for p in (args.lfs / "pdfs").iterdir()
                                          if p.is_dir() and p.name in depts.entries)
        _print_counts("hfscan", hfscan.run(args.lfs, infos, pdfs, departments, not args.no_download,
                                           args.keep_zips, args.budget))
    elif args.program == "check":
        from mahgetGRs import check
        problems, report = check.run(infos, pdfs, depts, args.since)
        path = args.report or Path("logs") / f"check-{datetime.now(timezone.utc):%Y-%m-%dT%H%M}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(report + "\n", encoding="utf-8")
        print(report)
        print(f"\nreport: {path}")
        return 1 if problems else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
