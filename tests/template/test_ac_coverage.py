"""TPL-002, TPL-014: the acceptance-criteria coverage gate."""

from pathlib import Path

import pytest

from tests.conftest import load_script

gate = load_script("scripts/check_ac_coverage.py")


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def test_tpl_002_empty_project_passes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """TPL-002: a fresh template has no specs and reports zero criteria."""
    assert gate.main(tmp_path) == 0
    assert "All 0 acceptance criteria have tests." in capsys.readouterr().out


def test_tpl_014_missing_test_fails(tmp_path: Path) -> None:
    """TPL-014: an AC-NNN without a tests/acceptance test fails the gate."""
    write(tmp_path / "specs/001-x/spec.md", "AC-001 works\nAC-002 [abuse]: rejects ../")
    write(tmp_path / "tests/acceptance/test_ac_001_works.py", "def test_ac_001(): ...")
    errors, pending, count = gate.check(tmp_path)
    assert count == 2
    assert errors == ["No acceptance test for: AC-002"]
    assert pending == []


def test_tpl_014_spec_without_abuse_case_fails(tmp_path: Path) -> None:
    """TPL-014: every spec needs at least one [abuse] criterion."""
    write(tmp_path / "specs/001-x/spec.md", "AC-001 works")
    write(tmp_path / "tests/acceptance/test_ac_001_works.py", "def test_ac_001(): ...")
    errors, _, _ = gate.check(tmp_path)
    assert len(errors) == 1
    assert "no [abuse] acceptance criterion" in errors[0]


def test_tpl_014_fully_covered_spec_passes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """TPL-014: all criteria tested, abuse case present -> pass."""
    write(tmp_path / "specs/001-x/spec.md", "AC-001 works\nAC-002 [abuse]: rejects ../")
    write(tmp_path / "tests/acceptance/ui/test_ac_001.py", "def test_ac_001(): ...")
    write(tmp_path / "tests/acceptance/test_ac_002.py", "def test_ac_002(): ...")
    assert gate.main(tmp_path) == 0
    assert "All 2 acceptance criteria" in capsys.readouterr().out


def test_tpl_014_failure_exit_code(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    write(tmp_path / "specs/001-x/spec.md", "AC-001 [abuse]")
    assert gate.main(tmp_path) == 1
    assert "AC-001" in capsys.readouterr().err


SPEC_PR_SPEC = """# Feature Specification: CSV export

**Feature Branch**: `001-csv-export`
**Status**: Draft

## Acceptance criteria
- **AC-001** [abuse] Given a path with `../`, when I export, then it is refused.
"""


def test_tpl_014_spec_pr_without_acceptance_tests_passes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """TPL-014: the spec PR (gate 1) adds only specs/NNN-<slug>/, before any lane
    has written an acceptance test. The required `acceptance` check must pass,
    or the human cannot merge it under the main ruleset."""
    monkeypatch.delenv("GITHUB_REF_TYPE", raising=False)  # a PR runs on a branch
    folder = tmp_path / "specs/001-csv-export"
    write(folder / "intent.md", "# Intent: CSV export\n")
    write(folder / "spec.md", SPEC_PR_SPEC)
    write(folder / "plan.md", "# Plan: CSV export\n")
    write(folder / "tasks.md", "# Tasks: CSV export\n")
    assert gate.main(tmp_path) == 0


@pytest.mark.parametrize(
    ("status_line", "label"),
    [
        ("**Status**: Draft", "Draft"),
        ("Status: **APPROVED — gate 1, 2026-12-05**", "Approved"),
        ("Status: building", "Building"),
    ],
)
def test_tpl_014_unfinished_spec_lists_missing_tests(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], status_line: str, label: str
) -> None:
    """TPL-014: before Status is Done, a missing AC test is listed, not an error."""
    write(tmp_path / "specs/001-x/spec.md", f"{status_line}\nAC-001 works\nAC-002 [abuse]")
    write(tmp_path / "tests/acceptance/test_ac_001.py", "def test_ac_001(): ...")
    errors, pending, count = gate.check(tmp_path)
    assert (errors, count) == ([], 2)
    assert pending == [
        f"specs/001-x/spec.md (Status: {label}): no acceptance test yet for AC-002"
        " (required once its Status is Done)"
    ]
    assert gate.main(tmp_path) == 0
    assert "specs not yet Done may still miss tests" in capsys.readouterr().out


def test_tpl_014_done_spec_missing_test_fails(tmp_path: Path) -> None:
    """TPL-014: at Status Done every AC-NNN needs its test."""
    write(tmp_path / "specs/001-x/spec.md", "**Status**: Done\nAC-001 works\nAC-002 [abuse]")
    write(tmp_path / "tests/acceptance/test_ac_001.py", "def test_ac_001(): ...")
    errors, _, _ = gate.check(tmp_path)
    assert errors == ["No acceptance test for: AC-002"]


def test_tpl_014_draft_spec_still_needs_abuse_case(tmp_path: Path) -> None:
    """TPL-014: the [abuse] criterion is required at every status."""
    write(tmp_path / "specs/001-x/spec.md", "**Status**: Draft\nAC-001 works")
    errors, _, _ = gate.check(tmp_path)
    assert len(errors) == 1
    assert "no [abuse] acceptance criterion" in errors[0]


def test_tpl_014_unknown_status_fails_and_stays_strict(tmp_path: Path) -> None:
    """TPL-014: a typo in Status can't switch the gate off."""
    write(tmp_path / "specs/001-x/spec.md", "Status: In progress\nAC-001 [abuse]")
    errors, pending, _ = gate.check(tmp_path)
    assert errors == [
        "specs/001-x/spec.md: unknown Status 'In progress'; use Draft, Approved, Building or Done",
        "No acceptance test for: AC-001",
    ]
    assert pending == []


def test_tpl_014_done_and_unfinished_specs_together(tmp_path: Path) -> None:
    """TPL-014: each spec's status applies to its own criteria only."""
    write(tmp_path / "specs/001-a/spec.md", "**Status**: Done\nAC-001 [abuse]")
    write(tmp_path / "specs/002-b/spec.md", "**Status**: Building\nAC-002 [abuse]")
    write(tmp_path / "tests/acceptance/test_ac_001.py", "def test_ac_001(): ...")
    errors, pending, count = gate.check(tmp_path)
    assert (errors, count) == ([], 2)
    assert len(pending) == 1
    assert "002-b" in pending[0]
    assert "AC-002" in pending[0]


def test_tpl_014_status_in_body_text_does_not_count(tmp_path: Path) -> None:
    """TPL-014: only the header's Status line counts; a spec without one stays strict."""
    spec = (
        "# Feature Specification: posts\n\n## Key Entities\n"
        "Status: draft or published\n\n## Acceptance criteria\n"
        "- **AC-001** [abuse] Given a post\n  Status: Draft is shown\n"
    )
    write(tmp_path / "specs/001-x/spec.md", spec)
    errors, pending, _ = gate.check(tmp_path)
    assert errors == ["No acceptance test for: AC-001"]
    assert pending == []
