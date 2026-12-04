"""TPL-025: scripts/detect.py scores CI history against bands.yaml (no network)."""

import json
from collections.abc import Sequence
from pathlib import Path

import pytest

from tests.conftest import ROOT, load_script

detect = load_script("scripts/detect.py")
CONFIG = detect.load_bands(ROOT / "bands.yaml")


def outcomes(recent_passes: int, baseline_passes: int, recent: int = 5, window: int = 30):
    """Newest-first outcomes with the given pass counts."""
    newest = [True] * recent_passes + [False] * (recent - recent_passes)
    older = [True] * baseline_passes + [False] * (window - baseline_passes)
    return newest + older


class FakeGh:
    def __init__(self, runs: list[dict[str, str]], open_issues: list[dict[str, object]]) -> None:
        self.runs, self.open_issues = runs, open_issues
        self.calls: list[list[str]] = []

    def __call__(self, cmd: Sequence[str]) -> str:
        cmd = list(cmd)
        self.calls.append(cmd)
        if cmd[:3] == ["gh", "run", "list"]:
            return json.dumps(self.runs)
        if cmd[:3] == ["gh", "issue", "list"]:
            return json.dumps(self.open_issues)
        return ""

    def created(self) -> list[list[str]]:
        return [c for c in self.calls if c[:3] == ["gh", "issue", "create"]]


def test_tpl_025_bands_are_sorted_and_complete() -> None:
    assert [b["sigma"] for b in CONFIG["bands"]] == [1, 2, 3]
    assert [b["action"] for b in CONFIG["bands"]] == ["log", "issue", "runbook"]
    assert CONFIG["bands"][-1]["runbook"] == "quarantine-flaky"


@pytest.mark.parametrize(
    ("recent_passes", "baseline_passes", "level"),
    [
        (5, 30, 0),  # all green
        (5, 25, 0),  # recent better than baseline
        (4, 30, 2),  # one failure after a perfect month -> issue, not a runbook
        (3, 30, 3),  # two failures -> runbook
        (0, 15, 2),  # all red vs a noisy 50% baseline: z = 2.24 -> issue
        (4, 24, 0),  # within normal noise of an 80% baseline
    ],
)
def test_tpl_025_levels(recent_passes: int, baseline_passes: int, level: int) -> None:
    result = detect.evaluate(outcomes(recent_passes, baseline_passes), CONFIG)
    assert result.level == level, result.reason


def test_tpl_025_runbook_name_at_three_sigma() -> None:
    result = detect.evaluate(outcomes(0, 30), CONFIG)
    assert (result.action, result.runbook) == ("runbook", "quarantine-flaky")


def test_tpl_025_not_enough_data() -> None:
    result = detect.evaluate([False] * 8, CONFIG)
    assert result.level == 0
    assert "not enough data" in result.reason


def test_fetch_ignores_cancelled_runs() -> None:
    gh = FakeGh(
        [{"conclusion": "success"}, {"conclusion": "cancelled"}, {"conclusion": "failure"}], []
    )
    assert detect.fetch_outcomes(CONFIG, gh) == [True, False]


def test_tpl_025_two_sigma_opens_one_issue(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """2 sigma -> one issue whose body is an intent draft; outputs for the workflow."""
    runs = [{"conclusion": "success" if ok else "failure"} for ok in outcomes(4, 30)]
    gh = FakeGh(runs, [])
    output = tmp_path / "out"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    assert detect.main([], runner=gh) == 0
    (create,) = gh.created()
    body = create[create.index("--body") + 1]
    assert body.startswith("# Intent:")
    assert "## Problem" in body
    assert "## Open questions" in body
    assert "level=2\n" in output.read_text()


def test_existing_issue_is_not_duplicated() -> None:
    runs = [{"conclusion": "success" if ok else "failure"} for ok in outcomes(0, 30)]
    gh = FakeGh(runs, [{"number": 9, "title": detect.ISSUE_TITLE}])
    assert detect.main([], runner=gh) == 0
    assert gh.created() == []


def test_dry_run_never_opens_issues(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    runs = [{"conclusion": "success" if ok else "failure"} for ok in outcomes(0, 30)]
    gh = FakeGh(runs, [])
    assert detect.main(["--dry-run"], runner=gh) == 0
    assert gh.created() == []


def test_run_returns_stdout() -> None:
    assert detect.run(["echo", "ok"]) == "ok\n"
