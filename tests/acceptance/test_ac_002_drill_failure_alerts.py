"""AC-002: a failed health check still returns staging to B and alerts like a monitor breach."""

from collections.abc import Callable
from pathlib import Path

import pytest
from drill_helpers import CURRENT, PREVIOUS, dispatches, drill, flag, scenario


@pytest.mark.acceptance
def test_ac_002_drill_failure_alerts(
    fake_gh: Callable[..., Path], gh_calls: Callable[[Path], list[list[str]]]
) -> None:
    log = fake_gh(scenario(back_exit=1))

    result = drill("run", "--run-id", "555")

    assert result.returncode == 1
    calls = gh_calls(log)
    assert [flag(c, "tag") for c in dispatches(calls)] == [PREVIOUS, CURRENT]  # forward still ran
    (create,) = [c for c in calls if c[:2] == ["issue", "create"]]
    assert create[create.index("--title") + 1] == "Drill: staging rollback failed"
    body = create[create.index("--body") + 1]
    assert "https://github.com/me/demo/actions/runs/101" in body  # the failed step's run
    assert "https://github.com/me/demo/actions/runs/555" in body  # the drill run itself
    assert f"left on {CURRENT}" in body  # DrillResult.left_on
    assert "fail" in result.stdout
