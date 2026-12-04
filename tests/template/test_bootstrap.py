"""TPL-001, TPL-004, TPL-005, TPL-044: scripts/bootstrap.py and SETUP.md."""

import json
import re
import shutil
from collections.abc import Sequence
from pathlib import Path

import pytest

from tests.conftest import ROOT, load_script

bootstrap = load_script("scripts/bootstrap.py")

TEMPLATE_FILES = [
    "pyproject.toml",
    "CLAUDE.md",
    "README.md",
    ".claude/claude-security-guidance.md",
    "tests/unit/test_cli.py",
    "evals/_example/check.sh",
    "src/app/__init__.py",
    "src/app/__main__.py",
    "src/app/cli.py",
]


@pytest.fixture
def project(tmp_path: Path) -> Path:
    for relative in TEMPLATE_FILES:
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / relative, target)
    return tmp_path


class FakeGitHub:
    """Records gh calls and answers the read-only ones."""

    def __init__(self, visibility: str = "PUBLIC", is_template: bool = False) -> None:
        self.calls: list[list[str]] = []
        self.rulesets: list[dict[str, object]] = []
        self.repo = {
            "nameWithOwner": "me/demo",
            "visibility": visibility,
            "isTemplate": is_template,
        }

    def __call__(self, cmd: Sequence[str], stdin: str | None) -> str:
        cmd = list(cmd)
        self.calls.append(cmd)
        if cmd[:3] == ["gh", "repo", "view"]:
            return json.dumps(self.repo)
        if cmd == ["gh", "api", "repos/me/demo/rulesets"]:
            return json.dumps(self.rulesets)
        if "POST" in cmd:
            assert stdin is not None
            self.rulesets.append({"id": 7, **json.loads(stdin)})
        return ""

    def writes(self) -> list[list[str]]:
        return [c for c in self.calls if c[:2] == ["gh", "label"] or "-X" in c]


# --- TPL-044: names are validated before anything changes -------------------


@pytest.mark.parametrize(
    "name",
    [
        "",
        "../x",
        "a/b",
        "my app",
        "x;rm -rf ~",
        "$(id)",
        "App",
        "-x",
        "x-",
        "a--b",
        "1abc",
        "class",
        "json",
        "a" * 51,
    ],
)
def test_tpl_044_rejects_unsafe_names(name: str, project: Path) -> None:
    """TPL-044 [abuse]: path, shell and Python-unsafe names are refused, nothing changes."""
    before = {p: p.read_bytes() for p in project.rglob("*") if p.is_file()}
    with pytest.raises(ValueError, match="invalid name"):
        bootstrap.validate_name(name)
    argv = ["--skip-github", "--", name]  # "--" so "-x" reaches validation, not argparse
    assert bootstrap.main(argv, root=project, runner=FakeGitHub()) == 2
    assert {p: p.read_bytes() for p in project.rglob("*") if p.is_file()} == before


@pytest.mark.parametrize(
    ("name", "package"), [("budget-cli", "budget_cli"), ("x", "x"), ("app2", "app2")]
)
def test_valid_names(name: str, package: str) -> None:
    assert bootstrap.validate_name(name) == package


# --- TPL-001: rename -----------------------------------------------------------


def test_tpl_001_rename_replaces_placeholder(project: Path) -> None:
    """TPL-001: package, project name, entry point, CLAUDE.md and guidance titles."""
    changed = bootstrap.rename(project, "budget-cli")
    assert "src/app -> src/budget_cli" in changed
    assert not (project / "src/app").exists()
    assert (project / "src/budget_cli/cli.py").is_file()

    pyproject = (project / "pyproject.toml").read_text()
    assert 'name = "budget-cli"' in pyproject
    assert 'budget-cli = "budget_cli.cli:main"' in pyproject
    assert (project / "CLAUDE.md").read_text().startswith("# budget-cli\n")
    guidance = (project / ".claude/claude-security-guidance.md").read_text()
    assert guidance.startswith("# Security guidance for budget-cli\n")
    assert (project / "README.md").read_text().startswith("# budget-cli\n")

    word = re.compile(r"\bapp\b")
    renamed = [project / "tests/unit/test_cli.py", project / "evals/_example/check.sh"]
    for path in [*renamed, *(project / "src").rglob("*.py")]:
        assert not word.search(path.read_text()), path
    assert not re.search(r'^(name = "app"|app = )', pyproject, re.M)


def test_tpl_001_rename_is_idempotent(project: Path) -> None:
    bootstrap.rename(project, "budget-cli")
    snapshot = {p: p.read_bytes() for p in project.rglob("*") if p.is_file()}
    assert bootstrap.rename(project, "budget-cli") == []
    assert {p: p.read_bytes() for p in project.rglob("*") if p.is_file()} == snapshot


def test_rename_dry_run_changes_nothing(project: Path) -> None:
    before = {p: p.read_bytes() for p in project.rglob("*") if p.is_file()}
    assert bootstrap.rename(project, "budget-cli", dry_run=True)
    assert {p: p.read_bytes() for p in project.rglob("*") if p.is_file()} == before


def test_rename_to_placeholder_is_a_no_op(project: Path) -> None:
    assert bootstrap.rename(project, "app") == []


# --- TPL-004: GitHub settings ------------------------------------------------


def test_tpl_004_creates_then_updates_ruleset(project: Path) -> None:
    """TPL-004: label, ruleset, alerts, CodeQL; a second run updates, never duplicates."""
    gh = FakeGitHub()
    first = bootstrap.apply_github(gh.repo, gh)
    assert "ruleset main: created" in first
    assert "CodeQL default setup on" in first
    second = bootstrap.apply_github(gh.repo, gh)
    assert "ruleset main: updated" in second
    assert len(gh.rulesets) == 1
    assert ["gh", "api", "-X", "PUT", "repos/me/demo/rulesets/7", "--input", "-"] in gh.calls
    label = next(c for c in gh.calls if c[:3] == ["gh", "label", "create"])
    assert "--force" in label


def test_tpl_004_ruleset_requires_checks_and_blocks_force_push() -> None:
    body = bootstrap.ruleset_body()
    rules = {rule["type"]: rule for rule in body["rules"]}
    assert {"pull_request", "required_status_checks", "non_fast_forward", "deletion"} <= set(rules)
    checks = rules["required_status_checks"]["parameters"]["required_status_checks"]
    assert [c["context"] for c in checks] == ["lint", "unit", "acceptance", "security", "ui-review"]


def test_private_repo_skips_codeql() -> None:
    gh = FakeGitHub(visibility="PRIVATE")
    assert "CodeQL default setup on" not in bootstrap.apply_github(gh.repo, gh)
    assert not any("code-scanning" in " ".join(c) for c in gh.calls)


def test_github_dry_run_only_reads() -> None:
    gh = FakeGitHub()
    bootstrap.apply_github(gh.repo, gh, dry_run=True)
    assert gh.writes() == []


def test_main_refuses_to_rename_the_template_itself(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(bootstrap.shutil, "which", lambda _: "/usr/bin/gh")
    gh = FakeGitHub(is_template=True)
    assert bootstrap.main(["budget-cli"], root=project, runner=gh) == 2
    assert (project / "src/app").is_dir()


def test_main_full_run_with_fakes(project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bootstrap.shutil, "which", lambda _: "/usr/bin/gh")
    gh = FakeGitHub()
    assert bootstrap.main(["budget-cli"], root=project, runner=gh) == 0
    assert ["make", "test"] in gh.calls
    assert ["uv", "lock"] in gh.calls
    assert len(gh.rulesets) == 1


def test_main_dry_run(project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bootstrap.shutil, "which", lambda _: "/usr/bin/gh")
    gh = FakeGitHub()
    assert bootstrap.main(["budget-cli", "--dry-run"], root=project, runner=gh) == 0
    assert gh.writes() == []
    assert ["make", "test"] not in gh.calls
    assert (project / "src/app").is_dir()


def test_main_without_gh(project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bootstrap.shutil, "which", lambda _: None)
    assert bootstrap.main(["budget-cli"], root=project, runner=FakeGitHub()) == 1


def test_run_returns_stdout() -> None:
    assert bootstrap.run(["echo", "hi"]) == "hi\n"


# --- TPL-005: SETUP.md --------------------------------------------------------


def test_tpl_005_setup_lists_manual_steps_in_order(root: Path) -> None:
    text = (root / "SETUP.md").read_text()
    steps = [
        "scripts/bootstrap.sh",
        "/install-github-app",
        "SEMGREP_APP_TOKEN",
        "agent.json",
        "production",
        "PROD_URL",
        "DEPLOY_ENABLED",
        "Aikido",
    ]
    positions = [text.index(step) for step in steps]
    assert positions == sorted(positions)
    assert "Dependabot alerts" in text
