"""AC-001: the weekly drill rolls staging back to A, checks it, and returns it to B."""

from collections.abc import Callable
from pathlib import Path

import pytest
from drill_helpers import CURRENT, PREVIOUS, dispatches, drill, flag, scenario


@pytest.mark.acceptance
def test_ac_001_drill_round_trip(
    fake_gh: Callable[..., Path], gh_calls: Callable[[Path], list[list[str]]]
) -> None:
    log = fake_gh(scenario())

    result = drill("run", "--run-id", "555")

    assert result.returncode == 0, result.stderr
    back, forward = dispatches(gh_calls(log))
    assert (flag(back, "tag"), flag(forward, "tag")) == (PREVIOUS, CURRENT)
    assert flag(back, "target") == flag(forward, "target") == "staging"
    assert (flag(back, "drill_id"), flag(forward, "drill_id")) == ("555-1-back", "555-1-forward")
    assert "pass" in result.stdout
    assert PREVIOUS in result.stdout and CURRENT in result.stdout
    assert not [c for c in gh_calls(log) if c[:2] == ["issue", "create"]]
