"""TPL-021, 022, 023, 024, 043, 045, 052, 053: release, rollback, deploy tools."""

import json
import re
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
import yaml

from tests.conftest import ROOT, load_script

WORKFLOWS = ROOT / ".github/workflows"
deploy_mcp = load_script("tools/deploy_mcp.py")
smoke = load_script("scripts/smoke.py")
bootstrap = load_script("scripts/bootstrap.py")
run_evals = load_script("scripts/run_evals.py")


def load(name: str) -> dict[Any, Any]:
    data: dict[Any, Any] = yaml.safe_load((WORKFLOWS / name).read_text())
    data["on"] = data.pop(True, data.get("on"))
    return data


def steps(workflow: dict[Any, Any], job: str) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = workflow["jobs"][job]["steps"]
    return result


# --- TPL-022: release ---------------------------------------------------------------


def test_tpl_022_release_window_is_checked_first() -> None:
    first = steps(load("release.yml"), "build")[0]
    assert "Sunday" in first["name"]
    assert "TZ=Asia/Manila" in first["run"]


@pytest.mark.parametrize(
    ("day", "hour", "allowed"), [("6", "10", True), ("7", "11", True), ("7", "12", False)]
)
def test_tpl_022_window_script(tmp_path: Path, day: str, hour: str, allowed: bool) -> None:
    """Run the real window step with a fake `date`."""
    fake = tmp_path / "date"
    fake.write_text(f'#!/bin/sh\ncase "$1" in +%u) echo {day};; +%H) echo {hour};; esac\n')
    fake.chmod(0o755)
    script = steps(load("release.yml"), "build")[0]["run"]
    result = subprocess.run(
        ["bash", "-c", script], env={"PATH": f"{tmp_path}:/usr/bin:/bin"}, check=False
    )
    assert (result.returncode == 0) is allowed


def test_tpl_022_build_once_deploy_gated() -> None:
    release = load("release.yml")
    build_runs = [s.get("run", "") for s in steps(release, "build")]
    assert build_runs.index("uv sync --all-groups && make test") < build_runs.index("uv build")
    assert any("smoke.py --wheel" in r for r in build_runs)
    assert any("upload-artifact" in s.get("uses", "") for s in steps(release, "build"))

    deploy = release["jobs"]["deploy"]
    assert deploy["if"] == "vars.DEPLOY_ENABLED == 'true'"
    assert deploy["environment"] == "production"
    deploy_steps = steps(release, "deploy")
    assert any("download-artifact" in s.get("uses", "") for s in deploy_steps)
    assert not any("uv build" in s.get("run", "") for s in deploy_steps), "build only once"
    rollback = deploy_steps[-1]
    assert rollback["if"] == "failure()"
    assert "gh workflow run rollback.yml" in rollback["run"]


# --- TPL-043, TPL-053: rollback and staging -------------------------------------------


@pytest.mark.parametrize("name", ["rollback.yml", "deploy-staging.yml"])
def test_tpl_053_deploys_are_inert_until_enabled(name: str) -> None:
    job = next(iter(load(name)["jobs"].values()))
    assert job["if"] == "vars.DEPLOY_ENABLED == 'true'"


@pytest.mark.parametrize("name", ["rollback.yml", "deploy-staging.yml"])
@pytest.mark.parametrize(
    ("tag", "ok"),
    [
        ("v1.2.3", True),
        ("v0.4.0-rc1", True),
        ("v1; rm -rf /", False),
        ("v1.2.3 && curl evil", False),
        ("$(id)", False),
        ("1.2.3", False),
    ],
)
def test_tpl_043_tag_is_validated_before_use(name: str, tag: str, ok: bool) -> None:
    """TPL-043 [abuse]: the tag arrives via env and the first step rejects anything odd."""
    workflow = load(name)
    job = next(iter(workflow["jobs"].values()))
    assert job["env"]["TAG"] == "${{ inputs.tag }}"
    first = job["steps"][0]
    assert first["name"] == "Validate the tag"
    result = subprocess.run(["bash", "-c", first["run"]], env={"TAG": tag}, check=False)
    assert (result.returncode == 0) is ok


def test_rollback_target_is_a_fixed_choice() -> None:
    target = load("rollback.yml")["on"]["workflow_dispatch"]["inputs"]["target"]
    assert target["type"] == "choice"
    assert set(target["options"]) == {"production", "staging"}


@pytest.mark.parametrize("path", sorted(WORKFLOWS.glob("*.yml")), ids=lambda p: p.name)
def test_tpl_043_no_inputs_inside_run(path: Path) -> None:
    """TPL-043 [abuse]: workflow inputs never get pasted into shell scripts."""
    for line in path.read_text().splitlines():
        if "${{ inputs." in line:
            assert not line.strip().startswith(("run:", "-")), line
    data = yaml.safe_load(path.read_text())
    for job in data["jobs"].values():
        for step in job.get("steps", []):
            assert "${{ inputs." not in step.get("run", ""), f"{path.name}: {step}"


# --- TPL-021, TPL-045: Claude jobs ------------------------------------------------------


def test_tpl_045_ci_triage_only_for_this_repos_failures() -> None:
    job = load("ci-triage.yml")["jobs"]["triage"]
    assert "workflow_run.conclusion == 'failure'" in job["if"]
    assert "head_repository.full_name == github.repository" in job["if"]
    assert "${{" not in steps(load("ci-triage.yml"), "triage")[1]["run"]


def test_tpl_021_monitor_runbook_needs_token_and_three_sigma() -> None:
    monitor_steps = steps(load("monitor.yml"), "detect")
    claude = next(s for s in monitor_steps if "claude-code-action" in s.get("uses", ""))
    assert claude["if"] == "steps.detect.outputs.level == '3' && env.HAS_TOKEN == 'true'"
    assert "runbooks/${{ steps.detect.outputs.runbook }}.md" in claude["with"]["prompt"]


def test_tpl_024_runbooks_match_bands() -> None:
    bands = yaml.safe_load((ROOT / "bands.yaml").read_text())["bands"]
    for band in bands:
        if band["action"] == "runbook":
            assert (ROOT / "runbooks" / f"{band['runbook']}.md").is_file()
    assert (ROOT / "runbooks/rollback-last-release.md").is_file()


@pytest.mark.parametrize(
    "path", ["REVIEW.md", ".github/CODEOWNERS", "LESSONS.md", "NEXT.md", "bands.yaml"]
)
def test_tpl_024_files_exist(path: str) -> None:
    assert (ROOT / path).is_file()


# --- TPL-023: pipeline dependencies -----------------------------------------------------


def test_tpl_023_dependabot_on_fridays() -> None:
    config = yaml.safe_load((ROOT / ".github/dependabot.yml").read_text())
    ecosystems = {u["package-ecosystem"]: u["schedule"] for u in config["updates"]}
    assert set(ecosystems) == {"uv", "github-actions"}
    assert all(s == {"interval": "weekly", "day": "friday"} for s in ecosystems.values())


def test_codeowners_covers_pipeline() -> None:
    text = (ROOT / ".github/CODEOWNERS").read_text()
    assert re.search(r"^/\.github/\s+@\S+", text, re.M)


def test_bootstrap_sets_codeowners(tmp_path: Path) -> None:
    (tmp_path / ".github").mkdir()
    shutil_src = (ROOT / ".github/CODEOWNERS").read_text()
    (tmp_path / ".github/CODEOWNERS").write_text(shutil_src)
    assert bootstrap.set_codeowners(tmp_path, "someone-else") is True
    text = (tmp_path / ".github/CODEOWNERS").read_text()
    assert "/.github/ @someone-else" in text
    assert bootstrap.set_codeowners(tmp_path, "someone-else") is False
    with pytest.raises(ValueError, match="owner"):
        bootstrap.set_codeowners(tmp_path, "bad owner; rm")


# --- TPL-052: deploy tools ----------------------------------------------------------------


class FakeGh:
    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def __call__(self, args: Sequence[str]) -> str:
        self.calls.append(list(args))
        return ""


def test_tpl_052_only_three_tools_and_no_production_deploy() -> None:
    text = (ROOT / "tools/deploy_mcp.py").read_text()
    names = re.findall(r'@server\.tool\(name="([a-z_]+)"', text)
    assert names == ["status", "deploy_staging", "rollback_production"]
    assert "def deploy_production" not in text


@pytest.mark.parametrize("tag", ["v1; rm -rf /", "main", "v1.2", "-f target=production"])
def test_tpl_052_bad_tags_never_reach_gh(tag: str) -> None:
    gh = FakeGh()
    assert deploy_mcp.deploy_staging(tag, gh).startswith("invalid tag")
    assert deploy_mcp.rollback_production(tag, gh).startswith("invalid tag")
    assert gh.calls == []


def test_tpl_052_tools_start_the_right_workflows() -> None:
    gh = FakeGh()
    assert "Started" in deploy_mcp.deploy_staging("v0.4.0-rc1", gh)
    assert "Started" in deploy_mcp.rollback_production("v0.3.1", gh)
    assert gh.calls == [
        ["workflow", "run", "deploy-staging.yml", "-f", "tag=v0.4.0-rc1"],
        ["workflow", "run", "rollback.yml", "-f", "tag=v0.3.1", "-f", "target=production"],
    ]


def test_tpl_052_status() -> None:
    gh = FakeGh()
    assert deploy_mcp.status("prod", gh) == "env must be staging or production"
    deploy_mcp.status("production", gh)
    assert [c[3] for c in gh.calls] == ["release.yml", "rollback.yml"]


def test_tpl_052_permissions_and_registration() -> None:
    settings = json.loads((ROOT / ".claude/settings.json").read_text())["permissions"]
    assert settings["allow"] == ["mcp__deploy__status", "mcp__deploy__deploy_staging"]
    assert settings["ask"] == ["mcp__deploy__rollback_production"]
    server = json.loads((ROOT / ".mcp.json").read_text())["mcpServers"]["deploy"]
    assert server["args"][-1] == "tools/deploy_mcp.py"


# --- Smoke test, deploy hook, evals ---------------------------------------------------------


def test_smoke_url_retries_until_healthy() -> None:
    answers = iter([OSError("refused"), 503, 200])

    def opener(url: str, timeout: float) -> int:
        assert url == "https://example.org/health"
        answer = next(answers)
        if isinstance(answer, Exception):
            raise answer
        return answer

    assert smoke.check_url("https://example.org/", attempts=3, delay=0, opener=opener)


def test_smoke_url_gives_up() -> None:
    assert not smoke.check_url("https://x.test", attempts=2, delay=0, opener=lambda u, t: 500)


@pytest.mark.parametrize("url", ["file:///etc/passwd", "ftp://x", "example.org"])
def test_smoke_rejects_non_http_urls(url: str) -> None:
    with pytest.raises(ValueError, match="http"):
        smoke.check_url(url, attempts=1, delay=0, opener=lambda u, t: 200)


def test_smoke_finds_console_script(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text('[project.scripts]\ndemo = "demo.cli:main"\n')
    assert smoke.console_script(tmp_path) == "demo"


def test_smoke_main_reports_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(smoke, "check_url", lambda url: False)
    assert smoke.main(["--url", "https://x.test"]) == 1
    monkeypatch.setattr(smoke, "check_wheel", lambda wheel, script: True)
    assert smoke.main(["--wheel", "dist/x.whl"]) == 0


@pytest.mark.parametrize(("target", "code"), [("production", 1), ("staging", 1), ("prod", 2)])
def test_deploy_hook_refuses_until_configured(tmp_path: Path, target: str, code: int) -> None:
    result = subprocess.run(
        [str(ROOT / "scripts/deploy.sh"), target, str(tmp_path)], capture_output=True, check=False
    )
    assert result.returncode == code


def test_security_evals_are_picked_up() -> None:
    names = [p.name for p in run_evals.find_evals(ROOT / "evals")]
    assert names == [
        "sec-001-sql-injection",
        "sec-002-secret-in-code",
        "sec-003-path-traversal",
        "sec-004-unsafe-load",
    ]
    for name in names:
        assert (ROOT / "evals" / name / "hidden_test.py").is_file()


def test_deploy_tools_always_use_claudes_bot(monkeypatch: pytest.MonkeyPatch) -> None:
    """Claude Code calls these tools, so a stray AGENT_BOT in the shell never wins."""
    seen: dict[str, str] = {}

    def fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        seen.update(kwargs["env"])
        return subprocess.CompletedProcess(cmd, 0, stdout="ghs_x\n")

    monkeypatch.setenv("AGENT_BOT", "junie")
    monkeypatch.setenv("AGENT_CONFIG", "/elsewhere.json")
    monkeypatch.setattr(deploy_mcp.subprocess, "run", fake_run)
    assert deploy_mcp.agent_token() == "ghs_x"
    assert seen["AGENT_BOT"] == "claude"
    assert "AGENT_CONFIG" not in seen
