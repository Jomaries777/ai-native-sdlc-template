"""TPL-016: the tasks template Spec Kit resolves requires tests, written first."""

import re
import subprocess
from pathlib import Path

OVERRIDE = ".specify/templates/overrides/tasks-template.md"


def resolved_tasks_template(root: Path) -> str:
    """Return the template /speckit-tasks gets, via Spec Kit's own resolver."""
    result = subprocess.run(
        ["bash", ".specify/scripts/bash/resolve-template.sh", "tasks-template"],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout


def test_tpl_016_override_is_what_spec_kit_resolves(root: Path) -> None:
    override = root / OVERRIDE
    assert override.is_file(), f"{OVERRIDE} is missing"
    assert resolved_tasks_template(root) == override.read_text()


def test_tpl_016_tests_are_not_optional(root: Path) -> None:
    text = resolved_tasks_template(root)
    for phrase in (r"\bOPTIONAL\b", r"if (tests )?requested", r"if included"):
        assert not re.search(phrase, text, re.IGNORECASE), phrase


def test_tpl_016_one_acceptance_test_per_criterion_written_first(root: Path) -> None:
    text = resolved_tasks_template(root)
    assert "tests/acceptance/test_ac_" in text
    assert "@pytest.mark.acceptance" in text
    assert "tests/unit/" in text
    assert re.search(r"tests are REQUIRED", text, re.IGNORECASE)
    assert re.search(r"FAIL before", text)
