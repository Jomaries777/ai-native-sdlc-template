"""AC-008: a writer's `intent` label opens a draft PR adding one intent file, linked both ways."""

from collections.abc import Callable
from pathlib import Path

import pytest
from issue_helpers import BRANCH, ISSUE_URL, PR_URL, chain, option, scenario, written_files

HEADINGS = ["## Problem", "## Outcome", "## Users and systems affected", "## Constraints",
            "## Out of scope", "## Open questions"]  # fmt: skip


@pytest.mark.acceptance
def test_ac_008_label_opens_intent_pr(
    tmp_path: Path,
    fake_gh: Callable[..., Path],
    gh_calls: Callable[[Path], list[list[str]]],
    git_repo: Callable[..., Path],
) -> None:
    log = fake_gh(scenario())
    flow = chain(tmp_path, git_repo)

    result = flow.run()

    assert result.returncode == 0, result.stdout + result.stderr
    calls = gh_calls(log)
    ((path, text),) = written_files(calls).items()
    assert path == "intents/faster-builds.md"
    lines = text.splitlines()
    positions = [lines.index(h) for h in HEADINGS]
    assert positions == sorted(positions)
    assert f"Source: {ISSUE_URL}" in lines
    (create,) = [c for c in calls if c[:2] == ["pr", "create"]]
    assert "--draft" in create and option(create, "--head") == BRANCH
    assert "#12" in option(create, "--body")
    (comment,) = [c for c in calls if c[:2] == ["issue", "comment"]]
    assert comment[2] == "12" and PR_URL in option(comment, "--body")
