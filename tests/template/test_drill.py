"""scripts/drill.py: staging history, drill plan and result (spec 001 US1, data-model.md)."""

import json
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

import pytest

from tests.conftest import ROOT, load_script

sys.path.insert(0, str(ROOT / "scripts"))  # drill.py imports its sibling gh_cli
drill = load_script("scripts/drill.py")


def runs(*titles: str) -> str:
    return json.dumps(
        [
            {"displayTitle": t, "createdAt": f"2026-11-{28 - i:02d}T10:00:00Z"}
            for i, t in enumerate(titles)
        ]
    )


class Gh:
    def __init__(
        self,
        deploys: str = "[]",
        rollbacks: str = "[]",
        found: list[dict[str, object]] | None = None,
        release_ok: bool = True,
        failing_watch: Sequence[str] = (),
    ) -> None:
        self.deploys, self.rollbacks, self.release_ok = deploys, rollbacks, release_ok
        self.found = found or []
        self.failing_watch = set(failing_watch)
        self.calls: list[list[str]] = []

    def __call__(self, cmd: Sequence[str]) -> str:
        cmd = list(cmd)
        self.calls.append(cmd)
        if cmd[:5] == ["gh", "run", "list", "--workflow", "deploy-staging.yml"]:
            return self.deploys
        if cmd[:6] == ["gh", "run", "list", "--workflow", "rollback.yml", "--status"]:
            return self.rollbacks
        if cmd[:6] == ["gh", "run", "list", "--workflow", "rollback.yml", "--event"]:
            return json.dumps(self.found)
        if cmd[:3] == ["gh", "release", "view"] and not self.release_ok:
            raise subprocess.CalledProcessError(1, cmd)
        if cmd[:3] == ["gh", "run", "watch"] and cmd[3] in self.failing_watch:
            raise subprocess.CalledProcessError(1, cmd)
        if cmd[:3] == ["gh", "issue", "list"]:
            return "[]"
        if cmd[:3] == ["gh", "issue", "create"]:
            return "https://github.com/me/demo/issues/7"
        return ""


# --- StagingRelease.tag / .source: parsing run titles -------------------------------


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("deploy-staging v1.2.3", ("v1.2.3", "deploy")),
        ("deploy-staging v0.4.0-rc1", ("v0.4.0-rc1", "deploy")),
        ("rollback staging v1.2.3", ("v1.2.3", "rollback")),
        ("rollback staging v1.2.3 drill 9-back", None),  # drill runs are excluded
        ("rollback production v1.2.3", None),
        ("deploy-staging v1.2", None),
        ("deploy-staging v1.2.3; rm -rf /", None),
        ("deploy-staging $(id)", None),
        ("rollback", None),
        ("rollback staging", None),
    ],
)
def test_parse_title(title: str, expected: tuple[str, str] | None) -> None:
    release = drill.parse_title(title, "2026-11-28T10:00:00Z")
    got = None if release is None else (release.tag, release.source)
    assert got == expected


def test_history_merges_newest_first_and_skips_drills() -> None:
    gh = Gh(
        deploys=runs("deploy-staging v1.1.0", "deploy-staging v1.0.0"),
        rollbacks=json.dumps(
            [
                {"displayTitle": "rollback staging v1.0.0 drill 1-back",
                 "createdAt": "2026-11-29T10:00:00Z"},
                {"displayTitle": "rollback staging v0.9.0", "createdAt": "2026-11-26T10:00:00Z"},
            ]
        ),
    )  # fmt: skip
    tags = [r.tag for r in drill.staging_history(gh)]
    assert tags == ["v1.1.0", "v1.0.0", "v0.9.0"]


# --- DrillPlan.state / .current / .previous / .reason ---------------------------------


def test_plan_ready_picks_newest_and_previous_distinct_tag() -> None:
    gh = Gh(deploys=runs("deploy-staging v1.1.0", "deploy-staging v1.1.0", "deploy-staging v1.0.0"))
    plan = drill.make_plan(gh, deploys_enabled=True)
    assert (plan.state, plan.current, plan.previous, plan.reason) == (
        "ready",
        "v1.1.0",
        "v1.0.0",
        "",
    )
    assert ["gh", "release", "view", "v1.0.0", "--json", "tagName"] in gh.calls


@pytest.mark.parametrize(
    ("gh", "enabled", "reason"),
    [
        (Gh(deploys=runs("deploy-staging v1.1.0", "deploy-staging v1.0.0")), False, "deploys off"),
        (Gh(deploys=runs("deploy-staging v1.1.0", "deploy-staging v1.1.0")), True,
         "fewer than two staging releases"),
        (Gh(), True, "fewer than two staging releases"),
        (Gh(deploys=runs("deploy-staging v1.1.0", "deploy-staging v1.0.0"), release_ok=False),
         True, "previous release missing"),
    ],
)  # fmt: skip
def test_plan_skips_with_reason(gh: Gh, enabled: bool, reason: str) -> None:
    plan = drill.make_plan(gh, deploys_enabled=enabled)
    assert (plan.state, plan.reason) == ("skipped", reason)


def test_plan_deploys_off_never_calls_gh() -> None:
    gh = Gh()
    drill.make_plan(gh, deploys_enabled=False)
    assert gh.calls == []


# --- DrillResult.target / .outcome / .left_on ------------------------------------------


def test_result_target_is_staging_only() -> None:
    assert drill.DrillResult("pass", None, None, "v1").target == "staging"
    with pytest.raises(ValueError, match="staging"):
        drill.DrillResult("pass", None, None, "v1", target="production")


@pytest.mark.parametrize(
    ("back_ok", "forward_ok", "outcome", "left_on"),
    [
        (True, True, "pass", "v1.1.0"),
        (False, True, "fail", "v1.1.0"),
        (True, False, "fail", "v1.0.0"),
        (False, False, "fail", None),
    ],
)
def test_outcome_and_left_on(
    back_ok: bool, forward_ok: bool, outcome: str, left_on: str | None
) -> None:
    result = drill.summarise(back_ok, forward_ok, "u1", "u2", current="v1.1.0", previous="v1.0.0")
    assert (result.outcome, result.left_on, result.back_run, result.forward_run) == (
        outcome,
        left_on,
        "u1",
        "u2",
    )


# --- dispatching and finding the rollback runs -------------------------------------------


def test_step_dispatches_finds_and_watches() -> None:
    found = [{"databaseId": 7, "displayTitle": "rollback staging v1.0.0 drill 5-back", "url": "u7"}]
    gh = Gh(found=found)
    assert drill.step("v1.0.0", "5-back", gh, sleep=lambda _: None) == (True, "u7")
    assert gh.calls[0] == [
        "gh", "workflow", "run", "rollback.yml",
        "-f", "target=staging", "-f", "tag=v1.0.0", "-f", "drill_id=5-back",
    ]  # fmt: skip
    assert ["gh", "run", "watch", "7", "--exit-status"] in gh.calls


def test_step_fails_when_watch_fails() -> None:
    found = [{"databaseId": 7, "displayTitle": "rollback staging v1.0.0 drill 5-back", "url": "u7"}]
    assert drill.step("v1.0.0", "5-back", Gh(found=found, failing_watch=["7"]), lambda _: None) == (
        False,
        "u7",
    )


def test_step_times_out_when_the_run_never_appears() -> None:
    naps: list[float] = []
    gh = Gh(found=[{"databaseId": 8, "displayTitle": "rollback staging v1 drill 4-back"}])
    assert drill.step("v1.0.0", "5-back", gh, sleep=naps.append) == (False, None)
    assert sum(naps) >= drill.POLL_LIMIT
    assert not [c for c in gh.calls if c[:3] == ["gh", "run", "watch"]]


def test_run_rejects_a_non_numeric_run_id() -> None:
    with pytest.raises(SystemExit) as exit_info:
        drill.main(["run", "--run-id", "5; rm -rf /"], runner=Gh())
    assert exit_info.value.code == 2


def test_run_writes_outputs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    out = tmp_path / "out"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    monkeypatch.setenv("DEPLOY_ENABLED", "true")
    found = [
        {"databaseId": 1, "displayTitle": "rollback staging v1.0.0 drill 5-back", "url": "a"},
        {"databaseId": 2, "displayTitle": "rollback staging v1.1.0 drill 5-forward", "url": "b"},
    ]
    gh = Gh(deploys=runs("deploy-staging v1.1.0", "deploy-staging v1.0.0"), found=found)
    assert drill.main(["run", "--run-id", "5"], runner=gh, sleep=lambda _: None) == 0
    assert "outcome=pass\nleft_on=v1.1.0\n" in out.read_text()
