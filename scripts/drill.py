"""Weekly rollback drill against staging (spec 001-playbook-gaps, US1, play 13).

    python3 scripts/drill.py plan               # decide: ready, or skipped with a reason
    python3 scripts/drill.py run --run-id <id>  # roll staging back to A, then forward to B

Staging history comes from successful `deploy-staging.yml` and `rollback.yml`
runs, whose run names carry the tag (`deploy-staging v1.2.0`,
`rollback staging v1.1.0`). The newest tag is the current release (B); the
newest different earlier tag is the previous one (A). Drill runs themselves
are ignored.

`run` starts rollback.yml twice through `gh workflow run`, with the target
fixed to staging, and waits for each run. The forward step always runs, so
staging ends where it started. A failed drill opens (or finds) the issue
"Drill: staging rollback failed", the same alert channel as a monitor breach.

Exit codes: 0 pass or skipped (with a ::notice::), 1 fail, 2 bad arguments.
Environment: DEPLOY_ENABLED ("true" to run), GITHUB_SERVER_URL,
GITHUB_REPOSITORY (links), GITHUB_OUTPUT (outputs).
"""

import argparse
import os
import re
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from gh_cli import Runner, find_or_open_issue, run, run_json

TARGET = "staging"  # DrillResult.target: the drill never takes a target as input (AC-004)
TAG = re.compile(r"^v\d+\.\d+\.\d+(-rc\d+)?$")  # StagingRelease.tag
TITLE = re.compile(r"^(?:deploy-staging|rollback staging) (\S+)$")
ALERT_TITLE = "Drill: staging rollback failed"
POLL_SECONDS = 10.0
POLL_LIMIT = 120.0  # wait up to 2 minutes for a dispatched run to appear
HISTORY_LIMIT = "50"

Sleep = Callable[[float], None]


@dataclass(frozen=True)
class StagingRelease:
    tag: str
    deployed_at: str
    source: Literal["deploy", "rollback"]


@dataclass(frozen=True)
class DrillPlan:
    state: Literal["ready", "skipped"]
    current: str | None = None
    previous: str | None = None
    reason: str = ""


@dataclass(frozen=True)
class DrillResult:
    outcome: Literal["pass", "fail"]
    back_run: str | None
    forward_run: str | None
    left_on: str | None
    target: str = field(default=TARGET)

    def __post_init__(self) -> None:
        if self.target != TARGET:
            raise ValueError(f"the drill only ever targets staging, not {self.target!r}")


def parse_title(title: str, created_at: str) -> StagingRelease | None:
    """A staging release from a run name, or None (drills, production, odd tags)."""
    match = TITLE.match(title)
    if not match or not TAG.match(match.group(1)):
        return None
    source: Literal["deploy", "rollback"] = (
        "deploy" if title.startswith("deploy-staging") else "rollback"
    )
    return StagingRelease(match.group(1), created_at, source)


def staging_history(runner: Runner = run) -> list[StagingRelease]:
    """Every staging release from successful runs, newest first."""
    releases: list[StagingRelease] = []
    for workflow in ("deploy-staging.yml", "rollback.yml"):
        listed = run_json(
            ["gh", "run", "list", "--workflow", workflow, "--status", "success",
             "--limit", HISTORY_LIMIT, "--json", "displayTitle,createdAt"],
            runner,
        )  # fmt: skip
        for item in listed or []:
            release = parse_title(str(item["displayTitle"]), str(item["createdAt"]))
            if release:
                releases.append(release)
    return sorted(releases, key=lambda r: r.deployed_at, reverse=True)


def make_plan(runner: Runner = run, deploys_enabled: bool = True) -> DrillPlan:
    if not deploys_enabled:
        return DrillPlan("skipped", reason="deploys off")
    history = staging_history(runner)
    current = history[0].tag if history else None
    previous = next((r.tag for r in history if r.tag != current), None)
    if current is None or previous is None:
        return DrillPlan("skipped", current, reason="fewer than two staging releases")
    try:
        runner(["gh", "release", "view", previous, "--json", "tagName"])
    except subprocess.CalledProcessError:
        return DrillPlan("skipped", current, previous, "previous release missing")
    return DrillPlan("ready", current, previous)


def find_run(drill_id: str, runner: Runner, sleep: Sleep) -> tuple[str, str | None] | None:
    """(databaseId, url) of the rollback run named for this drill step, once it appears."""
    waited = 0.0
    while True:
        listed = run_json(
            ["gh", "run", "list", "--workflow", "rollback.yml", "--event", "workflow_dispatch",
             "--limit", "20", "--json", "databaseId,displayTitle,url"],
            runner,
        )  # fmt: skip
        for item in listed or []:
            if str(item["displayTitle"]).endswith(f" drill {drill_id}"):
                return str(item["databaseId"]), item.get("url")
        if waited >= POLL_LIMIT:
            return None
        sleep(POLL_SECONDS)
        waited += POLL_SECONDS


def step(
    tag: str, drill_id: str, runner: Runner = run, sleep: Sleep = time.sleep
) -> tuple[bool, str | None]:
    """Start rollback.yml for staging at `tag` and wait for it. Return (ok, run url)."""
    runner(
        ["gh", "workflow", "run", "rollback.yml",
         "-f", f"target={TARGET}", "-f", f"tag={tag}", "-f", f"drill_id={drill_id}"]
    )  # fmt: skip
    found = find_run(drill_id, runner, sleep)
    if found is None:
        print(f"::warning::rollback run for drill step {drill_id} never appeared")
        return False, None
    run_id, url = found
    try:
        runner(["gh", "run", "watch", run_id, "--exit-status"])
    except subprocess.CalledProcessError:
        return False, url
    return True, url


def summarise(
    back_ok: bool,
    forward_ok: bool,
    back_run: str | None,
    forward_run: str | None,
    current: str,
    previous: str,
) -> DrillResult:
    if forward_ok:
        left_on: str | None = current
    else:
        left_on = previous if back_ok else None
    outcome: Literal["pass", "fail"] = "pass" if back_ok and forward_ok else "fail"
    return DrillResult(outcome, back_run, forward_run, left_on)


def alert_body(result: DrillResult, plan: DrillPlan, drill_url: str) -> str:
    left = f"left on {result.left_on}" if result.left_on else "left on an unknown release"
    return f"""The weekly staging rollback drill failed; staging is {left}.

- Drill run: {drill_url}
- Back to {plan.previous}: {result.back_run or "run not found"}
- Forward to {plan.current}: {result.forward_run or "run not found"}

Check staging, then fix whatever broke the rollback path before a real
incident needs it (runbooks/rollback-last-release.md).
"""


def write_outputs(values: dict[str, str]) -> None:
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with Path(path).open("a") as out:
            out.write("".join(f"{k}={v}\n" for k, v in values.items()))


def main(argv: Sequence[str] | None = None, runner: Runner = run, sleep: Sleep = time.sleep) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("plan", help="decide whether the drill can run")
    run_cmd = sub.add_parser("run", help="run the drill")
    run_cmd.add_argument("--run-id", required=True, help="this workflow run's id (digits)")
    args = parser.parse_args(argv)
    if args.command == "run" and not str(args.run_id).isdigit():
        parser.error("--run-id must be digits")

    plan = make_plan(runner, deploys_enabled=os.environ.get("DEPLOY_ENABLED") == "true")
    if args.command == "plan" or plan.state == "skipped":
        write_outputs(
            {"state": plan.state, "current": plan.current or "",
             "previous": plan.previous or "", "reason": plan.reason}
        )  # fmt: skip
        if plan.state == "skipped":
            print(f"::notice::Drill skipped: {plan.reason}")
        else:
            print(f"Drill ready: staging {plan.current} -> {plan.previous} -> {plan.current}")
        return 0

    if not (plan.current and plan.previous):  # ready plans always have both
        raise RuntimeError(f"ready plan without releases: {plan}")
    back_ok, back_run = step(plan.previous, f"{args.run_id}-back", runner, sleep)
    forward_ok, forward_run = step(plan.current, f"{args.run_id}-forward", runner, sleep)
    result = summarise(back_ok, forward_ok, back_run, forward_run, plan.current, plan.previous)
    write_outputs({"outcome": result.outcome, "left_on": result.left_on or ""})
    print(
        f"Drill {result.outcome}: staging {plan.current} -> {plan.previous} -> {plan.current}; "
        f"left on {result.left_on or 'unknown'}"
    )
    if result.outcome == "pass":
        return 0
    server = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    drill_url = f"{server}/{repo}/actions/runs/{args.run_id}"
    print(find_or_open_issue(ALERT_TITLE, alert_body(result, plan, drill_url), runner)[1])
    return 1


if __name__ == "__main__":
    sys.exit(main())
