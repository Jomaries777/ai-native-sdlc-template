"""TPL-030, TPL-031, TPL-032: rules for every agent, the verifier, the token helper."""

import json
import re
import time
from collections.abc import Sequence
from pathlib import Path

import pytest

from tests.conftest import ROOT, load_script

agent_token = load_script("scripts/agent_token.py")
run_evals = load_script("scripts/run_evals.py")


@pytest.mark.parametrize("path", [".agent/rules/project.md", "AGENTS.md"])
def test_tpl_030_other_agents_follow_the_same_rules(path: str) -> None:
    text = (ROOT / path).read_text()
    for reference in ("CLAUDE.md", "claude-security-guidance.md", "spec-policy"):
        assert reference in text, f"{path} should point at {reference}"
    assert "agent_token.py" in text
    assert "Never push to main" in text


def test_tpl_031_verifier_cannot_edit() -> None:
    text = (ROOT / ".claude/agents/verifier.md").read_text()
    front = text.split("---")[1]
    tools = re.search(r"^tools:\s*(.+)$", front, re.M)
    assert tools
    assert [t.strip() for t in tools.group(1).split(",")] == ["Read", "Grep", "Glob", "Bash"]
    assert "Never edit files" in text


def test_python_style_skill_is_shared() -> None:
    linked = ROOT / ".claude/skills/python-style"
    assert linked.is_symlink()
    assert (linked / "SKILL.md").read_text().startswith("---\nname: python-style\n")


# --- TPL-032: token helper ------------------------------------------------------


def test_tpl_032_no_secrets_in_the_helper() -> None:
    text = (ROOT / "scripts/agent_token.py").read_text()
    assert not re.search(r"gh[pousr]_[A-Za-z0-9]{20,}|BEGIN [A-Z ]*PRIVATE KEY", text)


def test_tpl_032_config_path_follows_project_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("AGENT_CONFIG", raising=False)
    monkeypatch.delenv("AGENT_BOT", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "budget-cli"\n')
    assert agent_token.config_path(tmp_path) == Path("~/.config/budget-cli/agent.json").expanduser()
    assert agent_token.cache_path(tmp_path).name == "budget-cli-agent-token.json"
    monkeypatch.setenv("AGENT_CONFIG", str(tmp_path / "custom.json"))
    assert agent_token.config_path(tmp_path) == tmp_path / "custom.json"


@pytest.fixture
def agent_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A project named budget-cli and an empty home folder."""
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("AGENT_CONFIG", raising=False)
    monkeypatch.delenv("AGENT_BOT", raising=False)
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "budget-cli"\n')
    folder = tmp_path / "home/.config/budget-cli"
    folder.mkdir(parents=True)
    (folder / "agent.json").write_text("{}")
    return tmp_path


def test_agent_picks_its_own_bot(agent_home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """AGENT_BOT=claude uses agent-claude.json, with a token cache of its own."""
    folder = agent_home / "home/.config/budget-cli"
    (folder / "agent-claude.json").write_text("{}")
    monkeypatch.setenv("AGENT_BOT", "claude")
    config = agent_token.config_path(agent_home)
    assert config == folder / "agent-claude.json"
    assert agent_token.cache_path(agent_home, config).name == "budget-cli-agent-claude-token.json"


def test_agent_without_its_own_bot_uses_the_shared_one(
    agent_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("AGENT_BOT", "junie")
    config = agent_token.config_path(agent_home)
    assert config == agent_home / "home/.config/budget-cli/agent.json"
    assert agent_token.cache_path(agent_home, config).name == "budget-cli-agent-token.json"


def test_each_config_gets_its_own_cache(agent_home: Path) -> None:
    folder = agent_home / "home/.config/budget-cli"
    names = {
        agent_token.cache_path(agent_home, folder / f"{stem}.json").name
        for stem in ("agent", "agent-claude", "agent-antigravity")
    }
    assert len(names) == 3
    elsewhere = agent_token.cache_path(agent_home, agent_home / "other/agent.json")
    assert elsewhere.name != "budget-cli-agent-token.json"  # an AGENT_CONFIG override


@pytest.mark.parametrize("name", ["../x", "Claude", "a b", "x;id", "-x", ""])
def test_agent_name_is_validated(
    agent_home: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    """TPL-046 [abuse]: AGENT_BOT can't point the helper outside the config folder."""
    monkeypatch.setenv("AGENT_BOT", name)
    if name:
        with pytest.raises(SystemExit):
            agent_token.config_path(agent_home)
    else:
        assert agent_token.config_path(agent_home).name == "agent.json"


def test_missing_config_says_how_to_create_it(agent_home: Path) -> None:
    (agent_home / "home/.config/budget-cli/agent.json").unlink()
    with pytest.raises(SystemExit, match=r"scripts/setup\.sh"):
        agent_token.main(agent_home)


def test_missing_bot_names_both_files(agent_home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """An agent with no bot of its own, and no shared bot: say which files were tried."""
    (agent_home / "home/.config/budget-cli/agent.json").unlink()
    monkeypatch.setenv("AGENT_BOT", "antigravity")
    with pytest.raises(SystemExit) as error:
        agent_token.main(agent_home)
    assert "agent-antigravity.json" in str(error.value)
    assert "agent.json" in str(error.value)


def test_agent_config_beats_agent_bot(agent_home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = agent_home / "home/.config/budget-cli"
    (folder / "agent-claude.json").write_text("{}")
    monkeypatch.setenv("AGENT_BOT", "claude")
    monkeypatch.setenv("AGENT_CONFIG", str(agent_home / "custom.json"))
    assert agent_token.config_path(agent_home) == agent_home / "custom.json"


def test_main_reads_this_bots_cache(
    agent_home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = agent_home / "home/.config/budget-cli"
    (folder / "agent-claude.json").write_text("{}")
    cache = agent_home / "home/.cache"
    cache.mkdir(parents=True)
    future = time.time() + 3000
    for stem, token in (("agent", "ghs_shared"), ("agent-claude", "ghs_claude")):
        (cache / f"budget-cli-{stem}-token.json").write_text(
            json.dumps({"token": token, "expires": future})
        )
    monkeypatch.setenv("AGENT_BOT", "claude")
    agent_token.main(agent_home)
    assert capsys.readouterr().out.strip() == "ghs_claude"
    monkeypatch.delenv("AGENT_BOT")
    agent_token.main(agent_home)
    assert capsys.readouterr().out.strip() == "ghs_shared"


@pytest.mark.parametrize(
    ("path", "bot"),
    [
        ("CLAUDE.md", "claude"),
        ("AGENTS.md", "junie"),
        (".agent/rules/project.md", "antigravity"),
    ],
)
def test_each_agent_asks_for_its_own_bot(path: str, bot: str) -> None:
    """Every rule file's token command names its own agent, and no other."""
    found = set(re.findall(r"AGENT_BOT=(\w+)", (ROOT / path).read_text()))
    assert found == {bot}


def test_lane_credential_helpers_name_their_agent() -> None:
    readme = (ROOT / "README.md").read_text()
    assert "password=$(AGENT_BOT=claude uv run" in readme
    assert "password=$(AGENT_BOT=antigravity uv run" in readme


def test_cached_token_used_until_five_minutes_before_expiry(tmp_path: Path) -> None:
    cache = tmp_path / "token.json"
    cache.write_text(json.dumps({"token": "ghs_test", "expires": 1000.0}))
    assert agent_token.cached(cache, now=600.0) == "ghs_test"
    assert agent_token.cached(cache, now=750.0) is None
    assert agent_token.cached(tmp_path / "missing.json") is None
    cache.write_text("not json")
    assert agent_token.cached(cache, now=time.time()) is None


# --- Evals runner ------------------------------------------------------------------


def make_eval(root: Path, name: str) -> Path:
    folder = root / "evals" / name
    folder.mkdir(parents=True)
    (folder / "task.md").write_text("do the thing")
    (folder / "check.sh").write_text("exit 0")
    return folder


class FakeRunner:
    """Pretends to be git, uv, claude and bash; check.sh results come from `results`."""

    def __init__(self, results: dict[str, int]) -> None:
        self.results = results
        self.calls: list[list[str]] = []

    def __call__(self, cmd: Sequence[str], cwd: Path, timeout: int) -> int:
        cmd = list(cmd)
        self.calls.append(cmd)
        if cmd[0] == "bash":
            return self.results[Path(cmd[1]).parent.name]
        return 0


def test_evals_none_yet_passes(tmp_path: Path) -> None:
    make_eval(tmp_path, "_example")
    assert run_evals.find_evals(tmp_path / "evals") == []
    assert run_evals.main([], repo=tmp_path, runner=FakeRunner({})) == 0


def test_evals_pass_rate_threshold(tmp_path: Path) -> None:
    for name in ("001-a", "002-b", "003-c", "004-d", "005-e"):
        make_eval(tmp_path, name)
    four_of_five = {"001-a": 0, "002-b": 0, "003-c": 0, "004-d": 0, "005-e": 1}
    assert run_evals.main([], repo=tmp_path, runner=FakeRunner(four_of_five)) == 0
    three_of_five = {**four_of_five, "004-d": 1}
    assert run_evals.main([], repo=tmp_path, runner=FakeRunner(three_of_five)) == 1


def test_each_eval_runs_claude_in_its_own_worktree(tmp_path: Path) -> None:
    make_eval(tmp_path, "001-a")
    runner = FakeRunner({"001-a": 0})
    assert run_evals.main(["--base", "main"], repo=tmp_path, runner=runner) == 0
    programs = [c[0] for c in runner.calls]
    assert programs == ["git", "uv", "claude", "bash", "git"]
    assert runner.calls[0][:4] == ["git", "worktree", "add", "--detach"]
    assert runner.calls[0][-1] == "main"
    claude = runner.calls[2]
    assert claude[claude.index("--permission-mode") + 1] == "acceptEdits"
    assert runner.calls[-1][:3] == ["git", "worktree", "remove"]


def test_eval_fails_when_worktree_cannot_be_created(tmp_path: Path) -> None:
    folder = make_eval(tmp_path, "001-a")
    assert run_evals.run_eval(folder, "nope", tmp_path, lambda cmd, cwd, t: 128) is False


def test_run_reports_timeouts(tmp_path: Path) -> None:
    assert run_evals.run(["sleep", "2"], tmp_path, timeout=1) == 124
    assert run_evals.run(["true"], tmp_path, timeout=5) == 0
