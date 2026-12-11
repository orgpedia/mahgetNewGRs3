"""``make hf_squash``: the dataset's history squashed into one commit, so the old versions of the month zips that
``push_hf`` rewrote stop taking space (import.md 1.3 §I7c). The weekend jobs run it after ``push_hf``.

It cannot be undone: every older commit of the dataset goes, and with it every revision a reader may have pinned. The
files as they are now stay, and so do the hfinfos (they name a path and a member, never a revision). Nothing is done
when the history is one commit already. Only the one writer runs it: never while a push may be going on."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone


def run(dataset: str, dry_run: bool = False) -> Counter:
    from huggingface_hub import HfApi

    api = HfApi()
    commits = api.list_repo_commits(dataset, repo_type="dataset")
    counts = Counter({"commits before": len(commits)})
    if len(commits) <= 1:
        counts["nothing to do (one commit already)"] = 1
        return counts
    if dry_run:
        counts["would squash"] = 1
        return counts
    api.super_squash_history(dataset, repo_type="dataset",
                             commit_message=f"Squashed {len(commits)} commits: {datetime.now(timezone.utc):%Y-%m-%d}")
    counts["commits after"] = len(api.list_repo_commits(dataset, repo_type="dataset"))
    return counts
