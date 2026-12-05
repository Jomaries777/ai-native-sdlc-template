"""Shared fake-gh scenarios for the drill acceptance tests (AC-001…004, spec 001 US1)."""

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
CURRENT, PREVIOUS = "v1.1.0", "v1.0.0"
RUN_ID = "555"


def history(*titles: str) -> list[dict[str, str]]:
    """Newest-first run list, as `gh run list` returns it."""
    return [
        {"displayTitle": title, "createdAt": f"2026-11-{28 - i:02d}T10:00:00Z"}
        for i, title in enumerate(titles)
    ]


def scenario(
    deploys: list[dict[str, str]] | None = None,
    rollbacks: list[dict[str, str]] | None = None,
    release_exists: bool = True,
    back_exit: int = 0,
    forward_exit: int = 0,
) -> list[dict[str, Any]]:
    """Rules for a staging history B (current) then A (previous) and one drill run."""
    if deploys is None:
        deploys = history(f"deploy-staging {CURRENT}", f"deploy-staging {PREVIOUS}")
    found = [
        {"databaseId": 101, "displayTitle": f"rollback staging {PREVIOUS} drill {RUN_ID}-1-back",
         "url": "https://github.com/me/demo/actions/runs/101"},
        {"databaseId": 102, "displayTitle": f"rollback staging {CURRENT} drill {RUN_ID}-1-forward",
         "url": "https://github.com/me/demo/actions/runs/102"},
    ]  # fmt: skip
    return [
        {"match": ["run", "list", "--workflow", "deploy-staging.yml"], "stdout": deploys},
        {
            "match": ["run", "list", "--workflow", "rollback.yml", "--status"],
            "stdout": rollbacks or [],
        },
        {"match": ["run", "list", "--workflow", "rollback.yml", "--event"], "stdout": found},
        {"match": ["release", "view"], "stdout": {"tagName": PREVIOUS},
         "exit": 0 if release_exists else 1,
         "stderr": "" if release_exists else "release not found\n"},
        {"match": ["workflow", "run", "rollback.yml"], "stdout": ""},
        {"match": ["run", "watch", "101"], "exit": back_exit},
        {"match": ["run", "watch", "102"], "exit": forward_exit},
        {"match": ["issue", "list"], "stdout": []},
        {"match": ["issue", "create"], "stdout": "https://github.com/me/demo/issues/7\n"},
    ]  # fmt: skip


def drill(*args: str, deploys_on: bool = True) -> subprocess.CompletedProcess[str]:
    """Run scripts/drill.py from outside, with the fake gh already on PATH."""
    env = {k: v for k, v in os.environ.items() if k not in ("DEPLOY_ENABLED", "GITHUB_OUTPUT")}
    env |= {"GITHUB_REPOSITORY": "me/demo", "GITHUB_SERVER_URL": "https://github.com"}
    if deploys_on:
        env["DEPLOY_ENABLED"] = "true"
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts/drill.py"), *args],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )


def dispatches(calls: list[list[str]]) -> list[list[str]]:
    return [c for c in calls if c[:3] == ["workflow", "run", "rollback.yml"]]


def flag(call: list[str], name: str) -> str:
    """Value of `-f name=value` in a gh workflow run call."""
    for i, arg in enumerate(call):
        if arg == "-f" and call[i + 1].startswith(f"{name}="):
            return call[i + 1].split("=", 1)[1]
    raise AssertionError(f"no -f {name}= in {call}")
