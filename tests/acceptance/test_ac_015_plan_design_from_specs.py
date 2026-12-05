"""AC-015: Plan and Design come solely from Spec Kit `intents/` -> `specs/` git history."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from indicators_helpers import (
    END,
    ROWS,
    clean_git_env,
    commit_on,
    indicators,
    merged_pr,
    parse_rows,
    row_values,
    scenario,
)

BETA = "# Intent: Beta\n\n## Problem\nNeed beta.\n\n## Outcome\nBeta works.\n"
GAMMA = "# Intent: Gamma\n\n## Problem\nNeed gamma.\n\n## Outcome\nGamma works.\n"
HISTORY: list[dict[str, Any]] = [
    {
        "date": "2026-10-20T10:00:00Z",
        "write": {"intents/alpha.md": BETA, "intents/README.md": "how to write intents\n"},
    },
    {"date": "2026-10-22T10:00:00Z", "write": {"intents/dropped.md": GAMMA}},
    {
        "date": "2026-10-22T22:00:00Z",
        "mv": [["intents/alpha.md", "specs/001-alpha/intent.md"]],
        "write": {"specs/001-alpha/spec.md": "# Alpha\n\n**Status**: Done\n"},
    },
    {"date": "2026-11-29T12:00:00Z", "write": {"intents/beta.md": BETA}},
    {"date": "2026-11-30T12:00:00Z", "write": {"intents/gamma.md": GAMMA}},
    {
        "date": "2026-12-02T00:00:00Z",
        "mv": [["intents/beta.md", "specs/002-beta/intent.md"]],
        "write": {"specs/002-beta/spec.md": "# Beta\n\n**Status**: Draft\n"},
    },
    {"date": "2026-12-02T09:00:00Z", "write": {"specs/002-beta/spec.md": "# Beta clarified\n"}},
    {
        "date": "2026-12-02T15:00:00Z",
        "write": {"specs/002-beta/plan.md": "# Plan\n", "specs/002-beta/tasks.md": "# Tasks\n"},
    },
    {"date": "2026-12-03T10:00:00Z", "write": {"specs/002-beta/spec.md": "# Beta v2\n"}},
    {"date": "2026-12-04T10:00:00Z", "write": {"specs/002-beta/spec.md": "# Beta v3\n"}},
    {"date": "2026-12-04T16:00:00Z", "write": {"specs/002-beta/spec.md": "# Beta v4\n"}},
]
PRS = [
    merged_pr("2026-11-29T10:00:00Z", "2026-11-29T12:00:00Z", "intents/beta.md"),
    merged_pr("2026-11-30T07:00:00Z", "2026-11-30T12:00:00Z", "intents/gamma.md"),
    merged_pr("2026-12-03T00:00:00Z", "2026-12-04T00:00:00Z", "src/app/cli.py"),
]


@pytest.mark.acceptance
def test_ac_015_plan_design_from_specs(
    monkeypatch: pytest.MonkeyPatch,
    fake_gh: Callable[..., Path],
    gh_calls: Callable[[Path], list[list[str]]],
    git_repo: Callable[..., Path],
) -> None:
    clean_git_env(monkeypatch)
    repo = git_repo(HISTORY)
    log = fake_gh(scenario(merged_prs=PRS))

    first = indicators(repo, "--end", END, "--dry-run")
    assert first.returncode == 0, first.stderr
    rows = {name: row_values(cells[0]) for name, cells in parse_rows(first.stdout)}
    assert tuple(rows) == ROWS[:2]  # the gh rows come in lane 4b
    assert rows["Plan"] == ["2", "3.5", "50%"]
    assert rows["Design"] == ["1", "2.5", "3"]
    assert not [c for c in gh_calls(log) if c[:2] in (["issue", "create"], ["issue", "close"])]

    # Decoy OpenSDLC `changes/` history must not affect Plan or Design.
    commit_on(
        repo,
        "2026-12-01T12:00:00Z",
        "decoy changes",
        {
            "changes/999-decoy/intent.md": BETA,
            "changes/999-decoy/spec.md": "# Decoy\n",
            "changes/999-decoy/tasks.md": "# Decoy tasks\n",
        },
    )
    commit_on(repo, "2026-12-04T18:00:00Z", "decoy rework", {"changes/999-decoy/spec.md": "# v2\n"})

    second = indicators(repo, "--end", END, "--dry-run")
    assert second.returncode == 0, second.stderr
    after = {name: row_values(cells[0]) for name, cells in parse_rows(second.stdout)}
    assert after["Plan"] == ["2", "3.5", "50%"]
    assert after["Design"] == ["1", "2.5", "3"]
