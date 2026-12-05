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

NOT_FOUND = "release not found\n"


def runs(*titles: str) -> str:
    return json.dumps(
        [
            {"displayTitle": t, "createdAt": f"2026-11-{28 - i:02d}T10:00:00Z"}
            for i, t in enumerate(titles)
        ]
    )


def found_for(run_id: str = "5", attempt: str = "1") -> list[dict[str, object]]:
    return [
        {"databaseId": int(attempt) * 10 - 9,
         "displayTitle": f"rollback staging v1.0.0 drill {run_id}-{attempt}-back",
         "url": "a"},
        {"databaseId": int(attempt) * 10 - 8,
         "displayTitle": f"rollback staging v1.1.0 drill {run_id}-{attempt}-forward", "url": "b"},
    ]  # fmt: skip


class Gh:
    def __init__(
        self,
        deploys: str = "[]",
        rollbacks: str = "[]",
        found: list[dict[str, object]] | None = None,
        release_error: str | None = None,
        failing: Sequence[tuple[str, ...]] = (),
        open_issues: str = "[]",
    ) -> None:
        self.deploys, self.rollbacks, self.release_error = deploys, rollbacks, release_error
        self.found = found or []
        self.failing = [tuple(f) for f in failing]
        self.open_issues = open_issues
        self.calls: list[list[str]] = []

    def __call__(self, cmd: Sequence[str]) -> str:
        cmd = list(cmd)
        self.calls.append(cmd)
        if any(tuple(cmd[: len(f)]) == f for f in self.failing):
            raise subprocess.CalledProcessError(1, cmd, stderr="HTTP 502")
        if cmd[:5] == ["gh", "run", "list", "--workflow", "deploy-staging.yml"]:
            return self.deploys
        if cmd[:6] == ["gh", "run", "list", "--workflow", "rollback.yml", "--status"]:
            return self.rollbacks
        if cmd[:6] == ["gh", "run", "list", "--workflow", "rollback.yml", "--event"]:
            return json.dumps(self.found)
        if cmd[:3] == ["gh", "release", "view"] and self.release_error is not None:
            raise subprocess.CalledProcessError(1, cmd, stderr=self.release_error)
        if cmd[:3] == ["gh", "issue", "list"]:
            return self.open_issues
        if cmd[:3] == ["gh", "issue", "create"]:
            return "https://github.com/me/demo/issues/7"
        return ""

    def made(self, *prefix: str) -> list[list[str]]:
        return [c for c in self.calls if tuple(c[: len(prefix)]) == prefix]


def ready_gh(**kwargs: object) -> Gh:
    return Gh(deploys=runs("deploy-staging v1.1.0", "deploy-staging v1.0.0"), **kwargs)  # type: ignore[arg-type]


def no_sleep(_: float) -> None:
    return None


# --- StagingRelease.tag / .source: parsing run titles -------------------------------


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("deploy-staging v1.2.3", ("v1.2.3", "deploy")),
        ("deploy-staging v0.4.0-rc1", ("v0.4.0-rc1", "deploy")),
        ("rollback staging v1.2.3", ("v1.2.3", "rollback")),
        ("rollback staging v1.2.3 drill 9-1-back", None),  # drill runs are excluded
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
                {"displayTitle": "rollback staging v1.0.0 drill 1-1-back",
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
        (ready_gh(release_error=NOT_FOUND), True, "previous release missing"),
    ],
)  # fmt: skip
def test_plan_skips_with_reason(gh: Gh, enabled: bool, reason: str) -> None:
    plan = drill.make_plan(gh, deploys_enabled=enabled)
    assert (plan.state, plan.reason) == ("skipped", reason)


def test_plan_other_release_errors_fail_loudly() -> None:
    """Verifier finding 8: an auth or network error is not a quiet 'release missing' skip."""
    with pytest.raises(subprocess.CalledProcessError):
        drill.make_plan(ready_gh(release_error="HTTP 401: Bad credentials"), deploys_enabled=True)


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
        (False, True, "fail", "v1.1.0"),  # the forward deploy passed its smoke test
        (True, False, "fail", None),  # forward may have deployed B and failed smoke: unknown
        (False, False, "fail", None),
    ],
)
def test_outcome_and_left_on(
    back_ok: bool, forward_ok: bool, outcome: str, left_on: str | None
) -> None:
    result = drill.summarise(back_ok, forward_ok, "u1", "u2", current="v1.1.0")
    assert (result.outcome, result.left_on, result.back_run, result.forward_run) == (
        outcome,
        left_on,
        "u1",
        "u2",
    )


# --- dispatching and finding the rollback runs -------------------------------------------


def test_step_dispatches_finds_and_watches() -> None:
    gh = Gh(found=found_for())
    assert drill.step("v1.0.0", "5-1-back", gh, sleep=no_sleep) == (True, "a")
    assert gh.calls[0] == [
        "gh", "workflow", "run", "rollback.yml",
        "-f", "target=staging", "-f", "tag=v1.0.0", "-f", "drill_id=5-1-back",
    ]  # fmt: skip
    assert ["gh", "run", "watch", "1", "--exit-status"] in gh.calls


def test_step_fails_when_watch_fails() -> None:
    gh = Gh(found=found_for(), failing=[("gh", "run", "watch", "1")])
    assert drill.step("v1.0.0", "5-1-back", gh, no_sleep) == (False, "a")


@pytest.mark.parametrize(
    "failing",
    [("gh", "workflow", "run"), ("gh", "run", "list", "--workflow", "rollback.yml", "--event")],
    ids=["dispatch", "run-list"],
)
def test_step_fails_instead_of_raising_on_gh_errors(failing: tuple[str, ...]) -> None:
    """Verifier finding 1: a gh error in one step must not skip the next step or the alert."""
    gh = Gh(found=found_for(), failing=[failing])
    assert drill.step("v1.0.0", "5-1-back", gh, no_sleep) == (False, None)


def test_step_matches_the_full_staging_title_only() -> None:
    """Verifier finding 6: a production run with the same drill id is never watched."""
    found = [{"databaseId": 9, "displayTitle": "rollback production v1.0.0 drill 5-1-back"}]
    gh = Gh(found=found)
    assert drill.step("v1.0.0", "5-1-back", gh, no_sleep) == (False, None)
    assert not gh.made("gh", "run", "watch")


def test_step_times_out_when_the_run_never_appears() -> None:
    naps: list[float] = []
    gh = Gh(found=[{"databaseId": 8, "displayTitle": "rollback staging v1.0.0 drill 4-1-back"}])
    assert drill.step("v1.0.0", "5-1-back", gh, sleep=naps.append) == (False, None)
    assert sum(naps) >= drill.POLL_LIMIT
    assert not gh.made("gh", "run", "watch")


# --- main ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "argv",
    [["run", "--run-id", "5; rm -rf /"], ["run", "--run-id", "5", "--attempt", "1x"]],
)
def test_run_rejects_non_numeric_ids(argv: list[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        drill.main(argv, runner=Gh())
    assert exit_info.value.code == 2


def test_run_writes_outputs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    out = tmp_path / "out"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    monkeypatch.setenv("DEPLOY_ENABLED", "true")
    gh = ready_gh(found=found_for())
    assert drill.main(["run", "--run-id", "5"], runner=gh, sleep=no_sleep) == 0
    assert "outcome=pass\nleft_on=v1.1.0\n" in out.read_text()


def test_rerun_attempt_gets_its_own_drill_ids(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verifier finding 3: a re-run never matches the previous attempt's rollback runs."""
    monkeypatch.setenv("DEPLOY_ENABLED", "true")
    gh = ready_gh(found=found_for(attempt="1") + found_for(attempt="2"))
    assert drill.main(["run", "--run-id", "5", "--attempt", "2"], runner=gh, sleep=no_sleep) == 0
    ids = [c[-1] for c in gh.made("gh", "workflow", "run")]
    assert ids == ["drill_id=5-2-back", "drill_id=5-2-forward"]
    assert ["gh", "run", "watch", "1", "--exit-status"] not in gh.calls


def test_failed_dispatch_still_runs_forward_and_alerts(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verifier finding 1: back-step dispatch error -> forward still runs, alert still opens."""
    monkeypatch.setenv("DEPLOY_ENABLED", "true")
    gh = ready_gh(found=found_for(), failing=[("gh", "workflow", "run", "rollback.yml", "-f",
                                               "target=staging", "-f", "tag=v1.0.0")])  # fmt: skip
    assert drill.main(["run", "--run-id", "5"], runner=gh, sleep=no_sleep) == 1
    tags = [c[7] for c in gh.made("gh", "workflow", "run")]
    assert tags == ["tag=v1.0.0", "tag=v1.1.0"]
    assert len(gh.made("gh", "issue", "create")) == 1


def test_repeat_failure_comments_on_the_open_alert(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verifier finding 5: a still-open alert gets this week's links as a comment."""
    monkeypatch.setenv("DEPLOY_ENABLED", "true")
    monkeypatch.setenv("GITHUB_REPOSITORY", "me/demo")
    ours = {"number": 3, "title": drill.ALERT_TITLE, "url": "u3", "labels": [{"name": "drill"}]}
    gh = LabelledGh(
        [ours],
        deploys=runs("deploy-staging v1.1.0", "deploy-staging v1.0.0"),
        found=found_for(),
        failing=[("gh", "run", "watch", "1")],
    )
    assert drill.main(["run", "--run-id", "5"], runner=gh, sleep=no_sleep) == 1
    assert not gh.made("gh", "issue", "create")
    (comment,) = gh.made("gh", "issue", "comment")
    assert comment[3] == "u3"
    assert "actions/runs/5" in comment[comment.index("--body") + 1]


class LabelledGh(Gh):
    """Answers `gh issue list` like GitHub does: `--label X` keeps only issues labelled X."""

    def __init__(self, issues: list[dict[str, object]], **kwargs: object) -> None:
        super().__init__(**kwargs)  # type: ignore[arg-type]
        self.issues = issues

    def __call__(self, cmd: Sequence[str]) -> str:
        cmd = list(cmd)
        if cmd[:3] != ["gh", "issue", "list"]:
            return super().__call__(cmd)
        self.calls.append(cmd)
        wanted = cmd[cmd.index("--label") + 1] if "--label" in cmd else None
        return json.dumps([i for i in self.issues if wanted is None or wanted in label_names(i)])


def label_names(issue: dict[str, object]) -> list[str]:
    labels = issue.get("labels", [])
    return [str(lab["name"]) for lab in labels] if isinstance(labels, list) else []


def test_strangers_unlabelled_issue_with_the_alert_title_is_ignored(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Security review: anyone can open an issue titled like the alert; it must not be reused."""
    monkeypatch.setenv("DEPLOY_ENABLED", "true")
    stranger = {"number": 3, "title": drill.ALERT_TITLE, "url": "u3", "labels": []}
    gh = LabelledGh(
        [stranger],
        deploys=runs("deploy-staging v1.1.0", "deploy-staging v1.0.0"),
        found=found_for(),
        failing=[("gh", "run", "watch", "1")],
    )
    assert drill.main(["run", "--run-id", "5"], runner=gh, sleep=no_sleep) == 1
    assert not gh.made("gh", "issue", "comment")
    (create,) = gh.made("gh", "issue", "create")
    assert create[create.index("--title") + 1] == drill.ALERT_TITLE
    assert create[create.index("--label") + 1] == "drill"


@pytest.mark.parametrize("listing", ["not json", '[{"title": "no displayTitle"}]'])
def test_step_fails_instead_of_raising_on_odd_gh_output(listing: str) -> None:
    """Verifier re-check: gh exits 0 but prints something unexpected -> the step fails."""

    def gh(cmd: Sequence[str]) -> str:
        return listing if list(cmd[:3]) == ["gh", "run", "list"] else ""

    assert drill.step("v1.0.0", "5-1-back", gh, no_sleep) == (False, None)
