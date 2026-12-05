"""AC-006: the same breach again comments on the open intent PR instead of opening another."""

from collections.abc import Callable
from pathlib import Path

import pytest
from monitor_helpers import PR_URL, RUN_LINK, detect, option, scenario


@pytest.mark.acceptance
def test_ac_006_monitor_no_duplicate_pr(
    tmp_path: Path,
    fake_gh: Callable[..., Path],
    gh_calls: Callable[[Path], list[list[str]]],
) -> None:
    log = fake_gh(scenario(recent_passes=4, pr_open=True, issue_open=True))

    result, outputs = detect(tmp_path)

    assert result.returncode == 0, result.stderr
    calls = gh_calls(log)
    assert not [c for c in calls if c[:2] == ["pr", "create"]]
    assert not [c for c in calls if c[0] == "api" and "-X" in c]  # no branch, no file
    (comment,) = [c for c in calls if c[:2] == ["pr", "comment"]]
    assert comment[2] == PR_URL
    assert RUN_LINK in option(comment, "--body")
    assert f"intent_pr={PR_URL}\n" in outputs
