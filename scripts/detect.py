"""Weekday monitor: is the CI pass rate on main unusually low?

Reads the last `window + recent` completed runs of the CI workflow on main
(`gh run list`), using only success/failure. The newest `recent` runs are
compared with the `window` runs before them:

    baseline p = (passes + 1) / (runs + 2)          (Laplace smoothing, so a
    sigma      = sqrt(p * (1 - p) / recent)          perfect baseline still has
    z          = (p - recent pass rate) / sigma      some spread)

The highest band in bands.yaml with `sigma <= z` decides the action: log,
issue or runbook. At 2 sigma and above (spec 001 US2) it:

1. opens (or finds) the "Monitor: CI pass rate dropped" alert issue, which
   links this run, so the alert never depends on step 2;
2. opens a draft PR adding `intents/<slug>.md` (write-intent template, links
   to the run and the alert) through scripts/intent_pr.py, or comments on the
   one already open for this metric;
3. links the PR from the alert issue. If the PR fails, it says so there.

Writes `level`, `z`, `runbook` and `intent_pr` to $GITHUB_OUTPUT when it is set.

Usage: uv run python scripts/detect.py [--bands bands.yaml] [--dry-run]
"""

import argparse
import json
import math
import os
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml
from gh_cli import Runner, find_or_open_issue, run
from intent_pr import GhOutputError, IntentSource, open_or_update_intent_pr, run_link

ROOT = Path(__file__).resolve().parents[1]
ISSUE_TITLE = "Monitor: CI pass rate dropped"
ALERT_LABEL = "monitor"  # only a labelled issue is reused (gh_cli.find_or_open_issue)
MIN_BASELINE = 10  # fewer baseline runs than this -> not enough data


@dataclass(frozen=True)
class Result:
    level: int
    z: float
    recent_rate: float
    baseline_rate: float
    action: str
    runbook: str
    reason: str


def load_bands(path: Path) -> dict[str, Any]:
    config: dict[str, Any] = yaml.safe_load(path.read_text())
    config["bands"] = sorted(config["bands"], key=lambda band: band["sigma"])
    return config


def fetch_outcomes(config: dict[str, Any], runner: Runner = run) -> list[bool]:
    """Newest-first list of True (success) / False (failure) for completed runs."""
    limit = int(config["window"]) + int(config["recent"])
    out = runner(
        [
            "gh",
            "run",
            "list",
            "--workflow",
            config["workflow"],
            "--branch",
            config["branch"],
            "--status",
            "completed",
            "--limit",
            str(limit * 2),
            "--json",
            "conclusion",
        ]
    )
    outcomes = [
        run["conclusion"] == "success"
        for run in json.loads(out)
        if run["conclusion"] in ("success", "failure")
    ]
    return outcomes[:limit]


def evaluate(outcomes: list[bool], config: dict[str, Any]) -> Result:
    """Score the newest runs against the baseline and pick a band."""
    recent_n = int(config["recent"])
    recent, baseline = outcomes[:recent_n], outcomes[recent_n:]
    if len(recent) < recent_n or len(baseline) < MIN_BASELINE:
        return Result(0, 0.0, 0.0, 0.0, "none", "", f"not enough data ({len(outcomes)} runs)")

    p = (sum(baseline) + 1) / (len(baseline) + 2)
    recent_rate = sum(recent) / len(recent)
    z = (p - recent_rate) / math.sqrt(p * (1 - p) / len(recent))

    level, action, runbook = 0, "none", ""
    for band in config["bands"]:
        if z >= band["sigma"]:
            level, action, runbook = int(band["sigma"]), band["action"], band.get("runbook", "")
    reason = (
        f"recent pass rate {recent_rate:.0%} over {len(recent)} runs vs baseline "
        f"{sum(baseline) / len(baseline):.0%} over {len(baseline)} runs (z = {z:.2f})"
    )
    return Result(level, z, recent_rate, p, action, runbook, reason)


def intent_draft(result: Result, config: dict[str, Any], source: str, alert: str) -> str:
    """intents/<slug>.md content in the write-intent template, for the intent PR."""
    workflow, branch = config["workflow"], config["branch"]
    return f"""# Intent: restore the CI pass rate on {branch}

Source: {source}
Alert: {alert}

## Problem
The `{workflow}` pass rate on `{branch}` dropped: {result.reason}.
Failing runs slow every lane and hide real regressions.

## Outcome
The pass rate is back within 1 sigma of its baseline for a week.

## Users and systems affected
- Everyone merging to `{branch}`, and the `{workflow}` workflow.
- Metric `{config["metric"]}`, band {result.level} sigma ({result.action}).

## Constraints
- Do not lower the CI gate (lint, unit, acceptance, security) to recover the number.
- Recent runs: `gh run list --workflow {workflow} --branch {branch}`

## Out of scope
- Changing the monitor bands in bands.yaml.

## Open questions
- Flaky tests, a real regression, or an infrastructure change?
"""


def alert_body(result: Result, config: dict[str, Any], source: str) -> str:
    return (
        f"`{config['metric']}` crossed {result.level} sigma: {result.reason}.\n\n"
        f"Run: {source}\n\n"
        "The intent draft arrives as a draft PR, linked in a comment below.\n"
    )


def raise_alert(result: Result, config: dict[str, Any], runner: Runner = run) -> tuple[str, str]:
    """Alert issue, then intent PR, then link them. Return (issue URL, PR URL or "")."""
    source = run_link()
    body = alert_body(result, config, source)
    outcome, issue_url = find_or_open_issue(ISSUE_TITLE, body, runner, label=ALERT_LABEL)
    print(f"alert issue {outcome}: {issue_url}")
    today = datetime.now(UTC).date().isoformat()
    intent = IntentSource(
        kind="monitor",
        ref=config["metric"],
        title=f"restore the CI pass rate on {config['branch']} {today}",
        link=source,
    )
    try:
        pr = open_or_update_intent_pr(
            intent, intent_draft(result, config, source, issue_url), runner
        )
    except (subprocess.CalledProcessError, GhOutputError, ValueError, KeyError, TypeError) as error:
        detail = getattr(error, "stderr", None) or str(error)
        print(f"::warning::could not open the intent PR: {detail.strip()}")
        note = f"Could not open the intent PR ({detail.strip()[:300]}). See {source}."
        runner(["gh", "issue", "comment", issue_url, "--body", note])
        return issue_url, ""
    print(f"intent PR {pr}")
    if pr.startswith("skipped"):
        return issue_url, ""
    verb, url = pr.split(" ", 1)
    if verb == "opened" or outcome == "opened":
        runner(["gh", "issue", "comment", issue_url, "--body", f"Intent PR: {url}"])
    return issue_url, url


def write_outputs(result: Result, intent_pr: str, path: str | None, alert_issue: str = "") -> None:
    if not path:
        return
    with Path(path).open("a") as out:
        out.write(f"level={result.level}\nz={result.z:.2f}\nrunbook={result.runbook}\n")
        out.write(f"intent_pr={intent_pr}\nalert_issue={alert_issue}\n")


def main(argv: Sequence[str] | None = None, runner: Runner = run) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bands", type=Path, default=ROOT / "bands.yaml")
    parser.add_argument("--dry-run", action="store_true", help="never open issues or PRs")
    args = parser.parse_args(argv)

    config = load_bands(args.bands)
    result = evaluate(fetch_outcomes(config, runner), config)
    print(f"{config['metric']}: level {result.level} ({result.action}): {result.reason}")
    alert_issue = intent_pr = ""
    if result.level >= 2 and not args.dry_run:
        alert_issue, intent_pr = raise_alert(result, config, runner)
    write_outputs(result, intent_pr, os.environ.get("GITHUB_OUTPUT"), alert_issue)
    return 0


if __name__ == "__main__":
    sys.exit(main())
