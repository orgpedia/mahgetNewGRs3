"""hf_squash: squashes only when the history has more than one commit; DRY_RUN counts."""

import huggingface_hub

from mahgetgrs_import import hf_squash


class FakeApi:
    def __init__(self, commits):
        self.commits, self.squashed = list(range(commits)), []

    def list_repo_commits(self, repo_id, repo_type=None):
        assert repo_type == "dataset"
        return self.commits

    def super_squash_history(self, repo_id, repo_type=None, commit_message=None):
        assert repo_type == "dataset"
        self.squashed.append(repo_id)
        self.commits = [0]


def _with(monkeypatch, commits):
    api = FakeApi(commits)
    monkeypatch.setattr(huggingface_hub, "HfApi", lambda: api)
    return api


def test_squashes_a_long_history(monkeypatch):
    api = _with(monkeypatch, 5)
    counts = hf_squash.run("Orgpedia/mahGRs")
    assert api.squashed == ["Orgpedia/mahGRs"] and counts["commits before"] == 5 and counts["commits after"] == 1


def test_one_commit_is_left_alone(monkeypatch):
    api = _with(monkeypatch, 1)
    assert hf_squash.run("Orgpedia/mahGRs")["nothing to do (one commit already)"] == 1 and not api.squashed


def test_dry_run_squashes_nothing(monkeypatch):
    api = _with(monkeypatch, 3)
    assert hf_squash.run("Orgpedia/mahGRs", dry_run=True)["would squash"] == 1 and not api.squashed
