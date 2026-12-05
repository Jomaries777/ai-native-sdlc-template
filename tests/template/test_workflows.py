"""TPL-020, 023 (partial), 045, 050, 051: workflow structure and safety."""

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

WORKFLOWS = sorted((Path(__file__).resolve().parents[2] / ".github/workflows").glob("*.yml"))
SHA_PIN = re.compile(r"^[\w.-]+/[\w.-]+(/[\w./-]+)?@[0-9a-f]{40} # v\d")
# Text any account can write: never expand it inside run: (TPL-045, spec 001 R12).
RISKY = re.compile(
    r"\$\{\{\s*github\.event\."
    r"(pull_request\.(title|body|head\.ref)|issue\.(title|body)|label\.name|comment)"
)


def load(path: Path) -> dict[Any, Any]:
    data: dict[Any, Any] = yaml.safe_load(path.read_text())
    # PyYAML reads the `on:` key as boolean True.
    data["on"] = data.pop(True, data.get("on"))
    return data


def test_tpl_020_ci_job_graph(root: Path) -> None:
    ci = load(root / ".github/workflows/ci.yml")
    jobs = ci["jobs"]
    assert "needs" not in jobs["lint"]
    assert jobs["unit"]["needs"] == "lint"
    assert jobs["security"]["needs"] == "lint"
    assert jobs["acceptance"]["needs"] == "unit"
    assert ci["permissions"] == {"contents": "read"}
    assert ci["concurrency"]["cancel-in-progress"] is True
    for name in ("lint", "unit", "acceptance", "security"):
        runs = [step.get("run", "") for step in jobs[name]["steps"]]
        assert f"make {name}" in runs, name
        uv = next(s for s in jobs[name]["steps"] if "setup-uv" in s.get("uses", ""))
        assert uv["with"]["enable-cache"] is True


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda p: p.name)
def test_tpl_023_actions_pinned_to_sha(workflow: Path) -> None:
    for line in workflow.read_text().splitlines():
        if "uses:" in line:
            ref = line.split("uses:", 1)[1].strip()
            assert SHA_PIN.match(ref), f"{workflow.name}: {ref}"


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda p: p.name)
def test_tpl_045_no_fork_code_with_secrets(workflow: Path) -> None:
    """TPL-045 [abuse]: no pull_request_target, no ${{ }} of PR or issue text inside run:.

    Issue title/body and label names come from any account on a public repo
    (spec 001, research R12); they reach scripts through env or the API only.
    """
    data = load(workflow)
    assert "pull_request_target" not in (data["on"] or {})
    for job in data["jobs"].values():
        for step in job.get("steps", []):
            assert not RISKY.search(step.get("run", "")), f"{workflow.name}: {step}"


@pytest.mark.parametrize(
    "run",
    [
        'echo "${{ github.event.issue.title }}"',
        "echo ${{github.event.issue.body}}",
        "gh label list | grep ${{ github.event.label.name }}",
        'echo "${{ github.event.pull_request.title }}"',
    ],
)
def test_tpl_045_pattern_catches_issue_and_label_text(run: str) -> None:
    """The widened TPL-045 pattern really matches issue and label text (spec 001, R12)."""
    assert RISKY.search(run)


def test_tpl_045_pattern_allows_safe_fields() -> None:
    for run in ("echo ${{ github.event.issue.number }}", "echo ${{ github.event.action }}"):
        assert not RISKY.search(run), run


@pytest.mark.parametrize("name", ["ci.yml", "ui-review.yml"])
def test_ready_for_review_runs_required_checks(root: Path, name: str) -> None:
    """Draft intent PRs opened by GITHUB_TOKEN get CI once a human marks them ready (R1)."""
    types = load(root / ".github/workflows" / name)["on"]["pull_request"]["types"]
    assert {"opened", "synchronize", "reopened", "ready_for_review"} <= set(types)


def test_tpl_045_screenshot_push_is_same_repo_only(root: Path) -> None:
    ci = load(root / ".github/workflows/ci.yml")
    post = next(
        s for s in ci["jobs"]["acceptance"]["steps"] if s.get("name", "").startswith("Post")
    )
    assert "head.repo.full_name == github.repository" in post["if"]


def test_tpl_050_ui_review_gate(root: Path) -> None:
    ui = load(root / ".github/workflows/ui-review.yml")
    assert {"opened", "synchronize", "labeled", "unlabeled"} <= set(
        ui["on"]["pull_request"]["types"]
    )
    text = (root / ".github/workflows/ui-review.yml").read_text()
    assert "--remove-label ui-approved" in text
    assert "'ui-approved'" in text


def test_tpl_051_acceptance_uploads_screenshots(root: Path) -> None:
    ci = load(root / ".github/workflows/ci.yml")
    steps = ci["jobs"]["acceptance"]["steps"]
    upload = next(s for s in steps if "upload-artifact" in s.get("uses", ""))
    assert upload["with"]["retention-days"] == 7
    assert "hashFiles('screenshots/*.png')" in upload["if"]
    assert any("playwright install --with-deps chromium" in s.get("run", "") for s in steps)


def test_tpl_021_claude_review_skips_without_token(root: Path) -> None:
    """TPL-021: no token (or a fork PR) -> a notice, not a failure."""
    review = load(root / ".github/workflows/claude-review.yml")
    job = review["jobs"]["review"]
    assert job["if"] == "github.event.pull_request.draft == false"
    assert "secrets.CLAUDE_CODE_OAUTH_TOKEN != ''" in job["env"]["HAS_TOKEN"]
    notice, *rest = job["steps"]
    assert notice["if"] == "env.HAS_TOKEN != 'true'"
    assert all(step["if"] == "env.HAS_TOKEN == 'true'" for step in rest)


def test_tpl_045_claude_review_never_runs_on_forks(root: Path) -> None:
    """TPL-045 [abuse]: the action itself refuses fork PRs and may only comment."""
    review = load(root / ".github/workflows/claude-review.yml")
    action = next(
        s for s in review["jobs"]["review"]["steps"] if "claude-code-action" in s.get("uses", "")
    )
    assert action["with"]["allow_fork_prs"] == "false"
    assert "Bash(gh pr comment:*)" in action["with"]["claude_args"]
    assert "git push" not in action["with"]["claude_args"]


def test_release_runs_only_on_tags_and_tests_first(root: Path) -> None:
    release = load(root / ".github/workflows/release.yml")
    assert release["on"] == {"push": {"tags": ["v*"]}}
    runs = [s.get("run", "") for s in release["jobs"]["build"]["steps"]]
    assert runs.index("uv sync --all-groups && make test") < runs.index("uv build")


@pytest.mark.parametrize("name", ["evals.yml", "ci-triage.yml", "intent-to-spec.yml"])
def test_claude_token_workflows_skip_without_token(root: Path, name: str) -> None:
    """TPL-021: every Claude-token workflow skips with a notice when the secret is absent."""
    job = next(iter(load(root / ".github/workflows" / name)["jobs"].values()))
    assert "secrets.CLAUDE_CODE_OAUTH_TOKEN != ''" in job["env"]["HAS_TOKEN"]
    notice, *rest = job["steps"]
    assert notice["if"] == "env.HAS_TOKEN != 'true'"
    assert all("env.HAS_TOKEN == 'true'" in step["if"] for step in rest)


def test_evals_triggers(root: Path) -> None:
    evals = load(root / ".github/workflows/evals.yml")
    assert evals["on"]["schedule"] == [{"cron": "0 1 * * 1"}]
    assert set(evals["on"]["pull_request"]["paths"]) == {"CLAUDE.md", ".claude/**", "evals/**"}


def test_tpl_025_monitor_daily_with_least_privilege(root: Path) -> None:
    monitor = load(root / ".github/workflows/monitor.yml")
    assert monitor["on"]["schedule"] == [{"cron": "0 1 * * *"}]
    assert set(monitor["permissions"]) == {
        "contents",
        "pull-requests",
        "issues",
        "actions",
        "id-token",
    }
    steps = monitor["jobs"]["detect"]["steps"]
    assert any(s.get("id") == "detect" and "scripts/detect.py" in s["run"] for s in steps)
