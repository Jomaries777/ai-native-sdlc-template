"""scripts/setup.sh -> scripts/setup_project.py: the guided, resumable project setup."""

import json
import stat
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path

import pytest

from tests.conftest import ROOT, load_script

setup = load_script("scripts/setup_project.py")

TOOLS = ["git", "gh", "uv", "gitleaks", "claude", "specify"]
UNCONFIGURED_DEPLOY = 'echo "deploy.sh: no deploy command configured yet for $target" >&2\nexit 1\n'
SRC_ON_MAIN = "gh api repos/me/budget-cli/contents/src"
READS = (
    "gh repo view",
    "gh auth status",
    "gh secret list",
    "gh variable get",
    "gh pr view",
    "gh api user",
    "gh label list",
    SRC_ON_MAIN,
    "git status",
    "git rev-parse",
    "git rev-list",
    "git branch",
)


class FakeShell:
    """Answers captured commands from a table; records interactive ones."""

    def __init__(
        self,
        answers: Mapping[str, str | None] | None = None,
        codes: Mapping[str, int] | None = None,
    ) -> None:
        self.answers: dict[str, str | None] = dict(answers or {})
        self.codes = dict(codes or {})
        self.tools = {*TOOLS, "brew"}
        self.calls: list[list[str]] = []
        self.ran: list[list[str]] = []
        self.stdins: list[str | None] = []
        self.envs: list[Mapping[str, str] | None] = []
        self.refuse_stdin = ""  # out() fails when stdin contains this

    def has(self, tool: str) -> bool:
        return tool in self.tools

    def out(
        self, cmd: Sequence[str], stdin: str | None = None, env: Mapping[str, str] | None = None
    ) -> str | None:
        self.calls.append(list(cmd))
        self.stdins.append(stdin)
        self.envs.append(env)
        if self.refuse_stdin and stdin and self.refuse_stdin in stdin:
            return None
        key = " ".join(cmd)
        for prefix, answer in self.answers.items():
            if key.startswith(prefix):
                return answer
        return ""

    def call(self, cmd: Sequence[str], env: Mapping[str, str] | None = None) -> int:
        self.ran.append(list(cmd))
        key = " ".join(cmd)
        return next((code for prefix, code in self.codes.items() if key.startswith(prefix)), 0)

    def writes(self) -> list[list[str]]:
        return [c for c in self.calls if not " ".join(c).startswith(READS)] + self.ran


class FakeUI(setup.UI):  # type: ignore[misc,name-defined]
    def __init__(self, answers: Sequence[str] = ()) -> None:
        super().__init__()
        self.answers: Iterator[str] = iter(answers)
        self.lines: list[str] = []

    def read(self, prompt: str) -> str:
        self.lines.append(prompt)
        return next(self.answers)

    def say(self, text: str = "") -> None:
        self.lines.append(text)

    def open_url(self, url: str) -> None:
        self.lines.append(f"(opening {url})")

    def text(self) -> str:
        return "\n".join(self.lines)


REPO = {"nameWithOwner": "me/budget-cli", "visibility": "PUBLIC", "isTemplate": False}


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "repo"
    (root / "src/app").mkdir(parents=True)
    (root / "scripts").mkdir()
    (root / ".git/hooks").mkdir(parents=True)
    (root / "pyproject.toml").write_text('[project]\nname = "budget-cli"\n')
    (root / "scripts/deploy.sh").write_text(UNCONFIGURED_DEPLOY)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    return root


@pytest.fixture
def bootstrapped(project: Path) -> Path:
    (project / "src/app").rmdir()
    (project / ".git/hooks/pre-commit").write_text("#!/bin/sh\n")
    return project


ALL_LABELS = "\n".join(name for name, _, _ in setup.bootstrap.LABELS)


def ctx(root: Path, shell: FakeShell, ui: FakeUI | None = None, **repo: object) -> object:
    return setup.Context(root=root, shell=shell, ui=ui or FakeUI(), repo={**REPO, **repo})


# --- the whole run -------------------------------------------------------------


def test_check_mode_reports_and_changes_nothing(project: Path) -> None:
    shell = FakeShell({"gh repo view": json.dumps(REPO), "gh secret list": "OTHER"})
    ui = FakeUI()
    assert setup.main(["--check"], root=project, shell=shell, ui=ui) == 0
    assert shell.writes() == []
    for title in ("Tools", "Bootstrap", "Claude in GitHub", "Deploys"):
        assert title in ui.text()
    assert "to do" in ui.text()


def test_check_mode_after_bootstrap_changes_nothing(bootstrapped: Path) -> None:
    shell = FakeShell(
        {"gh repo view": json.dumps(REPO), SRC_ON_MAIN: "app", "gh label list": ALL_LABELS}
    )
    assert setup.main(["--check"], root=bootstrapped, shell=shell, ui=FakeUI()) == 0
    assert shell.writes() == []  # no git fetch either


def test_refuses_to_run_in_the_template_itself(project: Path) -> None:
    template = {**REPO, "isTemplate": True}
    shell = FakeShell({"gh repo view": json.dumps(template)})
    ui = FakeUI()
    assert setup.main([], root=project, shell=shell, ui=ui) == 2
    assert "--template" in ui.text()
    assert shell.ran == []


def test_needs_a_github_repo(project: Path) -> None:
    shell = FakeShell({"gh repo view": None})
    ui = FakeUI()
    assert setup.main(["--check"], root=project, shell=shell, ui=ui) == 2
    assert "isn't a GitHub repo" in ui.text()


def test_says_when_gh_is_the_problem(project: Path) -> None:
    shell = FakeShell({"gh auth status": None})
    ui = FakeUI()
    assert setup.main(["--check"], root=project, shell=shell, ui=ui) == 2
    assert "gh auth login" in ui.text()


def test_declining_every_step_changes_nothing(project: Path) -> None:
    shell = FakeShell({"gh repo view": json.dumps(REPO), "gh secret list": ""})
    shell.tools.discard("gitleaks")
    ui = FakeUI(["n"] * 20)
    assert setup.main([], root=project, shell=shell, ui=ui) == 0
    assert shell.writes() == []


def test_tools_step_shows_the_exact_commands_before_asking(project: Path) -> None:
    shell = FakeShell({"gh repo view": json.dumps(REPO)})
    shell.tools -= {"gitleaks", "claude"}
    ui = FakeUI(["n"] * 20)
    setup.main([], root=project, shell=shell, ui=ui)
    asked = next(i for i, line in enumerate(ui.lines) if "Do it now?" in line)
    shown = "\n".join(ui.lines[:asked])
    assert "brew install gitleaks" in shown
    assert setup.CLAUDE_INSTALL in shown


# --- tools ------------------------------------------------------------------------


def test_tools_step_installs_only_what_is_missing(project: Path) -> None:
    shell = FakeShell()
    shell.tools -= {"gitleaks", "specify"}
    c = ctx(project, shell)
    assert setup.check_tools(c)[0] == "todo"
    setup.run_tools(c)
    assert ["brew", "install", "gitleaks"] in shell.ran
    assert shell.ran[-1][:3] == ["uv", "tool", "install"]
    assert not any("claude" in " ".join(cmd) for cmd in shell.ran)


def test_tools_step_logs_in_to_gh_when_needed(project: Path) -> None:
    shell = FakeShell({"gh auth status": None})
    c = ctx(project, shell)
    assert setup.check_tools(c) == ("todo", "gh is not logged in")
    setup.run_tools(c)
    assert ["gh", "auth", "login"] in shell.ran


def test_tools_installed_off_path_get_a_hint(project: Path, tmp_path: Path) -> None:
    local_bin = tmp_path / "home/.local/bin"
    local_bin.mkdir(parents=True)
    (local_bin / "claude").write_text("")
    shell = FakeShell()
    shell.tools.discard("claude")
    state, detail = setup.check_tools(ctx(project, shell))
    assert state == "todo"
    assert "uv tool update-shell" in detail


# --- bootstrap ----------------------------------------------------------------------


def test_bootstrap_defaults_to_the_repo_name(project: Path) -> None:
    shell = FakeShell()
    c = ctx(project, shell, FakeUI([""]))
    assert setup.check_bootstrap(c)[0] == "todo"
    setup.run_bootstrap(c)
    assert shell.ran == [["scripts/bootstrap.sh", "budget-cli"]]


def test_bootstrap_asks_again_after_an_unsafe_name(project: Path) -> None:
    shell = FakeShell()
    c = ctx(project, shell, FakeUI(["../x; rm -rf ~", "good-name"]))
    setup.run_bootstrap(c)
    assert shell.ran == [["scripts/bootstrap.sh", "good-name"]]


def test_bootstrap_is_done_when_renamed_hooked_and_labelled(bootstrapped: Path) -> None:
    shell = FakeShell({"gh label list": "bug\n" + ALL_LABELS})
    assert setup.check_bootstrap(ctx(bootstrapped, shell))[0] == "done"


def test_bootstrap_from_before_the_alert_labels_is_not_done(bootstrapped: Path) -> None:
    """The drill and monitor alerts fail without their labels: re-run the bootstrap."""
    shell = FakeShell({"gh label list": "ui-approved\nintent\nindicators"})
    state, detail = setup.check_bootstrap(ctx(bootstrapped, shell))
    assert state == "todo"
    assert detail.endswith("missing: label drill, label monitor; re-run the bootstrap")
    (listed,) = [c for c in shell.calls if c[:3] == ["gh", "label", "list"]]
    assert int(listed[listed.index("--limit") + 1]) >= 100  # gh lists 30 by default


def test_half_finished_bootstrap_is_not_done(bootstrapped: Path) -> None:
    """Renamed, but the GitHub settings never applied: offer to re-run it."""
    shell = FakeShell({"gh label list": "bug"})
    state, detail = setup.check_bootstrap(ctx(bootstrapped, shell))
    assert state == "todo"
    assert "re-run" in detail


def test_failed_bootstrap_says_so(project: Path) -> None:
    shell = FakeShell(codes={"scripts/bootstrap.sh": 1})
    ui = FakeUI([""])
    setup.run_bootstrap(ctx(project, shell, ui))
    assert "failed" in ui.text()


# --- the bootstrap pull request ------------------------------------------------------


def test_bootstrap_pr_waits_for_bootstrap(project: Path) -> None:
    assert setup.check_bootstrap_pr(ctx(project, FakeShell()))[0] == "blocked"


def test_bootstrap_pr_is_opened_from_a_new_branch(bootstrapped: Path) -> None:
    shell = FakeShell(
        {
            SRC_ON_MAIN: "app",  # main still has the placeholder
            "gh pr view": None,
            "git rev-parse --verify": None,  # no chore/bootstrap yet
            "git status --porcelain": " M pyproject.toml",
            "git branch --show-current": "main",
        }
    )
    c = ctx(bootstrapped, shell, FakeUI(["n", "n"]))
    assert setup.check_bootstrap_pr(c)[0] == "todo"
    setup.run_bootstrap_pr(c)
    assert shell.ran[:5] == [
        ["git", "switch", "-c", "chore/bootstrap"],
        ["git", "add", "-A"],
        ["git", "commit", "-m", "chore: bootstrap from template"],
        ["git", "push", "-u", "origin", "chore/bootstrap"],
        ["gh", "pr", "create", "--fill", "--head", "chore/bootstrap"],
    ]


def test_bootstrap_pr_reuses_an_existing_branch(bootstrapped: Path) -> None:
    shell = FakeShell(
        {
            SRC_ON_MAIN: "app",
            "gh pr view": None,
            "git rev-parse --verify": "abc123",
            "git status --porcelain": " M pyproject.toml",
            "git branch --show-current": "main",
        }
    )
    setup.run_bootstrap_pr(ctx(bootstrapped, shell, FakeUI(["n", "n"])))
    assert shell.ran[0] == ["git", "switch", "chore/bootstrap"]


def test_bootstrap_pr_resumes_an_unpushed_commit(bootstrapped: Path) -> None:
    """The commit landed but the push or PR failed last time: finish the job."""
    shell = FakeShell(
        {
            SRC_ON_MAIN: "app",
            "gh pr view": None,
            "git status --porcelain": "",
            "git rev-parse --verify": "abc123",
            "git rev-list --count": "1",
        }
    )
    c = ctx(bootstrapped, shell, FakeUI(["n", "n"]))
    assert "push" in setup.check_bootstrap_pr(c)[1]
    setup.run_bootstrap_pr(c)
    assert ["git", "push", "-u", "origin", "chore/bootstrap"] in shell.ran
    assert ["gh", "pr", "create", "--fill", "--head", "chore/bootstrap"] in shell.ran
    assert not any(cmd[:2] == ["git", "commit"] for cmd in shell.ran)


def test_bootstrap_pr_stops_at_the_first_failure(bootstrapped: Path) -> None:
    shell = FakeShell(
        {
            SRC_ON_MAIN: "app",
            "gh pr view": None,
            "git rev-parse --verify": None,
            "git status --porcelain": " M pyproject.toml",
            "git branch --show-current": "main",
        },
        codes={"git switch": 128},
    )
    ui = FakeUI()
    setup.run_bootstrap_pr(ctx(bootstrapped, shell, ui))
    assert shell.ran == [["git", "switch", "-c", "chore/bootstrap"]]
    assert "Stopped" in ui.text()


def test_bootstrap_pr_wont_commit_on_another_branch(bootstrapped: Path) -> None:
    shell = FakeShell(
        {
            SRC_ON_MAIN: "app",
            "gh pr view": None,
            "git rev-parse --verify": None,
            "git status --porcelain": " M pyproject.toml",
            "git branch --show-current": "feat/something",
        }
    )
    ui = FakeUI()
    setup.run_bootstrap_pr(ctx(bootstrapped, shell, ui))
    assert shell.ran == []
    assert "git switch main" in ui.text()


def test_open_bootstrap_pr_waits_for_you(bootstrapped: Path) -> None:
    shell = FakeShell({SRC_ON_MAIN: "app", "gh pr view": "OPEN https://x/pull/1"})
    state, detail = setup.check_bootstrap_pr(ctx(bootstrapped, shell))
    assert state == "waiting"
    assert "https://x/pull/1" in detail


def test_bootstrap_pr_done_when_main_is_bootstrapped(bootstrapped: Path) -> None:
    shell = FakeShell({SRC_ON_MAIN: "budget_cli"})
    assert setup.check_bootstrap_pr(ctx(bootstrapped, shell))[0] == "done"


def test_unreadable_main_is_not_done(bootstrapped: Path) -> None:
    shell = FakeShell({SRC_ON_MAIN: None, "gh pr view": None})
    assert setup.check_bootstrap_pr(ctx(bootstrapped, shell))[0] == "todo"


# --- Claude, Semgrep ---------------------------------------------------------------


def test_claude_step_checks_the_secret_again_after_the_installer(project: Path) -> None:
    shell = FakeShell({"gh secret list": "OTHER"})
    c = ctx(project, shell, FakeUI(["y"]))
    assert setup.check_claude(c)[0] == "todo"
    setup.run_claude(c)
    assert ["claude"] in shell.ran
    shell.answers["gh secret list"] = "CLAUDE_CODE_OAUTH_TOKEN\nOTHER"
    assert setup.check_claude(c)[0] == "done"


def test_claude_missing_is_reported(project: Path) -> None:
    shell = FakeShell(codes={"claude": 127})
    ui = FakeUI(["y"])
    setup.run_claude(ctx(project, shell, ui))
    assert "Claude Code isn't on your PATH" in ui.text()


def test_semgrep_token_is_entered_through_gh_never_echoed(project: Path) -> None:
    shell = FakeShell({"gh secret list": ""})
    ui = FakeUI()
    setup.run_semgrep(ctx(project, shell, ui))
    assert ["gh", "secret", "set", "SEMGREP_APP_TOKEN"] in shell.ran
    assert "(opening https://semgrep.dev" in ui.text()


# --- the agents' GitHub App ----------------------------------------------------------


def test_agent_app_waits_for_bootstrap(project: Path) -> None:
    """The config folder is named after the package, so it must be renamed first."""
    assert setup.check_agent_app(ctx(project, FakeShell()))[0] == "blocked"


def test_agent_app_writes_private_config(bootstrapped: Path, tmp_path: Path) -> None:
    key = tmp_path / "home/Downloads/me-agents.2026-12-05.private-key.pem"
    key.parent.mkdir(parents=True)
    key.write_text("-----BEGIN RSA PRIVATE KEY-----\nx\n")
    shell = FakeShell({"uv run -q scripts/agent_token.py": "ghs_secretvalue\n"})
    ui = FakeUI(["", "123", "456", ""])  # shared App, app id, installation id, newest .pem
    c = ctx(bootstrapped, shell, ui)
    assert setup.check_agent_app(c)[0] == "todo"
    setup.run_agent_app(c)

    folder = tmp_path / "home/.config/budget-cli"
    config = json.loads((folder / "agent.json").read_text())
    assert config == {
        "app_id": "123",
        "installation_id": "456",
        "key_path": "~/.config/budget-cli/agent.pem",
    }
    for name in ("agent.json", "agent.pem"):
        assert stat.S_IMODE((folder / name).stat().st_mode) == 0o600
    assert not key.exists()  # moved out of Downloads
    assert setup.check_agent_app(c)[0] == "done"
    assert "secretvalue" not in ui.text()
    assert "Require approvals" in ui.text()  # the App's PRs need your approval
    assert "Name: me-agents " in ui.text()  # the shared App is <username>-agents


def test_agent_app_for_an_organization_repo(bootstrapped: Path, tmp_path: Path) -> None:
    """An org's repo gets an org App, created on the org's settings page."""
    key = tmp_path / "key.pem"
    key.write_text("k")
    shell = FakeShell({"uv run -q scripts/agent_token.py": "ghs_x"})
    ui = FakeUI(["", "1", "2", str(key)])
    c = ctx(bootstrapped, shell, ui, nameWithOwner="acme/budget-cli", isInOrganization=True)
    setup.run_agent_app(c)
    assert "Name: acme-agents " in ui.text()
    assert "(opening https://github.com/organizations/acme/settings/apps/new)" in ui.text()


def test_agent_app_warns_about_long_names(bootstrapped: Path, tmp_path: Path) -> None:
    """GitHub caps App names at 34 characters."""
    key = tmp_path / "key.pem"
    key.write_text("k")
    shell = FakeShell({"uv run -q scripts/agent_token.py": "ghs_x"})
    ui = FakeUI(["", "1", "2", str(key)])
    owner = "a-rather-long-github-username"  # 29 characters, + "-agents" = 36
    setup.run_agent_app(ctx(bootstrapped, shell, ui, nameWithOwner=f"{owner}/budget-cli"))
    assert "34 characters" in ui.text()


def test_agent_app_rejects_non_numeric_ids(bootstrapped: Path, tmp_path: Path) -> None:
    key = tmp_path / "key.pem"
    key.write_text("k")
    shell = FakeShell({"uv run -q scripts/agent_token.py": "ghs_x"})
    ui = FakeUI(["shared", '1", "x": "y', "123", "456", str(key)])
    setup.run_agent_app(ctx(bootstrapped, shell, ui))
    folder = tmp_path / "home/.config/budget-cli"
    assert json.loads((folder / "agent.json").read_text())["app_id"] == "123"


def test_agent_app_reports_a_bad_token(bootstrapped: Path, tmp_path: Path) -> None:
    key = tmp_path / "key.pem"
    key.write_text("k")
    shell = FakeShell({"uv run -q scripts/agent_token.py": None})
    ui = FakeUI(["", "1", "2", str(key)])
    setup.run_agent_app(ctx(bootstrapped, shell, ui))
    assert "could not get a token" in ui.text()


def test_one_bot_per_agent(bootstrapped: Path, tmp_path: Path) -> None:
    keys = []
    for name in ("claude", "junie"):
        key = tmp_path / f"{name}.pem"
        key.write_text(name)
        keys.append(str(key))
    shell = FakeShell({"uv run -q scripts/agent_token.py": "ghs_x"})
    ui = FakeUI(
        ["x", "per-agent", "claude, bob", "claude,junie", "1", "2", keys[0], "3", "4", keys[1]]
    )
    c = ctx(bootstrapped, shell, ui)
    setup.run_agent_app(c)

    folder = tmp_path / "home/.config/budget-cli"
    claude = json.loads((folder / "agent-claude.json").read_text())
    junie = json.loads((folder / "agent-junie.json").read_text())
    assert claude == {
        "app_id": "1",
        "installation_id": "2",
        "key_path": "~/.config/budget-cli/agent-claude.pem",
    }
    assert junie["app_id"] == "3"
    assert (folder / "agent-junie.pem").read_text() == "junie"
    assert not (folder / "agent.json").exists()
    assert "Name: me-claude " in ui.text()  # <username>-<agent>, shown as me-claude[bot]
    assert "Name: me-junie " in ui.text()
    assert "me-claude[bot]" in ui.text()
    assert "reuse it" in ui.text()  # a second project adds this repo to the same App
    assert "(opening https://github.com/settings/apps/new)" in ui.text()
    tested = [
        e for e, cmd in zip(shell.envs, shell.calls, strict=True) if "agent_token" in str(cmd)
    ]
    clean = {"AGENT_CONFIG": ""}  # the user's own overrides never leak into the check
    assert tested == [{**clean, "AGENT_BOT": "claude"}, {**clean, "AGENT_BOT": "junie"}]
    assert "antigravity has no bot" in ui.text()
    state, detail = setup.check_agent_app(c)
    assert state == "done"
    assert "claude, junie" in detail
    assert "antigravity has no bot" in detail


def test_token_check_ignores_a_stale_cache(bootstrapped: Path, tmp_path: Path) -> None:
    """Re-creating an App must test the new IDs, not a token cached for the old ones."""
    cache = tmp_path / "home/.cache/budget-cli-agent-token.json"
    cache.parent.mkdir(parents=True)
    cache.write_text('{"token": "ghs_old", "expires": 9999999999}')
    key = tmp_path / "key.pem"
    key.write_text("k")
    shell = FakeShell({"uv run -q scripts/agent_token.py": "ghs_new"})
    setup.run_agent_app(ctx(bootstrapped, shell, FakeUI(["shared", "1", "2", str(key)])))
    assert not cache.exists()
    tested = [
        e for e, cmd in zip(shell.envs, shell.calls, strict=True) if "agent_token" in str(cmd)
    ]
    assert tested == [{"AGENT_BOT": "", "AGENT_CONFIG": ""}]


def test_shared_bot_is_done_too(bootstrapped: Path, tmp_path: Path) -> None:
    folder = tmp_path / "home/.config/budget-cli"
    folder.mkdir(parents=True)
    (folder / "agent.json").write_text("{}")
    (folder / "agent.pem").write_text("k")
    state, detail = setup.check_agent_app(ctx(bootstrapped, FakeShell()))
    assert state == "done"
    assert "shared App" in detail


# --- deploys -------------------------------------------------------------------------


def configure_deploy(root: Path) -> None:
    (root / "scripts/deploy.sh").write_text("fly deploy\n")


def test_deploys_stay_off_until_deploy_sh_is_edited(project: Path) -> None:
    shell = FakeShell({"gh variable get DEPLOY_ENABLED": None})
    ui = FakeUI(["n"])  # don't open the editor
    c = ctx(project, shell, ui)
    assert setup.check_deploys(c)[0] == "todo"
    setup.run_deploys(c)
    assert shell.writes() == []
    assert "Deploys stay off" in ui.text()


@pytest.mark.parametrize(
    ("editor", "command"),
    [("", ["nano"]), ("code -w", ["code", "-w"]), (None, ["nano"])],
)
def test_editor_opens_deploy_sh(
    project: Path, monkeypatch: pytest.MonkeyPatch, editor: str | None, command: list[str]
) -> None:
    if editor is None:
        monkeypatch.delenv("EDITOR", raising=False)
    else:
        monkeypatch.setenv("EDITOR", editor)
    shell = FakeShell()
    setup.run_deploys(ctx(project, shell, FakeUI(["y"])))
    assert shell.ran == [[*command, "scripts/deploy.sh"]]


def test_deploys_create_environments_and_variables(project: Path) -> None:
    configure_deploy(project)
    shell = FakeShell({"gh variable get DEPLOY_ENABLED": None, "gh api user": "42"})
    ui = FakeUI(["http://insecure", "https://staging.example.com", "https://example.com", "y"])
    setup.run_deploys(ctx(project, shell, ui))
    calls = shell.calls
    assert ["gh", "api", "-X", "PUT", "repos/me/budget-cli/environments/staging"] in calls
    prod = calls.index(
        ["gh", "api", "-X", "PUT", "repos/me/budget-cli/environments/production", "--input", "-"]
    )
    assert json.loads(shell.stdins[prod] or "") == {"reviewers": [{"type": "User", "id": 42}]}
    assert [
        "gh",
        "variable",
        "set",
        "STAGING_URL",
        "--body",
        "https://staging.example.com",
    ] in calls
    assert ["gh", "variable", "set", "PROD_URL", "--body", "https://example.com"] in calls
    assert ["gh", "variable", "set", "DEPLOY_ENABLED", "--body", "true"] in calls


def test_private_repo_deploys_warn_and_default_to_off(project: Path) -> None:
    configure_deploy(project)
    shell = FakeShell({"gh api user": "42"})
    shell.refuse_stdin = "reviewers"  # GitHub Free: no reviewers on private repos
    ui = FakeUI(["https://s.example.com", "https://example.com", ""])  # Enter = default
    setup.run_deploys(ctx(project, shell, ui, visibility="PRIVATE"))
    assert "no required reviewer" in ui.text()
    assert "DEPLOY_ENABLED" in ui.text()
    assert not any(c[:4] == ["gh", "variable", "set", "DEPLOY_ENABLED"] for c in shell.calls)
    assert shell.stdins.count("{}") == 1  # production created without reviewers


def test_failed_environment_keeps_deploys_off(project: Path) -> None:
    configure_deploy(project)
    shell = FakeShell({"gh api -X PUT": None, "gh api user": "42"})
    ui = FakeUI(["https://s.example.com", "https://example.com"])
    setup.run_deploys(ctx(project, shell, ui))
    assert "Could not create" in ui.text()
    assert not any(c[:3] == ["gh", "variable", "set"] for c in shell.calls)


def test_unknown_user_id_means_no_reviewer(project: Path) -> None:
    configure_deploy(project)
    shell = FakeShell({"gh api user": None})
    ui = FakeUI(["https://s.example.com", "https://example.com", "n"])
    setup.run_deploys(ctx(project, shell, ui))
    assert "{}" in shell.stdins
    assert "no required reviewer" in ui.text()


def test_deploys_done_when_enabled(project: Path) -> None:
    shell = FakeShell({"gh variable get DEPLOY_ENABLED": "true"})
    assert setup.check_deploys(ctx(project, shell))[0] == "done"


# --- the shell wrapper -----------------------------------------------------------------


def test_setup_sh_hands_over_to_python() -> None:
    text = (ROOT / "scripts/setup.sh").read_text()
    assert text.startswith("#!/usr/bin/env bash\n")
    assert "set -euo pipefail" in text
    assert "uv run --no-project --python 3.12 scripts/setup_project.py" in text
    assert (ROOT / "scripts/setup.sh").stat().st_mode & stat.S_IXUSR


def test_real_shell_runs_commands(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    local_bin = tmp_path / ".local/bin"
    local_bin.mkdir(parents=True)
    tool = local_bin / "only-in-local-bin"
    tool.write_text("#!/bin/sh\necho local\n")
    tool.chmod(0o755)
    shell = setup.Shell(tmp_path)
    assert shell.has("sh")
    assert shell.has("only-in-local-bin")  # just installed, not on PATH yet
    assert shell.out(["only-in-local-bin"]) == "local\n"
    assert shell.out(["echo", "hi"]) == "hi\n"
    assert shell.out(["false"]) is None
    assert shell.out(["no-such-command-xyz"]) is None
    assert shell.call(["true"]) == 0
    assert shell.call(["no-such-command-xyz"]) == 127
