"""Spec 001 US4 workflow guards: indicators.yml (contracts/workflows.md)."""

from pathlib import Path
from typing import Any

import yaml

WF = Path(__file__).resolve().parents[2] / ".github/workflows"


def load(name: str) -> dict[Any, Any]:
    data: dict[Any, Any] = yaml.safe_load((WF / name).read_text())
    data["on"] = data.pop(True, data.get("on"))
    return data


def steps() -> list[dict[str, Any]]:
    (job,) = load("indicators.yml")["jobs"].values()
    return list(job["steps"])


def test_indicators_runs_saturday_after_the_drill_and_by_hand() -> None:
    """R11: Saturday 02:00 UTC, two hours after the drill, so it reports that day's drill."""
    on = load("indicators.yml")["on"]
    assert on["schedule"] == [{"cron": "0 2 * * 6"}]
    assert "workflow_dispatch" in on
    assert set(on) == {"schedule", "workflow_dispatch"}


def test_indicators_least_privilege() -> None:
    assert load("indicators.yml")["permissions"] == {
        "contents": "read",
        "issues": "write",
        "actions": "read",
        "pull-requests": "read",
    }


def test_indicators_checks_out_full_history() -> None:
    """Plan and Design read specs/ git history, so a shallow clone would undercount."""
    (checkout,) = [s for s in steps() if str(s.get("uses", "")).startswith("actions/checkout@")]
    assert checkout["with"]["fetch-depth"] == 0


def test_indicators_publishes_the_report() -> None:
    runs = [str(s.get("run", "")) for s in steps()]
    (report,) = [r for r in runs if "scripts/indicators.py" in r]
    assert "--dry-run" not in report
