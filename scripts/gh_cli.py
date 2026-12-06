"""Shared gh helpers for the SDLC scripts (spec 001-playbook-gaps).

Every call goes through an injectable `runner` so tests never reach GitHub:
pass a fake that takes an argv list and returns stdout.

    run(cmd)                                  -> stdout; raises on a non-zero exit
    run_json(cmd)                             -> parsed JSON, or None for empty output
    find_or_open_issue(title, body, label=)   -> ("found" | "opened", url)
    close_issues_with_label(label, keep)      -> numbers of the issues closed
"""

import json
import subprocess
import sys
from collections.abc import Callable, Sequence
from typing import Any

Runner = Callable[[Sequence[str]], str]


def run(cmd: Sequence[str]) -> str:
    """Run a command and return its stdout; raise CalledProcessError on failure.

    gh's error output is echoed to stderr first, so failures in Actions logs say why.
    """
    try:
        return subprocess.run(list(cmd), capture_output=True, text=True, check=True).stdout
    except subprocess.CalledProcessError as error:
        sys.stderr.write(error.stderr or "")
        raise


def run_json(cmd: Sequence[str], runner: Runner = run) -> Any:
    """Run a command and parse its stdout as JSON (None when it printed nothing)."""
    out = runner(cmd).strip()
    return json.loads(out) if out else None


def find_or_open_issue(
    title: str, body: str, runner: Runner = run, *, label: str
) -> tuple[str, str]:
    """Return the open issue with this label and exactly this title, or open one labelled so.

    Never duplicates. The label matters: anyone can open an issue with a given title,
    but only people with triage access can label it, so a stranger's copy is ignored.
    """
    if not label:
        raise ValueError("find_or_open_issue needs a label")
    existing = run_json(
        [
            "gh",
            "issue",
            "list",
            "--state",
            "open",
            "--label",
            label,
            "--json",
            "number,title,url,labels",
        ],
        runner,
    )
    for issue in existing if isinstance(existing, list) else []:
        if (
            isinstance(issue, dict)
            and issue.get("title") == title
            and label in _label_names(issue)
            and isinstance(issue.get("url"), str)
        ):
            return "found", str(issue["url"])
    cmd = ["gh", "issue", "create", "--title", title, "--body", body, "--label", label]
    return "opened", runner(cmd).strip()


def _label_names(issue: dict[str, Any]) -> list[str]:
    labels = issue.get("labels")
    if not isinstance(labels, list):
        return []
    return [str(lab["name"]) for lab in labels if isinstance(lab, dict) and "name" in lab]


def close_issues_with_label(label: str, keep: int | None, runner: Runner = run) -> list[int]:
    """Close every open issue with `label` except number `keep`. Return those closed."""
    issues = run_json(
        ["gh", "issue", "list", "--state", "open", "--label", label, "--json", "number"],
        runner,
    )
    closed = [int(i["number"]) for i in issues or [] if int(i["number"]) != keep]
    for number in closed:
        runner(["gh", "issue", "close", str(number)])
    return closed
