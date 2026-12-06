"""Shared fake-gh scenarios and subprocess helpers for AC-013…015 (spec 001 US4)."""

import os
import subprocess
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
END = "2026-12-04"  # a Friday: the report covers Sat 2026-11-28 .. Fri 2026-12-04 (UTC)
ROWS = ("Plan", "Design", "PR", "CI", "Deploy", "Incident")
STRIP_ENV = ("GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY")


def clean_git_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Clear hook-injected GIT_* variables so temp repos stay isolated.

    Example: ``clean_git_env(monkeypatch)``
    """
    for key in [k for k in os.environ if k.startswith("GIT_")]:
        monkeypatch.delenv(key, raising=False)


def commit_on(repo: Path, date: str, message: str, files: dict[str, str]) -> None:
    """Append one dated commit to an existing temporary git repository.

    Example: ``commit_on(repo, "2026-12-04T18:00:00Z", "decoy", {"changes/a.md": "x"})``
    """
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env |= {"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date}
    for path, text in files.items():
        target = repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
        subprocess.run(["git", "add", path], cwd=repo, env=env, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-q", "-m", message], cwd=repo, env=env, check=True, capture_output=True
    )


def merged_pr(opened: str, merged: str, path: str) -> dict[str, Any]:
    """Build one merged `gh pr list` record; `intents/` paths mark an intent PR.

    Example: ``merged_pr("2026-11-30T06:00:00Z", "2026-11-30T10:00:00Z", "intents/b.md")``
    """
    return {"createdAt": opened, "mergedAt": merged, "files": [{"path": path}]}


def wf_run(
    conclusion: str, created: str, title: str = "run", status: str = "completed"
) -> dict[str, str]:
    """Build one `gh run list` record.

    Example: ``wf_run("success", "2026-12-01T10:00:00Z", "deploy-staging v1.2.0")``
    """
    return {"conclusion": conclusion, "status": status, "displayTitle": title, "createdAt": created}


def _has_label(issue: Mapping[str, Any], label: str) -> bool:
    return any(
        isinstance(item, Mapping) and item.get("name") == label for item in issue.get("labels", ())
    )


def _issue_list_rules(state: str, issues: list[dict[str, Any]]) -> list[dict[str, Any]]:
    labels = sorted(
        {
            str(item["name"])
            for issue in issues
            for item in issue.get("labels", ())
            if isinstance(item, Mapping) and "name" in item
        }
    )
    rules: list[dict[str, Any]] = []
    for label in labels:
        matched = [i for i in issues if _has_label(i, label)]
        rules.append(
            {"match": ["issue", "list", "--state", state, "--label", label], "stdout": matched}
        )
        rules.append(
            {"match": ["issue", "list", "--label", label, "--state", state], "stdout": matched}
        )
    rules.append({"match": ["issue", "list", "--state", state, "--label"], "stdout": []})
    rules.append({"match": ["issue", "list", "--state", state], "stdout": issues})
    return rules


def scenario(
    *,
    merged_prs: list[dict[str, Any]] | None = None,
    open_prs: list[dict[str, Any]] | None = None,
    ci_runs: list[dict[str, Any]] | None = None,
    release_runs: list[dict[str, Any]] | None = None,
    staging_runs: list[dict[str, Any]] | None = None,
    drill_runs: list[dict[str, Any]] | None = None,
    rollback_runs: list[dict[str, Any]] | None = None,
    alert_issues: list[dict[str, Any]] | None = None,
    open_reports: list[dict[str, Any]] | None = None,
    failing: Sequence[Sequence[str]] = (),
) -> list[dict[str, Any]]:
    """Build fake-gh rules for one `scripts/indicators.py` invocation.

    Example: ``fake_gh(scenario(failing=[("pr", "list")]))``
    """
    failures = [{"match": list(prefix), "exit": 1, "stderr": "HTTP 502\n"} for prefix in failing]
    merged, opened = merged_prs or [], open_prs or []
    return [
        *failures,
        {"match": ["pr", "list", "--state", "merged"], "stdout": merged},
        {"match": ["pr", "list", "--state", "open"], "stdout": opened},
        {"match": ["run", "list", "--workflow", "ci.yml"], "stdout": ci_runs or []},
        {"match": ["run", "list", "--workflow", "release.yml"], "stdout": release_runs or []},
        {
            "match": ["run", "list", "--workflow", "deploy-staging.yml"],
            "stdout": staging_runs or [],
        },
        {"match": ["run", "list", "--workflow", "rollback-drill.yml"], "stdout": drill_runs or []},
        {"match": ["run", "list", "--workflow", "rollback.yml"], "stdout": rollback_runs or []},
        *_issue_list_rules("all", alert_issues or []),
        *_issue_list_rules("open", open_reports or []),
        {"match": ["issue", "list", "--label"], "stdout": []},
        {"match": ["issue", "create"], "stdout": "https://github.com/me/demo/issues/99\n"},
        {"match": ["issue", "edit"], "stdout": ""},
        {"match": ["issue", "close"], "stdout": ""},
    ]


def indicators(
    repo: Path, *args: str, summary: Path | None = None
) -> subprocess.CompletedProcess[str]:
    """Run `scripts/indicators.py` as a subprocess inside `repo` with fake `gh` on PATH.

    Example: ``indicators(repo, "--end", END, "--dry-run")``
    """
    env = {k: v for k, v in os.environ.items() if k not in STRIP_ENV and not k.startswith("GIT_")}
    env |= {
        "GH_REPO": "me/demo",
        "GITHUB_REPOSITORY": "me/demo",
        "GITHUB_SERVER_URL": "https://github.com",
    }
    if summary is not None:
        env["GITHUB_STEP_SUMMARY"] = str(summary)
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts/indicators.py"), *args],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )


def flag(call: Sequence[str], name: str) -> str:
    """Return the option argument immediately following `name` in a `gh` argv list.

    Example: ``flag(["issue", "create", "--label", "indicators"], "--label")``
    """
    for i, arg in enumerate(call[:-1]):
        if arg == name:
            return call[i + 1]
    raise AssertionError(f"no {name} in {call}")


def parse_rows(markdown: str) -> list[tuple[str, list[str]]]:
    """Extract `(row_name, [values_cell, ...])` data rows from the markdown report table.

    Example: ``parse_rows("| Row | Values |\\n|---|---|\\n| Plan | a: 1 |")``
    """
    table = [line.strip() for line in markdown.splitlines() if line.strip().startswith("|")]
    rows: list[tuple[str, list[str]]] = []
    for line in table[2:]:
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        rows.append((cells[0].strip("*_ "), cells[1:]))
    return rows


def row_values(cell: str) -> list[str]:
    """Extract the value strings from a `label: value; ...` table cell.

    Example: ``row_values("runs on main: 4; pass rate: 75%")``
    """
    return [part.rsplit(":", 1)[-1].strip() for part in cell.split(";") if part.strip()]
