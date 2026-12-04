"""TPL-040, TPL-041: the PreToolUse guard blocks risky actions."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from tests.conftest import ROOT, load_script

guard = load_script(".claude/hooks/guard.py")
GUARD = ROOT / ".claude/hooks/guard.py"


@pytest.fixture
def feature_branch(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(guard, "current_branch", lambda cwd: "feat/x")


@pytest.mark.parametrize(
    "command",
    [
        "git push origin main",
        "git push -u origin HEAD:main",
        "git -C repo push origin master",
        "git push --force origin feat/x",
        "git push -f",
        "git push --force-with-lease origin feat/x",
        "git push origin +feat/x",
        "git push origin v0.1.0",
        "git push --tags",
        "fly deploy",
        "make deploy",
        "npm run deploy && echo ok",
        "gh workflow run rollback.yml -f tag=v0.0.1",
        "ls && git push origin main",
    ],
)
def test_tpl_040_blocks_risky_commands(command: str, feature_branch: None) -> None:
    """TPL-040 [abuse]: push to main, force push, tag push, deploy and workflow runs."""
    assert guard.check_bash(command, ".") is not None


@pytest.mark.parametrize(
    "command",
    [
        "git push -u origin feat/001-lane1",
        "git push",
        "git commit -m 'push to main after deploy'",
        'git commit -m "explain why --force is bad"',
        "cat .github/workflows/deploy-staging.yml",
        "uv run python tools/deploy_mcp.py",
        "make test",
        "specify init --here --force",
    ],
)
def test_tpl_040_allows_safe_commands(command: str, feature_branch: None) -> None:
    """TPL-040: normal work on a feature branch is not blocked."""
    assert guard.check_bash(command, ".") is None


def test_tpl_040_blocks_any_push_while_on_main(monkeypatch: pytest.MonkeyPatch) -> None:
    """TPL-040 [abuse]: a bare `git push` from main would push main."""
    monkeypatch.setattr(guard, "current_branch", lambda cwd: "main")
    assert guard.check_bash("git push", ".") is not None


def test_current_branch_reads_git() -> None:
    assert guard.current_branch(str(ROOT)) != ""


def test_current_branch_outside_a_repo_is_empty(tmp_path: Path) -> None:
    assert guard.current_branch(str(tmp_path / "missing")) == ""


@pytest.mark.parametrize(
    "path",
    [
        ".env",
        "/repo/.env",
        "/repo/.env.production",
        "/repo/.github/workflows/ci.yml",
        "/repo/uv.lock",
        "/repo/.claude/locked-tests.txt",
    ],
)
def test_tpl_041_blocks_protected_paths(path: str, tmp_path: Path) -> None:
    """TPL-041 [abuse]: secrets, workflows, the lock file and the test lock are protected."""
    assert guard.check_edit(path, tmp_path) is not None


@pytest.mark.parametrize(
    "path", ["/repo/src/app/cli.py", "/repo/.envrc-notes.md", "/repo/docs/uv.lock.md"]
)
def test_tpl_041_allows_normal_paths(path: str, tmp_path: Path) -> None:
    """TPL-041: ordinary source and docs files are editable."""
    assert guard.check_edit(path, tmp_path) is None


def test_tpl_041_blocks_locked_tests(tmp_path: Path) -> None:
    """TPL-041 [abuse]: a test listed in .claude/locked-tests.txt can't be edited."""
    lock = tmp_path / ".claude/locked-tests.txt"
    lock.parent.mkdir()
    lock.write_text("tests/test_export.py\n\n")
    assert guard.check_edit(str(tmp_path / "tests/test_export.py"), tmp_path) is not None
    assert guard.check_edit(str(tmp_path / "tests/test_other.py"), tmp_path) is None


@pytest.mark.parametrize(
    ("payload", "code"),
    [
        ({"tool_name": "Bash", "tool_input": {"command": "git push origin main"}}, 2),
        ({"tool_name": "Write", "tool_input": {"file_path": "uv.lock"}}, 2),
        ({"tool_name": "NotebookEdit", "tool_input": {"notebook_path": ".env"}}, 2),
        ({"tool_name": "Edit", "tool_input": {"file_path": "src/app/cli.py"}}, 0),
        ({"tool_name": "Read", "tool_input": {"file_path": "README.md"}}, 0),
    ],
)
def test_hook_exit_codes(payload: dict[str, object], code: int, tmp_path: Path) -> None:
    """The hook speaks Claude Code's protocol: JSON on stdin, exit 2 + stderr to block."""
    payload["cwd"] = str(tmp_path)
    result = subprocess.run(
        [sys.executable, str(GUARD)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        check=False,
        env={"CLAUDE_PROJECT_DIR": str(tmp_path), "PATH": "/usr/bin:/bin"},
    )
    assert result.returncode == code
    if code == 2:
        assert result.stderr.startswith("Blocked:")
