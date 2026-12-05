"""TPL-010, 011, 012, 013, 015, 051: guardrail files exist and are wired up."""

import json
import re
from pathlib import Path

import pytest
import yaml


def test_tpl_010_make_targets(root: Path) -> None:
    makefile = (root / "Makefile").read_text()
    for target in ("lint", "unit", "acceptance", "security", "test", "fmt"):
        assert re.search(rf"^{target}:", makefile, re.MULTILINE), target
    recipe_lines = [line for line in makefile.splitlines() if line.startswith((" ", "\t"))]
    assert recipe_lines
    assert all(line.startswith("\t") for line in recipe_lines), "recipes must use tabs"
    assert "--cov-fail-under=80" in makefile


def test_tpl_011_claude_md_is_short_with_sections(root: Path) -> None:
    text = (root / "CLAUDE.md").read_text()
    assert len(text.splitlines()) <= 60
    for section in ("## Commands", "## Workflow", "## Conventions", "## Known pitfalls"):
        assert section in text


def test_tpl_012_pre_commit_hooks(root: Path) -> None:
    config = yaml.safe_load((root / ".pre-commit-config.yaml").read_text())
    hook_ids = {hook["id"] for repo in config["repos"] for hook in repo["hooks"]}
    assert {"ruff-check", "ruff-format", "gitleaks", "plan-sync"} <= hook_ids


def test_tpl_013_claude_settings(root: Path) -> None:
    settings = json.loads((root / ".claude/settings.json").read_text())
    assert {"Read(./.env)", "Read(./.env.*)"} <= set(settings["permissions"]["deny"])
    pre = settings["hooks"]["PreToolUse"][0]
    assert {"Bash", "Edit", "Write"} <= set(pre["matcher"].split("|"))
    assert "guard.py" in pre["hooks"][0]["command"]
    post = settings["hooks"]["PostToolUse"][0]
    assert "ruff format" in post["hooks"][0]["command"]
    assert settings["enabledPlugins"]["security-guidance@claude-plugins-official"] is True


@pytest.mark.parametrize("skill", ["write-intent", "spec-policy"])
def test_tpl_015_shared_skills(root: Path, skill: str) -> None:
    shared = root / ".agents/skills" / skill / "SKILL.md"
    linked = root / ".claude/skills" / skill
    assert shared.is_file()
    assert linked.is_symlink(), f"{linked} should link to the shared skill"
    assert (linked / "SKILL.md").resolve() == shared.resolve()
    assert shared.read_text().startswith(f"---\nname: {skill}\n")


def test_guard_hook_skips_when_guard_file_is_missing(root: Path) -> None:
    """An older checkout without guard.py must not block every tool call."""
    settings = json.loads((root / ".claude/settings.json").read_text())
    command = settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
    assert '[ -f "$g" ] || exit 0' in command


def test_tpl_024_review_rules(root: Path) -> None:
    text = (root / "REVIEW.md").read_text()
    for heading in ("## Passes", "## Severity", "## Limits"):
        assert heading in text
    assert "At most 3 nits" in text


def test_security_guidance_present(root: Path) -> None:
    text = (root / ".claude/claude-security-guidance.md").read_text()
    for heading in ("## Threat model", "## Rules", "## Escalate"):
        assert heading in text


def test_tpl_051_playwright_mcp_pinned(root: Path) -> None:
    server = json.loads((root / ".mcp.json").read_text())["mcpServers"]["playwright"]
    assert any(re.fullmatch(r"@playwright/mcp@\d+\.\d+\.\d+", arg) for arg in server["args"])


def test_screenshots_are_not_committed(root: Path) -> None:
    assert "screenshots/" in (root / ".gitignore").read_text().splitlines()


def test_no_opensdlc_dependency(root: Path) -> None:
    """Spec 001 FR-014: the playbook gaps are closed with our own code, not OpenSDLC."""
    config = [
        root / "pyproject.toml",
        root / "uv.lock",
        root / ".mcp.json",
        root / ".claude/settings.json",
        *sorted((root / ".github/workflows").glob("*.yml")),
    ]
    for path in config:
        if path.exists():
            assert "opensdlc" not in path.read_text().lower(), path.name
    assert not (root / "changes").exists(), "OpenSDLC's changes/ layout is out of scope"
