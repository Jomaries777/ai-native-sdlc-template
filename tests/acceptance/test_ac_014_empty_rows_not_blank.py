"""AC-014: empty history and a failing gh source show 0/no activity/unavailable, never blank."""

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
    parse_rows,
    row_values,
    scenario,
)

ALLOWED_EMPTY = {"0", "no activity", "unavailable"}


@pytest.mark.acceptance
@pytest.mark.parametrize(
    ("steps", "failing_prefix", "unavailable_row", "idle_rows"),
    [
        (
            [{"date": "2026-09-01T00:00:00Z", "write": {"README.md": "# demo\n"}}],
            ("pr", "list"),
            "PR",
            ("Design", "CI", "Deploy", "Incident"),
        ),
        (  # an unborn repo has no history yet: Plan and Design are idle, not unavailable
            [],
            ("run", "list", "--workflow", "ci.yml"),
            "CI",
            ("Plan", "Design", "PR", "Deploy", "Incident"),
        ),
    ],
    ids=["idle-repo-pr-fails", "unborn-repo-ci-fails"],
)
def test_ac_014_empty_rows_not_blank(
    monkeypatch: pytest.MonkeyPatch,
    fake_gh: Callable[..., Path],
    gh_calls: Callable[[Path], list[list[str]]],
    git_repo: Callable[..., Path],
    steps: list[dict[str, Any]],
    failing_prefix: tuple[str, ...],
    unavailable_row: str,
    idle_rows: tuple[str, ...],
) -> None:
    clean_git_env(monkeypatch)
    repo = git_repo(steps)
    log = fake_gh(scenario(failing=[failing_prefix]))

    result = indicators(repo, "--end", END)

    assert result.returncode == 0, result.stderr
    calls = gh_calls(log)
    (create,) = [c for c in calls if c[:2] == ["issue", "create"]]
    assert flag(create, "--label") == "indicators"

    rows = parse_rows(flag(create, "--body"))
    assert [name for name, _ in rows] == list(ROWS)
    by_name: dict[str, list[str]] = {}
    for name, cells in rows:
        assert all(cells)
        vals = row_values(cells[0])
        assert vals and set(vals) <= ALLOWED_EMPTY, (name, vals)
        by_name[name] = vals

    assert set(by_name[unavailable_row]) == {"unavailable"}
    for idle in idle_rows:
        assert set(by_name[idle]) <= {"0", "no activity"}, (idle, by_name[idle])
