"""AC-003: deploys off, one staging release, or a deleted release -> green notice, no alert."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from drill_helpers import CURRENT, drill, history, scenario


@pytest.mark.acceptance
@pytest.mark.parametrize(
    ("rules", "deploys_on", "reason"),
    [
        (scenario(), False, "deploys off"),
        (scenario(deploys=history(f"deploy-staging {CURRENT}")), True,
         "fewer than two staging releases"),
        (scenario(release_exists=False), True, "previous release missing"),
    ],
    ids=["deploys-off", "one-release", "release-deleted"],
)  # fmt: skip
@pytest.mark.parametrize("command", ["plan", "run"])
def test_ac_003_drill_skips_quietly(
    fake_gh: Callable[..., Path],
    gh_calls: Callable[[Path], list[list[str]]],
    rules: list[dict[str, Any]],
    deploys_on: bool,
    reason: str,
    command: str,
) -> None:
    log = fake_gh(rules)
    args = [command] + (["--run-id", "555"] if command == "run" else [])

    result = drill(*args, deploys_on=deploys_on)

    assert result.returncode == 0, result.stderr
    assert "::notice::" in result.stdout
    assert reason in result.stdout  # DrillPlan.reason
    calls = gh_calls(log)
    assert not [c for c in calls if c[:2] in (["workflow", "run"], ["issue", "create"])]
