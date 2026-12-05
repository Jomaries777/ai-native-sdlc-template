"""scripts/gh_cli.py: the shared gh helpers for drill, intent PRs and indicators (spec 001)."""

import json
import os
import subprocess
from collections.abc import Sequence
from pathlib import Path

import pytest

from tests.conftest import ROOT, load_script

gh_cli = load_script("scripts/gh_cli.py")
FAKE_GH = ROOT / "tests/acceptance/fakes"


class Recorder:
    """Injectable runner: answers by argv prefix, records every call."""

    def __init__(self, answers: dict[tuple[str, ...], str] | None = None) -> None:
        self.answers = answers or {}
        self.calls: list[list[str]] = []

    def __call__(self, cmd: Sequence[str]) -> str:
        cmd = list(cmd)
        self.calls.append(cmd)
        for prefix, out in self.answers.items():
            if tuple(cmd[: len(prefix)]) == prefix:
                return out
        return ""

    def made(self, *prefix: str) -> list[list[str]]:
        return [c for c in self.calls if tuple(c[: len(prefix)]) == prefix]


def test_run_json_parses_output() -> None:
    gh = Recorder({("gh", "pr", "list"): '[{"number": 3}]'})
    assert gh_cli.run_json(["gh", "pr", "list"], gh) == [{"number": 3}]


def test_run_json_empty_output_is_none() -> None:
    assert gh_cli.run_json(["gh", "api", "x"], Recorder()) is None


def test_find_or_open_issue_opens_when_none_match() -> None:
    gh = Recorder(
        {
            ("gh", "issue", "list"): json.dumps([{"number": 4, "title": "Other", "url": "u4"}]),
            ("gh", "issue", "create"): "https://github.com/me/demo/issues/9\n",
        }
    )
    outcome, url = gh_cli.find_or_open_issue("Drill: staging rollback failed", "body", gh)
    assert (outcome, url) == ("opened", "https://github.com/me/demo/issues/9")
    (create,) = gh.made("gh", "issue", "create")
    assert create[create.index("--title") + 1] == "Drill: staging rollback failed"
    assert create[create.index("--body") + 1] == "body"


def test_find_or_open_issue_finds_exact_title_only() -> None:
    open_issues = [
        {"number": 5, "title": "Drill: staging rollback failed (old)", "url": "u5"},
        {"number": 6, "title": "Drill: staging rollback failed", "url": "u6"},
    ]
    gh = Recorder({("gh", "issue", "list"): json.dumps(open_issues)})
    assert gh_cli.find_or_open_issue("Drill: staging rollback failed", "b", gh) == ("found", "u6")
    assert not gh.made("gh", "issue", "create")


def test_find_or_open_issue_passes_labels() -> None:
    gh = Recorder({("gh", "issue", "list"): "[]", ("gh", "issue", "create"): "u1"})
    gh_cli.find_or_open_issue("T", "b", gh, labels=("indicators",))
    (create,) = gh.made("gh", "issue", "create")
    assert create[create.index("--label") + 1] == "indicators"


def test_close_issues_with_label_keeps_one() -> None:
    gh = Recorder({("gh", "issue", "list"): json.dumps([{"number": 1}, {"number": 2}])})
    assert gh_cli.close_issues_with_label("indicators", keep=2, runner=gh) == [1]
    assert gh.made("gh", "issue", "close") == [["gh", "issue", "close", "1"]]
    (listing,) = gh.made("gh", "issue", "list")
    assert listing[listing.index("--label") + 1] == "indicators"
    assert listing[listing.index("--state") + 1] == "open"


def test_close_issues_with_label_none_open() -> None:
    gh = Recorder({("gh", "issue", "list"): "[]"})
    assert gh_cli.close_issues_with_label("indicators", keep=None, runner=gh) == []


def test_run_raises_on_gh_failure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The real runner reaches gh on PATH and surfaces failures (checked against the fake)."""
    scenario = tmp_path / "s.json"
    scenario.write_text(json.dumps([{"match": ["api", "ok"], "stdout": {"a": 1}}]))
    monkeypatch.setenv("FAKE_GH_SCENARIO", str(scenario))
    monkeypatch.setenv("FAKE_GH_LOG", str(tmp_path / "log.jsonl"))
    monkeypatch.setenv("PATH", f"{FAKE_GH}{os.pathsep}{os.environ['PATH']}")
    assert gh_cli.run_json(["gh", "api", "ok"]) == {"a": 1}
    with pytest.raises(subprocess.CalledProcessError):
        gh_cli.run(["gh", "api", "missing"])
