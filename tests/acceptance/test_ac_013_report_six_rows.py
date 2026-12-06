"""AC-013: weekly report publishes one `indicators` issue with all six rows filled."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from indicators_helpers import (
    END,
    ROWS,
    clean_git_env,
    flag,
    indicators,
    merged_pr,
    parse_rows,
    row_values,
    scenario,
    wf_run,
)

# The window for END (Fri 2026-12-04) is [START, AFTER); BEFORE and AFTER seed decoys.
START, BEFORE, AFTER = "2026-11-28T00:00:00Z", "2026-11-27T23:59:59Z", "2026-12-05T00:00:00Z"


def intent(name: str) -> str:
    return f"# Intent: {name}\n\n## Problem\nNeed {name}.\n\n## Outcome\n{name} ships.\n"


def issue(number: int, title: str, created: str) -> dict[str, Any]:
    return {"number": number, "title": title, "state": "OPEN", "createdAt": created}


HISTORY: list[dict[str, Any]] = [
    {"date": "2026-10-20T10:00:00Z", "write": {"intents/alpha.md": intent("Alpha")}},
    {
        "date": "2026-10-23T10:00:00Z",
        "mv": [["intents/alpha.md", "specs/001-alpha/intent.md"]],
        "write": {"specs/001-alpha/spec.md": "# Alpha\n", "specs/001-alpha/tasks.md": "# T\n"},
    },
    {"date": "2026-11-20T00:00:00Z", "write": {"intents/gamma.md": intent("Gamma")}},
    {  # decoys: a spec merge, a loose intent and an alpha rework commit, 1 s too early
        "date": BEFORE,
        "mv": [["intents/gamma.md", "specs/003-gamma/intent.md"]],
        "write": {
            "specs/003-gamma/spec.md": "# Gamma\n",
            "intents/early.md": intent("Early"),
            "specs/001-alpha/spec.md": "# Alpha v2\n",
        },
    },
    {"date": START, "write": {"intents/beta.md": intent("Beta")}},
    {"date": "2026-12-01T10:00:00Z", "write": {"intents/delta.md": intent("Delta")}},
    {
        "date": "2026-12-02T12:00:00Z",
        "mv": [["intents/beta.md", "specs/002-beta/intent.md"]],
        "write": {"specs/002-beta/spec.md": "# Beta\n\n**Status**: Draft\n"},
    },
    {
        "date": "2026-12-03T10:00:00Z",
        "write": {"specs/002-beta/plan.md": "# Plan\n", "specs/002-beta/tasks.md": "# Tasks\n"},
    },
    {"date": "2026-12-04T23:59:59Z", "write": {"specs/002-beta/spec.md": "# Beta v2\n"}},
    {  # decoys: a new intent + spec and a beta rework commit, at the first instant after
        "date": AFTER,
        "write": {
            "specs/004-late/intent.md": intent("Late"),
            "specs/004-late/spec.md": "# Late\n",
            "specs/002-beta/spec.md": "# Beta v3\n",
        },
    },
]
SEEDED_GH = scenario(
    merged_prs=[
        merged_pr("2026-11-27T20:00:00Z", START, "intents/beta.md"),  # 4 h
        merged_pr("2026-12-01T08:00:00Z", "2026-12-01T10:00:00Z", "intents/delta.md"),  # 2 h
        merged_pr("2026-12-02T00:00:00Z", "2026-12-02T12:00:00Z", "specs/002-beta/spec.md"),
        merged_pr("2026-11-23T19:59:59Z", BEFORE, "intents/early.md"),  # decoy, 100 h
        merged_pr("2026-11-30T20:00:00Z", AFTER, "intents/late.md"),  # decoy, 100 h
    ],
    open_prs=[{"number": 13}, {"number": 14}],
    ci_runs=[
        wf_run("success", START),
        wf_run("success", "2026-12-01T10:00:00Z"),
        wf_run("success", "2026-12-04T23:59:59Z"),
        wf_run("failure", "2026-12-02T10:00:00Z"),
        wf_run("", "2026-12-04T23:00:00Z", status="in_progress"),  # a run, but not completed
        wf_run("failure", BEFORE),
        wf_run("failure", AFTER),
    ],
    release_runs=[
        wf_run("success", "2026-12-01T12:00:00Z", "v1.2.0"),
        wf_run("failure", "2026-12-03T12:00:00Z", "v1.2.1"),
        wf_run("success", BEFORE, "v1.1.0"),
        wf_run("failure", AFTER, "v1.2.2"),
    ],
    staging_runs=[
        wf_run("success", "2026-12-01T12:30:00Z", "deploy-staging v1.2.0"),
        wf_run("failure", "2026-12-03T12:30:00Z", "deploy-staging v1.2.1"),
        wf_run("success", BEFORE, "deploy-staging v1.1.0"),
        wf_run("success", AFTER, "deploy-staging v1.2.0"),
    ],
    # Oldest first (gh lists newest first); the newest drill counts even after the window.
    drill_runs=[wf_run("failure", START, "drill"), wf_run("success", AFTER, "drill")],
    rollback_runs=[
        wf_run("success", "2026-12-02T08:00:00Z", "rollback production v1.1.0"),
        wf_run("success", START, "rollback staging v1.1.0 drill 1-1-back"),
        wf_run("success", BEFORE, "rollback production v1.0.0"),
        wf_run("success", AFTER, "rollback production v1.0.0"),
    ],
    alert_issues=[
        issue(41, "Drill: staging rollback failed", START),
        issue(39, "Indicators: week ending 2026-11-27", "2026-11-28T02:00:00Z"),
        issue(40, "Monitor: CI pass rate dropped", "2026-12-02T09:00:00Z"),
        issue(38, "Monitor: CI pass rate dropped", BEFORE),
        issue(42, "Drill: staging rollback failed", AFTER),
    ],
    open_reports=[
        {"number": 6, "title": "Indicators: week ending 2026-12-04", "url": "u6", "labels": []},
        {
            "number": 7,
            "title": "Indicators: week ending 2026-11-27",
            "url": "u7",
            "labels": [{"name": "indicators"}],
        },
        {
            "number": 8,
            "title": "Indicators: week ending 2026-11-20",
            "url": "u8",
            "labels": [{"name": "indicators"}],
        },
    ],
)
EXPECTED = {
    "Plan": ["2", "3.0", "100%"],  # beta + delta; median(4 h, 2 h); alpha reached a spec
    "Design": ["1", "4.5", "1"],  # beta spec; 11-28 00:00 -> 12-02 12:00; one spec.md commit
    "PR": ["3", "4.0", "2"],  # median(4 h, 2 h, 12 h)
    "CI": ["5", "75%"],  # 3 successes / 4 completed runs
    "Deploy": ["1", "1", "2", "success"],
    "Incident": ["1", "1", "1"],  # rollback staging (drill) is not a production rollback
}


@pytest.mark.acceptance
def test_ac_013_report_six_rows(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    fake_gh: Callable[..., Path],
    gh_calls: Callable[[Path], list[list[str]]],
    git_repo: Callable[..., Path],
) -> None:
    clean_git_env(monkeypatch)
    repo = git_repo(HISTORY)
    log = fake_gh(SEEDED_GH)
    summary = tmp_path / "summary.md"

    result = indicators(repo, "--end", END, summary=summary)

    assert result.returncode == 0, result.stderr
    calls = gh_calls(log)
    assert [c for c in calls if c[:2] == ["issue", "edit"]] == []
    creates = [c for c in calls if c[:2] == ["issue", "create"]]
    assert len(creates) == 1
    (create,) = creates
    assert flag(create, "--label") == "indicators"
    assert flag(create, "--title") == f"Indicators: week ending {END}"
    body = flag(create, "--body")
    header = body.splitlines()[0]
    assert "2026-11-28" in header and END in header
    assert summary.read_text().strip() == body.strip()

    rows = parse_rows(body)
    assert [name for name, _ in rows] == list(ROWS)
    assert all(all(cells) for _, cells in rows)
    assert {name: row_values(cells[0]) for name, cells in rows} == EXPECTED

    plan_cell = rows[0][1][0]
    assert "2026-10-10" in plan_cell and "2026-11-06" in plan_cell
    assert any(marker in plan_cell for marker in ("4-8", "4\u20138"))
    closed = [c[2] for c in calls if c[:2] == ["issue", "close"]]
    assert "6" not in closed and closed == ["7", "8"]
