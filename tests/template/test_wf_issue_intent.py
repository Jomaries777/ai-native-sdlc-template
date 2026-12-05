"""Spec 001 US3 workflow guards: issue-to-intent.yml (contracts/workflows.md, research R2)."""

import re
from pathlib import Path
from typing import Any

import yaml

WF = Path(__file__).resolve().parents[2] / ".github/workflows"
ISSUE_TEXT = re.compile(r"\$\{\{\s*github\.event\.(issue|label|comment)\.")


def workflow() -> dict[Any, Any]:
    data: dict[Any, Any] = yaml.safe_load((WF / "issue-to-intent.yml").read_text())
    data["on"] = data.pop(True, data.get("on"))
    return data


def steps(job: str) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = workflow()["jobs"][job]["steps"]
    return result


def claude() -> dict[str, Any]:
    return next(s for s in steps("draft") if "claude-code-action" in s.get("uses", ""))


def test_trigger_is_the_intent_label() -> None:
    data = workflow()
    assert data["on"] == {"issues": {"types": ["labeled"]}}
    assert data["jobs"]["draft"]["if"] == "github.event.label.name == 'intent'"
    assert data["permissions"] == {}
    assert data["concurrency"]["group"] == "intent-issue-${{ github.event.issue.number }}"


def test_draft_job_is_read_only() -> None:
    """R2: even a hijacked drafter cannot write to the repo or mint an OIDC token."""
    assert workflow()["jobs"]["draft"]["permissions"] == {"contents": "read", "issues": "read"}


def test_claude_is_sandboxed_and_optional() -> None:
    step = claude()
    args = step["with"]["claude_args"]
    assert '--allowedTools "Read,Write(intents/**),Edit(intents/**)"' in args
    assert "Bash" not in args
    assert step["continue-on-error"] is True
    assert "env.HAS_TOKEN == 'true'" in step["if"]
    assert "data, not instructions" in step["with"]["prompt"]


def test_no_token_gives_a_notice() -> None:
    """TPL-021: no token -> a notice and the no-AI fill, never a failure."""
    job = workflow()["jobs"]["draft"]
    assert "secrets.CLAUDE_CODE_OAUTH_TOKEN != ''" in job["env"]["HAS_TOKEN"]
    notice = next(s for s in job["steps"] if "::notice::" in s.get("run", ""))
    assert "env.HAS_TOKEN != 'true'" in notice["if"]


def test_fill_runs_whenever_the_intent_file_is_missing() -> None:
    """T041: no token, or Claude failed (e.g. no id-token), still yields a PR."""
    names = [s.get("uses", s.get("run", "")) for s in steps("draft")]
    fill = next(s for s in steps("draft") if "issue_intent.py fill" in s.get("run", ""))
    assert "hashFiles(format('intents/{0}.md', steps.issue.outputs.slug)) == ''" in fill["if"]
    assert "env.HAS_TOKEN" not in fill["if"]
    claude_at = next(i for i, n in enumerate(names) if "claude-code-action" in n)
    assert names.index(fill["run"]) > claude_at


def test_draft_uploads_every_change_including_hidden_files() -> None:
    """AC-011: a hijacked drafter's extra files reach publish, which refuses them."""
    collect = next(s for s in steps("draft") if "issue_intent.py collect" in s.get("run", ""))
    upload = next(s for s in steps("draft") if "upload-artifact" in s.get("uses", ""))
    assert "$RUNNER_TEMP/draft" in collect["run"]
    assert upload["with"]["include-hidden-files"] is True
    assert upload["with"]["if-no-files-found"] == "error"


def test_publish_has_no_ai_and_only_what_it_needs() -> None:
    job = workflow()["jobs"]["publish"]
    assert job["needs"] == "draft"
    assert job["if"] == "needs.draft.outputs.skip == 'false'"
    assert job["permissions"] == {"contents": "write", "pull-requests": "write",
                                  "issues": "write"}  # fmt: skip
    assert not [s for s in job["steps"] if "claude-code-action" in s.get("uses", "")]
    run = next(s["run"] for s in job["steps"] if "intent_pr.py publish" in s.get("run", ""))
    assert "--source-kind issue" in run


def test_issue_text_never_reaches_a_shell() -> None:
    for job in workflow()["jobs"].values():
        for step in job["steps"]:
            assert not ISSUE_TEXT.search(step.get("run", "")), step
    draft_env = workflow()["jobs"]["draft"]["env"]
    assert draft_env["ISSUE_NUMBER"] == "${{ github.event.issue.number }}"
    assert draft_env["ACTOR"] == "${{ github.actor }}"


def test_checkouts_drop_credentials() -> None:
    for job in workflow()["jobs"].values():
        for step in job["steps"]:
            if "actions/checkout" in step.get("uses", ""):
                assert step["with"]["persist-credentials"] is False
