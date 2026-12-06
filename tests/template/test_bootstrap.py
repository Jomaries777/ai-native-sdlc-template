"""TPL-001, TPL-004, TPL-005, TPL-044: scripts/bootstrap.py and SETUP.md."""

import json
import re
import shutil
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

import pytest

from tests.conftest import ROOT, load_script

bootstrap = load_script("scripts/bootstrap.py")

# A small stand-in for the template, so these tests still run after the rename.
PLACEHOLDER_FILES = {
    "pyproject.toml": (
        '[project]\nname = "app"\nversion = "0.1.0"\n\n[project.scripts]\napp = "app.cli:main"\n'
    ),
    "CLAUDE.md": "# app\n\n## Commands\n",
    "README.md": "# ai-native-sdlc-template\n\n## Part A: Set up\n\nSteps.\n",
    ".claude/claude-security-guidance.md": "# Security guidance for app\n\nRules.\n",
    "tests/unit/test_cli.py": "from app import __version__\nfrom app.cli import main\n",
    "tests/unit/test_flags.py": "from app import flags\n",
    "evals/_example/check.sh": "uv run python -m app --help\n",
    "src/app/__init__.py": "__version__ = '0.1.0'\n",
    "src/app/__main__.py": '"""Allow `python -m app`."""\n\nfrom .cli import main\n',
    "src/app/cli.py": 'PROG = "app"\n',
    "src/app/flags.py": '"""Flags for app."""\n',
}
FORBIDDEN = (
    "gh: Upgrade to GitHub Pro or make this repository public to enable this feature. (HTTP 403)"
)


@pytest.fixture
def project(tmp_path: Path) -> Path:
    for relative, text in PLACEHOLDER_FILES.items():
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
    return tmp_path


class FakeGitHub:
    """Records gh calls and answers the read-only ones."""

    def __init__(
        self, visibility: str = "PUBLIC", is_template: bool = False, rulesets_error: str = ""
    ) -> None:
        self.calls: list[list[str]] = []
        self.rulesets_error = rulesets_error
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
            if self.rulesets_error:
                raise subprocess.CalledProcessError(1, cmd, stderr=self.rulesets_error)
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
    renamed = [*(project / "tests/unit").glob("*.py"), project / "evals/_example/check.sh"]
    for path in [*renamed, *(project / "src").rglob("*.py")]:
        assert not word.search(path.read_text()), path
    assert not re.search(r'^(name = "app"|app = )', pyproject, re.M)


@pytest.mark.skipif(not (ROOT / "src/app").is_dir(), reason="this repo is already renamed")
def test_tpl_001_renamed_copy_passes_lint_and_template_tests(tmp_path: Path) -> None:
    """TPL-001: a renamed copy of the whole template has no placeholder imports left,
    passes ruff, and its own tests/template suite still passes."""
    tracked = subprocess.run(
        ["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.split("\0")
    for relative in filter(None, tracked):
        source, target = ROOT / relative, tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.is_symlink():
            target.symlink_to(source.readlink())
        elif source.is_file():
            shutil.copy2(source, target)

    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=tmp_path, check=True)
    bootstrap.rename(tmp_path, "budget-cli")

    imports = re.compile(r"^\s*(from|import) app\b", re.M)
    leftovers = [
        str(p.relative_to(tmp_path))
        for p in tmp_path.rglob("*.py")
        if ".specify" not in p.parts and imports.search(p.read_text())
    ]
    assert leftovers == []

    def check(*args: str) -> None:
        result = subprocess.run(
            [sys.executable, "-m", *args],
            cwd=tmp_path,
            capture_output=True,
            text=True,
            timeout=300,
        )
        assert result.returncode == 0, result.stdout[-3000:] + result.stderr[-3000:]

    check("ruff", "check", ".")
    check(
        "pytest",
        "tests/template",
        "-q",
        "-p",
        "no:cacheprovider",
        "-o",
        "addopts=",
        "--no-cov",
        "-k",
        "not renamed_copy",
    )


def test_tpl_001_rename_is_idempotent(project: Path) -> None:
    bootstrap.rename(project, "budget-cli")
    snapshot = {p: p.read_bytes() for p in project.rglob("*") if p.is_file()}
    assert bootstrap.rename(project, "budget-cli") == []
    assert {p: p.read_bytes() for p in project.rglob("*") if p.is_file()} == snapshot


def test_rename_keeps_the_readme_guide(project: Path) -> None:
    """The README's setup and Spec Kit guide stays; only the title changes."""
    bootstrap.rename(project, "budget-cli")
    readme = (project / "README.md").read_text()
    assert readme.startswith("# budget-cli\n")
    assert "## Part A: Set up\n\nSteps.\n" in readme


def test_rerun_after_rename_leaves_user_code_alone(project: Path) -> None:
    """Re-running (SETUP.md says to, after making a repo public) must not touch the
    word "app" in code written since the first run."""
    bootstrap.rename(project, "budget-cli")
    route = 'ROUTE = "/app/login"  # the web app\n'
    (project / "src/budget_cli/web.py").write_text(route)
    (project / "tests/unit/test_web.py").write_text(route)
    assert bootstrap.rename(project, "budget-cli") == []
    assert (project / "src/budget_cli/web.py").read_text() == route
    assert (project / "tests/unit/test_web.py").read_text() == route


def test_rename_reaches_nested_unit_tests(project: Path) -> None:
    nested = project / "tests/unit/sub/test_x.py"
    nested.parent.mkdir()
    nested.write_text('runpy.run_module("app")\n')
    bootstrap.rename(project, "budget-cli")
    assert nested.read_text() == 'runpy.run_module("budget_cli")\n'


def test_org_private_repo_skips_ruleset_too() -> None:
    message = "gh: Upgrade to GitHub Team or make this repository public. (HTTP 403)"
    gh = FakeGitHub(visibility="PRIVATE", rulesets_error=message)
    assert any(i.startswith("ruleset main: skipped") for i in bootstrap.apply_github(gh.repo, gh))


def test_dry_run_with_ruleset_skip_only_reads() -> None:
    gh = FakeGitHub(visibility="PRIVATE", rulesets_error=FORBIDDEN)
    bootstrap.apply_github(gh.repo, gh, dry_run=True)
    assert gh.writes() == []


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


def test_bootstrap_creates_the_sdlc_labels() -> None:
    """Spec 001: `intent`, `indicators` (weekly report), `drill` and `monitor` (alerts)."""
    gh = FakeGitHub()
    done = bootstrap.apply_github(gh.repo, gh)
    created = [c for c in gh.calls if c[:3] == ["gh", "label", "create"]]
    assert [c[3] for c in created] == ["ui-approved", "intent", "indicators", "drill", "monitor"]
    assert all("--force" in c and c[-2:] == ["--repo", "me/demo"] for c in created)
    labels = ("ui-approved", "intent", "indicators", "drill", "monitor")
    assert {f"label {name}" for name in labels} <= set(done)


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


def test_private_repo_on_free_plan_skips_ruleset() -> None:
    """GitHub Free has no rulesets on private repos: skip with a reason, keep going."""
    gh = FakeGitHub(visibility="PRIVATE", rulesets_error=FORBIDDEN)
    done = bootstrap.apply_github(gh.repo, gh)
    assert any(item.startswith("ruleset main: skipped") for item in done)
    assert not any("rulesets" in " ".join(c) and "-X" in c for c in gh.calls)
    assert "label ui-approved" in done
    assert "Dependabot alerts on" in done


def test_other_ruleset_errors_still_fail() -> None:
    gh = FakeGitHub(rulesets_error="gh: Not Found (HTTP 404)")
    with pytest.raises(subprocess.CalledProcessError):
        bootstrap.apply_github(gh.repo, gh)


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
    full = (root / "SETUP.md").read_text()
    text = full[full.index("\n## 1. ") :]  # the steps, after the contents and quick way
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
    assert "scripts/setup.sh" in full[: full.index("\n## 1. ")]
