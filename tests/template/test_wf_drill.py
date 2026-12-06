"""Spec 001 US1 workflow guards: rollback-drill.yml, rollback.yml, deploy-staging.yml."""

import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

WF = Path(__file__).resolve().parents[2] / ".github/workflows"


def load(name: str) -> dict[Any, Any]:
    data: dict[Any, Any] = yaml.safe_load((WF / name).read_text())
    data["on"] = data.pop(True, data.get("on"))
    return data


def test_drill_triggers_have_no_inputs() -> None:
    """AC-004 [abuse]: nobody can hand the drill a target or a tag."""
    on = load("rollback-drill.yml")["on"]
    assert on["schedule"] == [{"cron": "0 0 * * 6"}]
    assert not (on["workflow_dispatch"] or {}).get("inputs")
    assert set(on) == {"schedule", "workflow_dispatch"}


def test_drill_never_mentions_production() -> None:
    assert "production" not in (WF / "rollback-drill.yml").read_text().lower()


def test_drill_least_privilege_and_concurrency() -> None:
    drill = load("rollback-drill.yml")
    assert drill["permissions"] == {"contents": "read", "actions": "write", "issues": "write"}
    assert drill["concurrency"] == {"group": "rollback-drill", "cancel-in-progress": False}


def test_drill_runs_plan_then_run() -> None:
    job = next(iter(load("rollback-drill.yml")["jobs"].values()))
    assert job["env"]["DEPLOY_ENABLED"] == "${{ vars.DEPLOY_ENABLED }}"
    runs = [s.get("run", "") for s in job["steps"]]
    plan = next(i for i, r in enumerate(runs) if "scripts/drill.py plan" in r)
    run = next(i for i, r in enumerate(runs) if "scripts/drill.py run" in r)
    assert plan < run
    assert job["steps"][plan]["id"] == "plan"
    assert job["steps"][run]["if"] == "steps.plan.outputs.state == 'ready'"
    assert '--run-id "$GITHUB_RUN_ID" --attempt "$GITHUB_RUN_ATTEMPT"' in runs[run]


def test_rollback_run_name_carries_target_tag_and_drill_id() -> None:
    rollback = load("rollback.yml")
    assert "${{ inputs.target }} ${{ inputs.tag }}" in rollback["run-name"]
    assert "inputs.drill_id" in rollback["run-name"]
    drill_id = rollback["on"]["workflow_dispatch"]["inputs"]["drill_id"]
    assert drill_id == {
        "description": drill_id["description"],
        "required": False,
        "type": "string",
        "default": "",
    }
    job = next(iter(rollback["jobs"].values()))
    assert job["env"]["DRILL_ID"] == "${{ inputs.drill_id }}"


@pytest.mark.parametrize(
    ("drill_id", "target", "ok"),
    [("", "production", True), ("555-1-back", "staging", True),
     ("555-2-forward", "staging", True), ("555-back", "staging", False),
     ("555", "staging", False), ("555-1-back; rm -rf /", "staging", False),
     ("x-1-back", "staging", False), ("$(id)-1-back", "staging", False),
     ("555-1-back", "production", False)],
)  # fmt: skip
def test_rollback_validates_drill_id(drill_id: str, target: str, ok: bool) -> None:
    """[abuse]: the drill id arrives via env, is checked first, and only ever with staging."""
    first = next(iter(load("rollback.yml")["jobs"].values()))["steps"][0]
    env = {"TAG": "v1.2.3", "DRILL_ID": drill_id, "TARGET": target}
    result = subprocess.run(["bash", "-c", first["run"]], env=env, check=False)
    assert (result.returncode == 0) is ok


def test_deploy_staging_run_name() -> None:
    assert load("deploy-staging.yml")["run-name"] == "deploy-staging ${{ inputs.tag }}"


def test_drill_queues_behind_staging_deploys() -> None:
    """Spec Edge Cases, R4: staging rollbacks and deploys share one concurrency group."""
    rollback_group = load("rollback.yml")["concurrency"]["group"]
    staging_group = load("deploy-staging.yml")["concurrency"]["group"]
    assert rollback_group.replace("${{ inputs.target }}", "staging") == staging_group
