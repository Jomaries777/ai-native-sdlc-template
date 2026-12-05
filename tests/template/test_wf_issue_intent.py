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
    assert "Write(intents/**),Edit(intents/**)" in args  # Read scoping: see below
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


def test_claude_reads_only_what_it_needs() -> None:
    """Review H1/M3: no reading the runner (e.g. /proc/self/environ), no project hooks or MCP."""
    args = claude()["with"]["claude_args"]
    tools = re.search(r'--allowedTools "([^"]+)"', args)
    assert tools
    allowed = tools.group(1).split(",")
    assert "Read" not in allowed  # Read is scoped, never bare
    assert {t for t in allowed if t.startswith("Read(")} == {
        "Read(intents/**)",
        "Read(.claude/skills/write-intent/**)",
        "Read(/${{ runner.temp }}/intent/**)",
    }
    assert "--setting-sources user" in args
    assert "--strict-mcp-config" in args


def test_claude_step_has_its_own_timeout() -> None:
    """Review M2: a stuck Claude step must leave time for the fill fallback."""
    assert claude()["timeout-minutes"] <= 5
    assert workflow()["jobs"]["draft"]["timeout-minutes"] >= claude()["timeout-minutes"] + 5


def test_gh_token_only_where_gh_runs() -> None:
    """Review H1: the Claude step's environment carries no GH_TOKEN."""
    job = workflow()["jobs"]["draft"]
    assert "GH_TOKEN" not in job["env"]
    issue = next(s for s in job["steps"] if s.get("id") == "issue")
    assert issue["env"]["GH_TOKEN"] == "${{ github.token }}"  # noqa: S105 (an expression, not a secret)


def test_check_runs_between_claude_and_fill() -> None:
    """Review M1: a draft publish would refuse is discarded, so the fill still runs."""
    draft = steps("draft")
    names = [s.get("uses", s.get("run", "")) for s in draft]
    check = next(s for s in draft if "issue_intent.py check" in s.get("run", ""))
    fill = next(s for s in draft if "issue_intent.py fill" in s.get("run", ""))
    claude_at = next(i for i, n in enumerate(names) if "claude-code-action" in n)
    assert claude_at < names.index(check["run"]) < names.index(fill["run"])
    assert check["if"] == "steps.issue.outputs.skip == 'false'"


def test_claude_tool_list_is_exactly_this() -> None:
    """Re-check: no extra tool (WebFetch, Glob(//**), Bash…) may slip into the list."""
    tools = re.search(r'--allowedTools "([^"]+)"', claude()["with"]["claude_args"])
    assert tools
    assert sorted(tools.group(1).split(",")) == sorted(
        [
            "Read(intents/**)",
            "Read(.claude/skills/write-intent/**)",
            "Read(/${{ runner.temp }}/intent/**)",
            "Write(intents/**)",
            "Edit(intents/**)",
        ]
    )
