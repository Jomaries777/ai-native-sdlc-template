"""Weekday monitor: is the CI pass rate on main unusually low?

Reads the last `window + recent` completed runs of the CI workflow on main
(`gh run list`), using only success/failure. The newest `recent` runs are
compared with the `window` runs before them:

    baseline p = (passes + 1) / (runs + 2)          (Laplace smoothing, so a
    sigma      = sqrt(p * (1 - p) / recent)          perfect baseline still has
    z          = (p - recent pass rate) / sigma      some spread)

The highest band in bands.yaml with `sigma <= z` decides the action:
log, issue (opens one "Monitor: CI pass rate dropped" issue whose body is an
intent.md draft) or runbook. Writes `level`, `z` and `runbook` to
$GITHUB_OUTPUT when it is set.

Usage: uv run python scripts/detect.py [--bands bands.yaml] [--dry-run]
"""

import argparse
import json
import math
import os
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
ISSUE_TITLE = "Monitor: CI pass rate dropped"
MIN_BASELINE = 10  # fewer baseline runs than this -> not enough data

Runner = Callable[[Sequence[str]], str]


@dataclass(frozen=True)
class Result:
    level: int
    z: float
    recent_rate: float
    baseline_rate: float
    action: str
    runbook: str
    reason: str


def run(cmd: Sequence[str]) -> str:
    return subprocess.run(list(cmd), capture_output=True, text=True, check=True).stdout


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


def intent_draft(result: Result, config: dict[str, Any]) -> str:
    """Issue body shaped like intents/<slug>.md, for Friday's /write-intent."""
    return f"""# Intent: restore the CI pass rate on {config["branch"]}

## Problem
The `{config["workflow"]}` pass rate on `{config["branch"]}` dropped: {result.reason}.
Failing runs slow every lane and hide real regressions.

## Evidence
- Metric: `{config["metric"]}`, band {result.level} sigma ({result.action}).
- Recent runs: `gh run list --workflow {config["workflow"]} --branch {config["branch"]}`

## Suggested outcome
The pass rate is back within 1 sigma of its baseline for a week.

## Open questions
- Flaky tests, a real regression, or an infrastructure change?
"""


def open_issue(result: Result, config: dict[str, Any], runner: Runner = run) -> str:
    """Open the monitor issue unless one is already open. Return what happened."""
    existing = json.loads(
        runner(
            [
                "gh",
                "issue",
                "list",
                "--state",
                "open",
                "--search",
                f"in:title {ISSUE_TITLE}",
                "--json",
                "number,title",
            ]
        )
    )
    if any(issue["title"] == ISSUE_TITLE for issue in existing):
        return "issue already open"
    runner(
        ["gh", "issue", "create", "--title", ISSUE_TITLE, "--body", intent_draft(result, config)]
    )
    return "issue opened"


def write_outputs(result: Result, path: str | None) -> None:
    if not path:
        return
    with Path(path).open("a") as out:
        out.write(f"level={result.level}\nz={result.z:.2f}\nrunbook={result.runbook}\n")


def main(argv: Sequence[str] | None = None, runner: Runner = run) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bands", type=Path, default=ROOT / "bands.yaml")
    parser.add_argument("--dry-run", action="store_true", help="never open issues")
    args = parser.parse_args(argv)

    config = load_bands(args.bands)
    result = evaluate(fetch_outcomes(config, runner), config)
    print(f"{config['metric']}: level {result.level} ({result.action}): {result.reason}")
    if result.level >= 2 and not args.dry_run:
        print(open_issue(result, config, runner))
    write_outputs(result, os.environ.get("GITHUB_OUTPUT"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
