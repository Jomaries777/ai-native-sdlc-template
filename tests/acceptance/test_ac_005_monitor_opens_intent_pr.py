"""AC-005: a monitor breach opens a PR adding one write-intent file that links run and alert."""

import re
from collections.abc import Callable
from pathlib import Path

import pytest
from monitor_helpers import (
    BRANCH,
    ISSUE_URL,
    PR_URL,
    RUN_LINK,
    detect,
    field,
    option,
    scenario,
    written_file,
)

HEADINGS = [
    "## Problem",
    "## Outcome",
    "## Users and systems affected",
    "## Constraints",
    "## Out of scope",
    "## Open questions",
]


@pytest.mark.acceptance
def test_ac_005_monitor_opens_intent_pr(
    tmp_path: Path,
    fake_gh: Callable[..., Path],
    gh_calls: Callable[[Path], list[list[str]]],
) -> None:
    log = fake_gh(scenario(recent_passes=4))

    result, outputs = detect(tmp_path)

    assert result.returncode == 0, result.stderr
    calls = gh_calls(log)
    (ref,) = [c for c in calls if c[:4] == ["api", "-X", "POST", "repos/{owner}/{repo}/git/refs"]]
    assert field(ref, "ref") == f"refs/heads/{BRANCH}"
    (put,) = [c for c in calls if c[:3] == ["api", "-X", "PUT"]]
    assert field(put, "branch") == BRANCH
    path, text = written_file(put)
    assert re.fullmatch(r"intents/[a-z0-9]+(-[a-z0-9]+)*\.md", path), path
    assert text.startswith("# Intent:")
    positions = [text.index(h) for h in HEADINGS]
    assert positions == sorted(positions)
    assert f"Source: {RUN_LINK}" in text
    assert ISSUE_URL in text  # the alert raised for this breach
    (create,) = [c for c in calls if c[:2] == ["pr", "create"]]
    assert "--draft" in create
    assert option(create, "--head") == BRANCH
    (comment,) = [c for c in calls if c[:2] == ["issue", "comment"]]
    assert PR_URL in option(comment, "--body")
    assert f"intent_pr={PR_URL}\n" in outputs
