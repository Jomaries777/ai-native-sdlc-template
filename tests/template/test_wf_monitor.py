"""Spec 001 US2 workflow guard: monitor.yml hands its 3 sigma diagnosis to the intent PR."""

from pathlib import Path
from typing import Any

import yaml

WF = Path(__file__).resolve().parents[2] / ".github/workflows"


def load(name: str) -> dict[Any, Any]:
    data: dict[Any, Any] = yaml.safe_load((WF / name).read_text())
    data["on"] = data.pop(True, data.get("on"))
    return data


def claude_step() -> dict[str, Any]:
    steps = load("monitor.yml")["jobs"]["detect"]["steps"]
    return next(s for s in steps if "claude-code-action" in s.get("uses", ""))


def test_monitor_schedule_and_permissions_unchanged() -> None:
    """TPL-025 still holds: daily cron, the same permission set."""
    monitor = load("monitor.yml")
    assert monitor["on"]["schedule"] == [{"cron": "0 1 * * *"}]
    assert monitor["permissions"] == {
        "contents": "write",
        "pull-requests": "write",
        "issues": "write",
        "actions": "write",
        "id-token": "write",
    }


def test_three_sigma_prompt_points_at_the_intent_pr() -> None:
    prompt = claude_step()["with"]["prompt"]
    assert "${{ steps.detect.outputs.intent_pr }}" in prompt
    assert "in the issue you open" not in prompt


def test_three_sigma_prompt_never_finds_the_issue_by_title() -> None:
    """Anyone can open an issue titled like the alert: name the labelled one detect.py used."""
    prompt = claude_step()["with"]["prompt"]
    assert "${{ steps.detect.outputs.alert_issue }}" in prompt
    assert "titled" not in prompt


def test_monitor_runs_one_at_a_time() -> None:
    """Review M2: a manual run never races the cron run on the intent branch."""
    assert load("monitor.yml")["concurrency"] == {"group": "monitor", "cancel-in-progress": False}
