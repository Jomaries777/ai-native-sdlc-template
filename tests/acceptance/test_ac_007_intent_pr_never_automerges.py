"""AC-007: a monitor intent PR opens as a draft and is never set to merge by itself."""

from collections.abc import Callable
from pathlib import Path

import pytest
from monitor_helpers import detect, scenario


@pytest.mark.acceptance
@pytest.mark.parametrize(
    ("recent_passes", "pr_open"), [(4, False), (3, False), (4, True), (3, True)]
)
def test_ac_007_intent_pr_never_automerges(
    tmp_path: Path,
    fake_gh: Callable[..., Path],
    gh_calls: Callable[[Path], list[list[str]]],
    recent_passes: int,
    pr_open: bool,
) -> None:
    log = fake_gh(scenario(recent_passes=recent_passes, pr_open=pr_open))

    result, _ = detect(tmp_path)

    assert result.returncode == 0, result.stderr
    calls = gh_calls(log)
    creates = [c for c in calls if c[:2] == ["pr", "create"]]
    assert len(creates) == (0 if pr_open else 1)
    assert all("--draft" in c for c in creates)
    assert not [c for c in calls if c[:2] in (["pr", "merge"], ["pr", "ready"], ["pr", "review"])]
    assert not [c for c in calls if "--auto" in c or "auto-merge" in " ".join(c).lower()]
    assert not [c for c in calls if c[:2] == ["api", "graphql"]]  # e.g. enablePullRequestAutoMerge
    writes = [c[c.index("-X") + 2] for c in calls if c[0] == "api" and "-X" in c]
    assert not [path for path in writes if "/pulls" in path]  # no API merge, review or edit
