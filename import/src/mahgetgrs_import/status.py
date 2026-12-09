"""``make status``: the counts by department, into README.md between its status markers (import.md 1.2 §I6);
printed too."""

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path

from mahgetgrs_import.lib.infos import InfoStore, now_utc, on_hf

START, END = "<!-- status: written by `make status` -->", "<!-- /status -->"
COLUMNS = ("GRs", "on HuggingFace", "downloaded here", "on the Wayback Machine", "on archive.org", "download failed")


def table(store: InfoStore) -> str:
    by_dept: dict[str, Counter] = defaultdict(Counter)
    for key in store.rows["urlinfos"]:
        row = by_dept[store.where[key][0]]
        row["GRs"] += 1
        dl = store.get("downloadinfos", key)
        row["on HuggingFace"] += on_hf(store.get("hfinfos", key))
        row["downloaded here"] += dl["status"] == "success" and not on_hf(store.get("hfinfos", key))
        row["on the Wayback Machine"] += store.get("waybackinfos", key)["status"] == "success"
        row["on archive.org"] += store.get("archiveinfos", key)["status"] == "success"
        row["download failed"] += dl["status"] == "failed"
    lines = ["| department | " + " | ".join(COLUMNS) + " |", "|---|" + "---:|" * len(COLUMNS)]
    total = Counter()
    for dept in sorted(by_dept):
        total.update(by_dept[dept])
        lines.append(f"| {dept} | " + " | ".join(str(by_dept[dept][c]) for c in COLUMNS) + " |")
    lines.append("| **all** | " + " | ".join(f"**{total[c]}**" for c in COLUMNS) + " |")
    return "\n".join(lines)


def run(infos_root: Path, readme: Path = Path("README.md")) -> str:
    store = InfoStore(infos_root).load(strict=False)
    block = f"{START}\n\nAs of {now_utc()}.\n\n{table(store)}\n\n{END}"
    if readme.exists():
        text = readme.read_text(encoding="utf-8")
        if START in text and END in text:
            head, rest = text.split(START, 1)
            text = head + block + rest.split(END, 1)[1]
        else:
            text = text.rstrip("\n") + "\n\n## Status\n\n" + block + "\n"
        readme.write_text(text, encoding="utf-8")
    return block
