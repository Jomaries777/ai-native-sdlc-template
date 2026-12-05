"""AC-004 [abuse]: no drill run, scheduled or manual, ever targets production."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from drill_helpers import CURRENT, PREVIOUS, dispatches, drill, flag, history, scenario

# Production rollbacks in the history must never be read as staging releases.
PROD_HISTORY = history("rollback production v9.9.9", "rollback production v9.9.8")


@pytest.mark.acceptance
@pytest.mark.parametrize(
    ("rules", "deploys_on"),
    [
        (scenario(rollbacks=PROD_HISTORY), True),
        (scenario(rollbacks=PROD_HISTORY, back_exit=1, forward_exit=1), True),
        (scenario(rollbacks=PROD_HISTORY), False),
        (scenario(rollbacks=PROD_HISTORY, release_exists=False), True),
    ],
    ids=["pass", "fail", "deploys-off", "skip"],
)
@pytest.mark.parametrize("command", ["plan", "run"])
def test_ac_004_drill_never_production(
    fake_gh: Callable[..., Path],
    gh_calls: Callable[[Path], list[list[str]]],
    rules: list[dict[str, Any]],
    deploys_on: bool,
    command: str,
) -> None:
    log = fake_gh(rules)
    args = [command] + (["--run-id", "555"] if command == "run" else [])

    drill(*args, deploys_on=deploys_on)

    calls = gh_calls(log)
    assert not [c for c in calls if any("production" in arg for arg in c)]
    assert {flag(c, "tag") for c in dispatches(calls)} <= {PREVIOUS, CURRENT}
