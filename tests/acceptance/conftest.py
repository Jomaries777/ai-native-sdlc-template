"""Fixtures for driving scripts/ from outside (specs/001-playbook-gaps/contracts/fake-gh.md).

- `fake_gh(rules)`: puts tests/acceptance/fakes/gh first on PATH with these
  rules; returns the call-log path.
- `gh_calls(log)`: the argv of every logged gh call, in order.
- `git_repo(history)`: a temporary git repository built from dated steps.
"""

import json
import os
import subprocess
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Any

import pytest

FAKES = Path(__file__).resolve().parent / "fakes"

Rule = Mapping[str, Any]
Step = Mapping[str, Any]


@pytest.fixture
def fake_gh(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Callable[[Iterable[Rule]], Path]:
    def install(rules: Iterable[Rule]) -> Path:
        scenario = tmp_path / "gh-scenario.json"
        log = tmp_path / "gh-calls.jsonl"
        scenario.write_text(json.dumps(list(rules)))
        log.touch()
        monkeypatch.setenv("FAKE_GH_SCENARIO", str(scenario))
        monkeypatch.setenv("FAKE_GH_LOG", str(log))
        monkeypatch.setenv("PATH", f"{FAKES}{os.pathsep}{os.environ.get('PATH', '')}")
        return log

    return install


@pytest.fixture
def gh_calls() -> Callable[[Path], list[list[str]]]:
    def read(log: Path) -> list[list[str]]:
        lines = log.read_text().splitlines()
        return [json.loads(line)["argv"] for line in lines if line.strip()]

    return read


def _git(repo: Path, *args: str, date: str | None = None) -> None:
    env = {**os.environ}
    if date:
        env |= {"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date}
    subprocess.run(["git", *args], cwd=repo, env=env, check=True, capture_output=True)


@pytest.fixture
def git_repo(tmp_path: Path) -> Callable[[Iterable[Step]], Path]:
    """Build a repo from steps: {"date", "message", "write": {path: text}, "mv": [[a, b]]}.

    Steps run in order; each becomes one commit dated `date` (ISO 8601).
    """

    def build(history: Iterable[Step]) -> Path:
        repo = tmp_path / "repo"
        repo.mkdir()
        _git(repo, "init", "-q", "-b", "main")
        _git(repo, "config", "user.name", "Test")
        _git(repo, "config", "user.email", "test@example.invalid")
        _git(repo, "config", "commit.gpgsign", "false")
        for step in history:
            for path, text in step.get("write", {}).items():
                target = repo / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text)
                _git(repo, "add", path)
            for src, dst in step.get("mv", []):
                (repo / dst).parent.mkdir(parents=True, exist_ok=True)
                _git(repo, "mv", src, dst)
            _git(
                repo,
                "commit",
                "-q",
                "--allow-empty",
                "-m",
                step.get("message", "step"),
                date=step["date"],
            )
        return repo

    return build
