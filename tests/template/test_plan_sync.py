"""TPL-012: the plan-sync pre-commit hook."""

import pytest

from tests.conftest import load_script

plan_sync = load_script("scripts/check_plan_sync.py")


@pytest.mark.parametrize(
    ("files", "expected"),
    [
        (["src/app/cli.py"], True),
        (["src/app/cli.py", "specs/001-x/plan.md"], False),
        (["README.md"], False),
        ([], False),
    ],
)
def test_tpl_012_needs_plan_update(files: list[str], expected: bool) -> None:
    assert plan_sync.needs_plan_update(files) is expected


def test_tpl_012_main_fails_without_plan(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(plan_sync, "staged_files", lambda: ["src/app/cli.py"])
    assert plan_sync.main() == 1
    assert "SKIP=plan-sync" in capsys.readouterr().err


def test_tpl_012_main_passes_with_plan(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(plan_sync, "staged_files", lambda: ["src/a.py", "specs/1/plan.md"])
    assert plan_sync.main() == 0


def test_staged_files_runs_git() -> None:
    assert isinstance(plan_sync.staged_files(), list)
