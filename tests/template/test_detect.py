"""TPL-025: scripts/detect.py scores CI history against bands.yaml (no network)."""

import json
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

import pytest

from tests.conftest import ROOT, load_script

sys.path.insert(0, str(ROOT / "scripts"))  # detect.py imports its siblings gh_cli, intent_pr
detect = load_script("scripts/detect.py")
PR_URL = "https://github.com/me/demo/pull/8"
ISSUE_URL = "https://github.com/me/demo/issues/7"
CONFIG = detect.load_bands(ROOT / "bands.yaml")


def outcomes(recent_passes: int, baseline_passes: int, recent: int = 5, window: int = 30):
    """Newest-first outcomes with the given pass counts."""
    newest = [True] * recent_passes + [False] * (recent - recent_passes)
    older = [True] * baseline_passes + [False] * (window - baseline_passes)
    return newest + older


class FakeGh:
    def __init__(
        self,
        runs: list[dict[str, str]],
        open_issues: list[dict[str, object]],
        open_prs: list[dict[str, object]] | None = None,
        pr_fails: bool = False,
        pr_list_raw: str | None = None,
    ) -> None:
        self.runs, self.open_issues = runs, open_issues
        self.open_prs, self.pr_fails = open_prs or [], pr_fails
        self.pr_list_raw = pr_list_raw
        self.calls: list[list[str]] = []

    def __call__(self, cmd: Sequence[str]) -> str:
        cmd = list(cmd)
        self.calls.append(cmd)
        if cmd[:3] == ["gh", "run", "list"]:
            return json.dumps(self.runs)
        if cmd[:3] == ["gh", "issue", "list"]:
            return json.dumps(self.open_issues)
        if cmd[:3] == ["gh", "issue", "create"]:
            return f"{ISSUE_URL}\n"
        if cmd[:2] == ["gh", "api"] and "/pulls?" in cmd[2]:
            if self.pr_list_raw is not None:
                return self.pr_list_raw
            return json.dumps([rest_pr(pr) for pr in self.open_prs])
        if cmd[:3] == ["gh", "pr", "create"]:
            if self.pr_fails:
                raise subprocess.CalledProcessError(
                    1, cmd, stderr="GitHub Actions is not permitted to create pull requests"
                )
            return f"{PR_URL}\n"
        if cmd[:2] == ["gh", "api"] and "--jq" in cmd:
            return "abc123\n"
        return ""

    def created(self) -> list[list[str]]:
        return [c for c in self.calls if c[:3] == ["gh", "issue", "create"]]

    def named(self, *prefix: str) -> list[list[str]]:
        return [c for c in self.calls if tuple(c[1 : 1 + len(prefix)]) == prefix]


def rest_pr(pr: dict[str, object]) -> dict[str, object]:
    """A REST `pulls` entry; isCrossRepository True means its head is a fork."""
    head = "someone/demo" if pr.get("isCrossRepository") else "me/demo"
    return {
        "number": pr["number"],
        "html_url": pr["url"],
        "head": {"repo": {"full_name": head}},
        "base": {"repo": {"full_name": "me/demo"}},
    }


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


def test_tpl_025_two_sigma_opens_intent_pr_and_alert(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """2 sigma -> a draft intent PR, and one alert issue that links the run and the PR."""
    monkeypatch.setenv("GITHUB_SERVER_URL", "https://github.com")
    monkeypatch.setenv("GITHUB_REPOSITORY", "me/demo")
    monkeypatch.setenv("GITHUB_RUN_ID", "999")
    runs = [{"conclusion": "success" if ok else "failure"} for ok in outcomes(4, 30)]
    gh = FakeGh(runs, [])
    output = tmp_path / "out"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    assert detect.main([], runner=gh) == 0
    (create,) = gh.created()
    body = create[create.index("--body") + 1]
    assert "https://github.com/me/demo/actions/runs/999" in body
    assert "## Problem" not in body  # the draft lives in the PR now
    (pr,) = gh.named("pr", "create")
    assert "--draft" in pr
    (comment,) = gh.named("issue", "comment")
    assert comment[3] == ISSUE_URL and PR_URL in comment[comment.index("--body") + 1]
    assert "level=2\n" in output.read_text()
    assert f"intent_pr={PR_URL}\n" in output.read_text()
    assert f"alert_issue={ISSUE_URL}\n" in output.read_text()  # the 3 sigma prompt uses it


def test_intent_draft_follows_the_write_intent_template() -> None:
    result = detect.evaluate(outcomes(4, 30), CONFIG)
    text = detect.intent_draft(result, CONFIG, "https://run", ISSUE_URL)
    headings = [line for line in text.splitlines() if line.startswith("## ")]
    assert headings == [
        "## Problem",
        "## Outcome",
        "## Users and systems affected",
        "## Constraints",
        "## Out of scope",
        "## Open questions",
    ]
    assert "Source: https://run" in text and ISSUE_URL in text


def test_existing_issue_and_pr_are_not_duplicated() -> None:
    runs = [{"conclusion": "success" if ok else "failure"} for ok in outcomes(0, 30)]
    issues: list[dict[str, object]] = [
        {
            "number": 7,
            "title": detect.ISSUE_TITLE,
            "url": ISSUE_URL,
            "labels": [{"name": "monitor"}],
        }
    ]
    gh = FakeGh(runs, issues, open_prs=[{"number": 8, "url": PR_URL}])
    assert detect.main([], runner=gh) == 0
    assert gh.created() == []
    assert gh.named("pr", "create") == []
    assert len(gh.named("pr", "comment")) == 1
    assert gh.named("issue", "comment") == []


def test_strangers_issue_with_the_alert_title_is_ignored() -> None:
    """Anyone can open an issue titled like the alert; only a `monitor`-labelled one is reused."""
    runs = [{"conclusion": "success" if ok else "failure"} for ok in outcomes(0, 30)]
    stranger: list[dict[str, object]] = [
        {"number": 9, "title": detect.ISSUE_TITLE, "url": "https://x/issues/9", "labels": []}
    ]
    gh = FakeGh(runs, stranger)
    assert detect.main([], runner=gh) == 0
    (listed,) = gh.named("issue", "list")
    assert listed[listed.index("--label") + 1] == "monitor"
    (created,) = gh.created()
    assert created[created.index("--label") + 1] == "monitor"
    assert all("issues/9" not in arg for call in gh.calls for arg in call)


def test_intent_pr_failure_still_alerts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The alert issue never depends on the PR: a failed PR is reported on the issue."""
    runs = [{"conclusion": "success" if ok else "failure"} for ok in outcomes(4, 30)]
    gh = FakeGh(runs, [], pr_fails=True)
    output = tmp_path / "out"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    assert detect.main([], runner=gh) == 0
    assert len(gh.created()) == 1
    (comment,) = gh.named("issue", "comment")
    assert "could not open" in comment[comment.index("--body") + 1].lower()
    assert "::warning::" in capsys.readouterr().out
    assert "intent_pr=\n" in output.read_text()
    assert f"alert_issue={ISSUE_URL}\n" in output.read_text()


def test_fork_pr_does_not_count_as_the_intent_pr() -> None:
    """Review H1: an outsider's PR on the same branch name is never linked or commented."""
    runs = [{"conclusion": "success" if ok else "failure"} for ok in outcomes(4, 30)]
    fork: dict[str, object] = {"number": 9, "url": "https://fork/9", "isCrossRepository": True}
    gh = FakeGh(runs, [], open_prs=[fork])
    assert detect.main([], runner=gh) == 0
    assert len(gh.named("pr", "create")) == 1
    assert gh.named("pr", "comment") == []
    assert "https://fork/9" not in json.dumps(gh.calls)


def test_odd_gh_output_still_alerts(capsys: pytest.CaptureFixture[str]) -> None:
    """Review L3: odd `gh pr list` output is reported on the alert issue; exit 0."""
    runs = [{"conclusion": "success" if ok else "failure"} for ok in outcomes(4, 30)]
    gh = FakeGh(runs, [], pr_list_raw='{"unexpected": 1}')
    assert detect.main([], runner=gh) == 0
    assert len(gh.created()) == 1
    (comment,) = gh.named("issue", "comment")
    assert "could not open" in comment[comment.index("--body") + 1].lower()
    assert "::warning::" in capsys.readouterr().out


def test_dry_run_never_opens_issues(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    runs = [{"conclusion": "success" if ok else "failure"} for ok in outcomes(0, 30)]
    gh = FakeGh(runs, [])
    assert detect.main(["--dry-run"], runner=gh) == 0
    assert gh.created() == []
    assert gh.named("pr", "create") == []
    assert [c for c in gh.calls if c[1] != "run"] == []


def test_run_returns_stdout() -> None:
    assert detect.run(["echo", "ok"]) == "ok\n"
