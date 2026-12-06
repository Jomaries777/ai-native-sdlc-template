"""Shared fake-gh scenarios for the monitor intent PR tests (AC-005…007, spec 001 US2)."""

import base64
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
BRANCH = "intent/monitor-ci_pass_rate_main"
RUN_LINK = "https://github.com/me/demo/actions/runs/999"
ISSUE_URL = "https://github.com/me/demo/issues/7"
PR_URL = "https://github.com/me/demo/pull/8"
ISSUE_TITLE = "Monitor: CI pass rate dropped"
PULLS = f"repos/{{owner}}/{{repo}}/pulls?state=open&head={{owner}}:{BRANCH}&per_page=100"


def ci_runs(recent_passes: int) -> list[dict[str, str]]:
    """Newest-first CI history: `recent_passes` of 5 recent runs pass, 30 green before."""
    recent = ["success"] * recent_passes + ["failure"] * (5 - recent_passes)
    return [{"conclusion": c} for c in recent + ["success"] * 30]


def scenario(
    recent_passes: int = 4, pr_open: bool = False, issue_open: bool = False
) -> list[dict[str, Any]]:
    """Rules for one monitor run. 4 of 5 is 2 sigma, 3 of 5 is 3 sigma."""
    ours = {"number": 8, "html_url": PR_URL, "head": {"repo": {"full_name": "me/demo"}},
            "base": {"repo": {"full_name": "me/demo"}}}  # fmt: skip
    open_prs = [ours] if pr_open else []
    issue = {"number": 7, "title": ISSUE_TITLE, "url": ISSUE_URL, "labels": [{"name": "monitor"}]}
    issues = [issue] if issue_open else []
    return [
        {"match": ["run", "list"], "stdout": ci_runs(recent_passes)},
        {"match": ["issue", "list"], "stdout": issues},
        {"match": ["issue", "create"], "stdout": f"{ISSUE_URL}\n"},
        {"match": ["issue", "comment"], "stdout": ""},
        {"match": ["api", PULLS], "stdout": open_prs},
        {"match": ["pr", "comment"], "stdout": ""},
        {"match": ["pr", "create"], "stdout": f"{PR_URL}\n"},
        {"match": ["api", "repos/{owner}/{repo}/git/ref/heads/main"], "stdout": "abc123\n"},
        {"match": ["api", "-X", "POST", "repos/{owner}/{repo}/git/refs"], "stdout": {}},
        {"match": ["api", "-X", "PUT"], "stdout": {}},
    ]


def detect(tmp_path: Path) -> tuple[subprocess.CompletedProcess[str], str]:
    """Run scripts/detect.py from outside (fake gh on PATH); return it and $GITHUB_OUTPUT."""
    output = tmp_path / "github-output"
    output.touch()
    env = {k: v for k, v in os.environ.items() if not k.startswith("GITHUB_")}
    env |= {
        "GITHUB_OUTPUT": str(output),
        "GITHUB_REPOSITORY": "me/demo",
        "GITHUB_SERVER_URL": "https://github.com",
        "GITHUB_RUN_ID": "999",
    }
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts/detect.py")],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    return result, output.read_text()


def field(call: list[str], name: str) -> str:
    """Value of `-f name=value` in a gh api call."""
    for i, arg in enumerate(call):
        if arg == "-f" and call[i + 1].startswith(f"{name}="):
            return call[i + 1].split("=", 1)[1]
    raise KeyError(name)


def option(call: list[str], name: str) -> str:
    """Value of `--name value` in a gh call."""
    return call[call.index(name) + 1]


def written_file(call: list[str]) -> tuple[str, str]:
    """(path, text) of a contents-API PUT call."""
    path = call[3].removeprefix("repos/{owner}/{repo}/contents/")
    return path, base64.b64decode(field(call, "content")).decode()
