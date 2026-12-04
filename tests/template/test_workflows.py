"""TPL-020, 023 (partial), 045, 050, 051: workflow structure and safety."""

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

WORKFLOWS = sorted((Path(__file__).resolve().parents[2] / ".github/workflows").glob("*.yml"))
SHA_PIN = re.compile(r"^[\w.-]+/[\w.-]+(/[\w./-]+)?@[0-9a-f]{40} # v\d")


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
    """TPL-045 [abuse]: no pull_request_target, no ${{ }} of PR text inside run:."""
    data = load(workflow)
    assert "pull_request_target" not in (data["on"] or {})
    risky = re.compile(r"\$\{\{\s*github\.event\.(pull_request\.(title|body|head\.ref)|comment)")
    for job in data["jobs"].values():
        for step in job.get("steps", []):
            assert not risky.search(step.get("run", "")), f"{workflow.name}: {step}"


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
