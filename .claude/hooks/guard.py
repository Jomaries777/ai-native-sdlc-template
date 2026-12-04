"""Claude Code PreToolUse hook: block risky commands and protected-file edits.

Exit code 2 blocks the tool call and shows Claude the reason on stderr.
Registered in .claude/settings.json. Tests: tests/template/test_guard.py.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

PUSH = re.compile(r"\bgit\b[^;&|\n]*?\bpush\b(?P<args>[^;&|\n]*)")
PUSH_TO_MAIN = re.compile(r"\b(main|master)\b")
FORCE = re.compile(r"(^|\s)(-f|--force\S*|\+\S+)(?=\s|$)")
TAGS = re.compile(r"(^|\s)(--tags|--follow-tags|v\d+\.\d+\S*)(?=\s|$)")
DEPLOY = re.compile(r"(^|[\s;&|(])deploy(?=[\s;&|)]|$)|\bgh\s+workflow\s+run\b")
PROTECTED = re.compile(r"(^|/)\.env($|\.)|(^|/)\.github/workflows/|(^|/)uv\.lock$")
QUOTED = re.compile(r"'[^']*'|\"(?:[^\"\\]|\\.)*\"")
LOCK_FILE = ".claude/locked-tests.txt"


def current_branch(cwd: str) -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return out.stdout.strip()


def strip_text(cmd: str) -> str:
    """Drop heredoc bodies and quoted strings, so commit messages don't trigger rules."""
    cmd = cmd.split("<<", 1)[0]
    return QUOTED.sub("''", cmd)


def check_bash(cmd: str, cwd: str) -> str | None:
    cmd = strip_text(cmd)
    for match in PUSH.finditer(cmd):
        args = match.group("args")
        if PUSH_TO_MAIN.search(args) or current_branch(cwd) in ("main", "master"):
            return "no pushing to main. Push a feature branch and open a PR; the human merges."
        if FORCE.search(args):
            return "no force-pushing. Rebase locally and push a new branch if needed."
        if TAGS.search(args):
            return "no pushing tags. Releases are the human's gate 3."
    if DEPLOY.search(cmd):
        return "no deploying or starting workflows from the shell. Use the deploy MCP tools."
    return None


def locked_tests(root: Path) -> list[str]:
    lock = root / LOCK_FILE
    if not lock.exists():
        return []
    return [line.strip() for line in lock.read_text().splitlines() if line.strip()]


def check_edit(path: str, root: Path) -> str | None:
    if path.endswith("locked-tests.txt"):
        return "only the human edits the test lock."
    if PROTECTED.search(path):
        return f"{path} is protected. Ask the human to change it."
    if any(path.endswith(locked) for locked in locked_tests(root)):
        return f"{path} is locked during this bug fix. Change the code, not the test."
    return None


def decide(data: dict[str, Any]) -> str | None:
    tool = data.get("tool_name", "")
    inp = data.get("tool_input", {}) or {}
    cwd = data.get("cwd") or os.getcwd()
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR", cwd))
    if tool == "Bash":
        return check_bash(str(inp.get("command", "")), cwd)
    if tool in ("Edit", "Write", "NotebookEdit"):
        path = str(inp.get("file_path") or inp.get("notebook_path") or "")
        return check_edit(path, root)
    return None


def main() -> int:
    reason = decide(json.load(sys.stdin))
    if reason:
        print(f"Blocked: {reason}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
