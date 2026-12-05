"""Shared fake-gh scenarios for the issue-to-intent tests (AC-008…012, AC-016, spec 001 US3).

The chain mirrors .github/workflows/issue-to-intent.yml:
from-issue (draft job) -> fill (no-AI drafter) -> collect -> publish (publish job).
"""

import base64
import os
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
NUMBER = 12
ACTOR = "maintainer"
AUTHOR = "octo-someone"
ISSUE_URL = f"https://github.com/me/demo/issues/{NUMBER}"
PR_URL = "https://github.com/me/demo/pull/30"
BRANCH = f"intent/issue-{NUMBER}"
PULLS = f"repos/{{owner}}/{{repo}}/pulls?state=open&head={{owner}}:{BRANCH}&per_page=100"


def scenario(
    title: str = "Faster builds",
    body: str = "Builds take 20 minutes. We want them under 5.",
    permission: str = "write",
    role: str | None = None,
    state: str = "open",
    is_pr: bool = False,
    pr_open: bool = False,
) -> list[dict[str, Any]]:
    issue: dict[str, Any] = {
        "number": NUMBER,
        "title": title,
        "body": body,
        "state": state,
        "html_url": ISSUE_URL,
        "user": {"login": AUTHOR},
    }
    if is_pr:
        issue["pull_request"] = {"url": "https://api.github.com/x"}
    ours = {"number": 30, "html_url": PR_URL, "head": {"repo": {"full_name": "me/demo"}},
            "base": {"repo": {"full_name": "me/demo"}}}  # fmt: skip
    return [
        {"match": ["api", f"repos/{{owner}}/{{repo}}/collaborators/{ACTOR}/permission"],
         "stdout": {"permission": permission, "role_name": role or permission}},
        {"match": ["api", f"repos/{{owner}}/{{repo}}/issues/{NUMBER}"], "stdout": issue},
        {"match": ["api", PULLS], "stdout": [ours] if pr_open else []},
        {"match": ["issue", "view"],
         "stdout": {"state": state.upper(), "title": title, "url": ISSUE_URL}},
        {"match": ["api", "repos/{owner}/{repo}/git/ref/heads/main"], "stdout": "abc123\n"},
        {"match": ["api", "-X", "POST", "repos/{owner}/{repo}/git/refs"], "stdout": {}},
        {"match": ["api", "-X", "PUT"], "stdout": {}},
        {"match": ["pr", "create"], "stdout": f"{PR_URL}\n"},
        {"match": ["issue", "comment"], "stdout": ""},
    ]  # fmt: skip


@dataclass
class Chain:
    tmp: Path
    work: Path  # the draft job's checkout (a git repository)
    steps: dict[str, subprocess.CompletedProcess[str]] = field(default_factory=dict)
    outputs: dict[str, str] = field(default_factory=dict)

    @property
    def out(self) -> Path:
        return self.tmp / "runner-temp" / "intent"

    @property
    def draft(self) -> Path:
        return self.tmp / "runner-temp" / "draft"

    def script(
        self, name: str, *args: str, cwd: Path | None = None
    ) -> subprocess.CompletedProcess[str]:
        output = self.tmp / f"output-{name}-{len(self.steps)}"
        output.touch()
        env = {k: v for k, v in os.environ.items() if not k.startswith("GITHUB_")}
        env["GITHUB_OUTPUT"] = str(output)
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / name), *args],
            cwd=cwd or self.work, env=env, capture_output=True, text=True, check=False, timeout=60,
        )  # fmt: skip
        for line in output.read_text().splitlines():
            key, _, value = line.partition("=")
            self.outputs[key] = value
        return result

    def from_issue(self) -> subprocess.CompletedProcess[str]:
        args = ["from-issue", "--number", str(NUMBER), "--actor", ACTOR, "--out", str(self.out)]
        self.steps["from-issue"] = result = self.script("issue_intent.py", *args, cwd=ROOT)
        return result

    def fill(self) -> subprocess.CompletedProcess[str]:
        args = ["fill", "--source", str(self.out / "issue.md"), "--slug", self.outputs["slug"],
                "--link", self.outputs["link"]]  # fmt: skip
        self.steps["fill"] = result = self.script("issue_intent.py", *args)
        return result

    def check(self) -> subprocess.CompletedProcess[str]:
        args = ["check", "--slug", self.outputs["slug"], "--link", self.outputs["link"],
                "--author", self.outputs["author"]]  # fmt: skip
        self.steps["check"] = result = self.script("issue_intent.py", *args)
        return result

    def collect(self) -> subprocess.CompletedProcess[str]:
        args = ["collect", "--out", str(self.draft)]
        self.steps["collect"] = result = self.script("issue_intent.py", *args)
        return result

    def publish(self) -> subprocess.CompletedProcess[str]:
        args = ["publish", "--from", str(self.draft), "--slug", self.outputs["slug"],
                "--branch", self.outputs["branch"], "--source-kind", "issue",
                "--source-ref", str(NUMBER), "--author", self.outputs["author"]]  # fmt: skip
        self.steps["publish"] = result = self.script("intent_pr.py", *args)
        return result

    def run(
        self, drafter: Callable[[Path], None] | None = None, draft_check: bool = False
    ) -> subprocess.CompletedProcess[str]:
        """The whole workflow; `drafter` stands in for Claude, writing into the checkout.

        `draft_check` runs the draft job's check step after the drafter. Off, it is a
        check that was bypassed or broken, so `publish` alone must hold the line.
        """
        last = self.from_issue()
        if last.returncode or self.outputs.get("skip") != "false":
            return last
        if drafter:
            drafter(self.work)
        if draft_check:
            last = self.check()
            if last.returncode:
                return last
        if not (self.work / "intents" / f"{self.outputs['slug']}.md").exists():
            last = self.fill()
            if last.returncode:
                return last
        last = self.collect()
        if last.returncode:
            return last
        return self.publish()


def chain(tmp: Path, git_repo: Callable[..., Path]) -> Chain:
    """A fresh drafter checkout under `tmp` (moved, so a test can build several)."""
    tmp.mkdir(parents=True, exist_ok=True)
    work = git_repo([{"date": "2026-11-01T10:00:00Z", "write": {"README.md": "# demo\n"}}])
    return Chain(tmp=tmp, work=work.rename(tmp / "work"))


def writes(calls: list[list[str]]) -> list[list[str]]:
    return [c for c in calls if c[0] == "api" and "-X" in c] + [
        c for c in calls if c[:2] in (["pr", "create"], ["pr", "merge"], ["pr", "edit"])
    ]


def written_files(calls: list[list[str]]) -> dict[str, str]:
    """{path: text} of every contents-API PUT."""
    files = {}
    for call in calls:
        if call[:3] == ["api", "-X", "PUT"]:
            raw = next(a for a in call if a.startswith("content=")).removeprefix("content=")
            files[call[3].removeprefix("repos/{owner}/{repo}/contents/")] = base64.b64decode(
                raw
            ).decode()
    return files


def option(call: list[str], name: str) -> str:
    return call[call.index(name) + 1]
