"""Guided setup for a repository created from ai-native-sdlc-template.

Run it through `scripts/setup.sh [--check]`. It walks through every one-time
step in order, explains each one, asks before changing anything, and skips
what is already done, so you can stop at any point and run it again later.
`--check` only reports what is done and what is left.

Steps: tools, bootstrap, bootstrap pull request, Claude in GitHub, and the
optional Semgrep token, agents' GitHub App and deploys. Secrets are typed
into `gh` or saved to files; this script never prints them.
"""

import argparse
import importlib.util
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tomllib
import webbrowser
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = "Jomaries777/ai-native-sdlc-template"
TOOLS = ["git", "gh", "uv", "gitleaks", "claude", "specify"]
BREW = {"git", "gh", "uv", "gitleaks"}
CLAUDE_INSTALL = "curl -fsSL https://claude.ai/install.sh | bash"
SPECIFY_INSTALL = [
    "uv",
    "tool",
    "install",
    "specify-cli",
    "--from",
    "git+https://github.com/github/spec-kit.git",
]
BOOTSTRAP_BRANCH = "chore/bootstrap"
DEPLOY_MARKER = "no deploy command configured yet"
NEW_APP_URL = "https://github.com/settings/apps/new"
ORG_APP_URL = "https://github.com/organizations/{org}/settings/apps/new"
APP_NAME_LIMIT = 34  # GitHub's maximum App name length
SEMGREP_URL = "https://semgrep.dev/login"
DIGITS = re.compile(r"^[0-9]{1,20}$")
HTTPS_URL = re.compile(r"^https://[^\s\"'<>]+$")

State = tuple[str, str]  # (done | todo | waiting | blocked, detail)


def load_sibling(name: str) -> ModuleType:
    path = Path(__file__).with_name(f"{name}.py")
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bootstrap = load_sibling("bootstrap")
agent_token = load_sibling("agent_token")


def local_bin() -> Path:
    """Where Claude Code's installer and `uv tool install` put commands."""
    return Path.home() / ".local/bin"


class Shell:
    """Runs commands in the repo: `out` captures, `call` hands over the terminal.

    ~/.local/bin is added to PATH, so tools installed a moment ago are found.
    """

    def __init__(self, cwd: Path = ROOT) -> None:
        self.cwd = cwd
        self.env = {**os.environ}
        self.env["PATH"] = os.pathsep.join([self.env.get("PATH", ""), str(local_bin())])

    def has(self, tool: str) -> bool:
        return shutil.which(tool, path=self.env["PATH"]) is not None

    def out(
        self, cmd: Sequence[str], stdin: str | None = None, env: Mapping[str, str] | None = None
    ) -> str | None:
        """Return stdout, or None when the command is missing or fails."""
        try:
            result = subprocess.run(
                list(cmd),
                cwd=self.cwd,
                input=stdin,
                capture_output=True,
                text=True,
                env={**self.env, **(env or {})},
            )
        except OSError:
            return None
        return result.stdout if result.returncode == 0 else None

    def call(self, cmd: Sequence[str], env: Mapping[str, str] | None = None) -> int:
        try:
            return subprocess.run(
                list(cmd), cwd=self.cwd, env={**self.env, **(env or {})}
            ).returncode
        except OSError:
            return 127


class UI:
    def read(self, prompt: str) -> str:
        try:
            return input(prompt)
        except EOFError:
            raise SystemExit(1) from None

    def say(self, text: str = "") -> None:
        print(text)

    def open_url(self, url: str) -> None:
        self.say(f"Opening {url} in your browser...")
        webbrowser.open(url)

    def confirm(self, question: str, default: bool = True) -> bool:
        hint = "[Y/n]" if default else "[y/N]"
        answer = self.read(f"{question} {hint} ").strip().lower()
        return default if not answer else answer.startswith("y")

    def ask(
        self, question: str, default: str = "", valid: Callable[[str], str | None] = lambda _: None
    ) -> str:
        """Ask until `valid` returns None (it returns an error message otherwise)."""
        hint = f" [{default}]" if default else ""
        while True:
            answer = self.read(f"{question}{hint}: ").strip() or default
            error = valid(answer)
            if error is None:
                return answer
            self.say(f"  {error}")


@dataclass
class Context:
    root: Path
    shell: Any
    ui: UI
    repo: dict[str, Any] = field(default_factory=dict)

    @property
    def full_name(self) -> str:
        return str(self.repo.get("nameWithOwner", ""))

    def project(self) -> str:
        with (self.root / "pyproject.toml").open("rb") as f:
            name: str = tomllib.load(f)["project"]["name"]
        return name

    def config_dir(self) -> Path:
        return Path.home() / ".config" / self.project()


# --- 1. Tools ---------------------------------------------------------------------


def off_path_tools() -> list[str]:
    """Tools installed in ~/.local/bin while that folder isn't on PATH."""
    on_path = {Path(entry).expanduser() for entry in os.environ.get("PATH", "").split(os.pathsep)}
    if local_bin() in on_path:
        return []
    return [t for t in TOOLS if (local_bin() / t).exists()]


def missing_tools(c: Context) -> list[str]:
    off_path = off_path_tools()
    return [t for t in TOOLS if not c.shell.has(t) and t not in off_path]


def check_tools(c: Context) -> State:
    missing = missing_tools(c)
    if missing:
        return "todo", "missing: " + ", ".join(missing)
    if off_path_tools():
        return "todo", (
            "~/.local/bin isn't on your PATH: run `uv tool update-shell`, then open a new terminal"
        )
    if c.shell.out(["gh", "auth", "status"]) is None:
        return "todo", "gh is not logged in"
    return "done", "git, gh, uv, gitleaks, claude, specify"


def tools_plan(c: Context) -> list[list[str]]:
    missing = missing_tools(c)
    plan = [["brew", "install", t] for t in missing if t in BREW]
    if "claude" in missing:
        plan.append(["bash", "-c", CLAUDE_INSTALL])
    if "specify" in missing:
        plan.append(SPECIFY_INSTALL)
    if off_path_tools():
        plan.append(["uv", "tool", "update-shell"])
    if "gh" in missing or c.shell.out(["gh", "auth", "status"]) is None:
        plan.append(["gh", "auth", "login"])
    return plan


def preview_tools(c: Context) -> list[str]:
    return [cmd[2] if cmd[:2] == ["bash", "-c"] else shlex.join(cmd) for cmd in tools_plan(c)]


def run_tools(c: Context) -> None:
    for cmd in tools_plan(c):
        if cmd[0] == "brew" and not c.shell.has("brew"):
            c.ui.say(f"Homebrew is missing: install {cmd[2]} yourself (https://brew.sh).")
            continue
        c.shell.call(cmd)
    if off_path_tools():
        c.ui.say("Open a new terminal so ~/.local/bin is on your PATH, then run setup again.")
    c.ui.say("Also install Antigravity and PyCharm (with its Claude Code plugin) yourself,")
    c.ui.say("and point PyCharm's interpreter at .venv once the bootstrap has run.")


def run_all(c: Context, cmds: Sequence[tuple[list[str], dict[str, str] | None]]) -> bool:
    """Run commands in order and stop at the first failure."""
    for cmd, env in cmds:
        code = c.shell.call(cmd, env=env)
        if code != 0:
            c.ui.say(
                f"Stopped: `{shlex.join(cmd)}` failed (exit {code}). Fix it, then run setup again."
            )
            return False
    return True


# --- 2. Bootstrap --------------------------------------------------------------------


def check_bootstrap(c: Context) -> State:
    if (c.root / "src/app").is_dir():
        return "todo", "the package is still called app"
    hook = (c.shell.out(["git", "rev-parse", "--git-path", "hooks/pre-commit"]) or "").strip()
    hooked = (c.root / (hook or ".git/hooks/pre-commit")).is_file()
    labels = (
        c.shell.out(["gh", "label", "list", "--limit", "200", "--json", "name", "-q", ".[].name"])
        or ""
    ).split()
    missing = [name for name, _, _ in bootstrap.LABELS if name not in labels]
    if hooked and not missing:
        return "done", "package renamed, hooks installed, GitHub settings applied"
    gaps = ", ".join((["hooks"] if not hooked else []) + [f"label {name}" for name in missing])
    return "todo", f"renamed, but missing: {gaps}; re-run the bootstrap"


def run_bootstrap(c: Context) -> None:
    def valid(name: str) -> str | None:
        try:
            bootstrap.validate_name(name)
        except ValueError as error:
            return str(error)
        return None

    if (c.root / "src/app").is_dir():
        default = c.full_name.split("/")[-1].lower()
        name = c.ui.ask("Project name", default if valid(default) is None else "", valid)
    else:
        name = c.project()  # already renamed: finish the rest under the same name
    if c.shell.call(["scripts/bootstrap.sh", name]) != 0:
        c.ui.say("The bootstrap failed. Fix the error above, then run setup again (it's safe).")


# --- 3. Bootstrap pull request ----------------------------------------------------------


def open_pr(c: Context) -> str | None:
    out = c.shell.out(
        ["gh", "pr", "view", BOOTSTRAP_BRANCH, "--json", "state,url", "-q", '.state+" "+.url']
    )
    return out.strip() if out and out.startswith("OPEN") else None


def branch_exists(c: Context) -> bool:
    ref = f"refs/heads/{BOOTSTRAP_BRANCH}"
    return c.shell.out(["git", "rev-parse", "--verify", "-q", ref]) is not None


def unpushed(c: Context) -> bool:
    """chore/bootstrap has commits that main doesn't (a push or PR failed last time)."""
    if not branch_exists(c):
        return False
    count = c.shell.out(["git", "rev-list", "--count", f"origin/main..{BOOTSTRAP_BRANCH}"])
    return (count or "0").strip() not in ("", "0")


def check_bootstrap_pr(c: Context) -> State:
    if (c.root / "src/app").is_dir():
        return "blocked", "after Bootstrap"
    src = c.shell.out(["gh", "api", f"repos/{c.full_name}/contents/src", "-q", ".[].name"])
    if src is not None and "app" not in src.split():
        return "done", "merged into main"
    pr = open_pr(c)
    if pr:
        return "waiting", "check and merge " + pr.split(" ", 1)[1]
    if src is None:
        return "todo", "can't read main on GitHub"
    if unpushed(c):
        return "todo", f"push {BOOTSTRAP_BRANCH} and open its PR"
    return "todo", "commit the bootstrap and open a PR"


def run_bootstrap_pr(c: Context) -> None:
    push: list[tuple[list[str], dict[str, str] | None]] = [
        (["git", "push", "-u", "origin", BOOTSTRAP_BRANCH], None),
        (["gh", "pr", "create", "--fill", "--head", BOOTSTRAP_BRANCH], None),
    ]
    if not open_pr(c):
        c.shell.out(["git", "fetch", "-q", "origin", "main"])
        steps: list[tuple[list[str], dict[str, str] | None]] = []
        if (c.shell.out(["git", "status", "--porcelain"]) or "").strip():
            branch = (c.shell.out(["git", "branch", "--show-current"]) or "").strip()
            if branch == "main":
                switch = ["git", "switch"] + ([] if branch_exists(c) else ["-c"])
                steps.append(([*switch, BOOTSTRAP_BRANCH], None))
            elif branch != BOOTSTRAP_BRANCH:
                c.ui.say(f"You're on {branch or 'a detached HEAD'}. Run `git switch main`")
                c.ui.say("(your bootstrap changes come along), then run setup again.")
                return
            steps += [
                (["git", "add", "-A"], None),
                (["git", "commit", "-m", "chore: bootstrap from template"], {"SKIP": "plan-sync"}),
            ]
        elif not unpushed(c):
            c.ui.say("Nothing to commit or push: run the Bootstrap step first.")
            return
        if not run_all(c, steps + push):
            return
    if c.ui.confirm("Watch the PR's checks now?"):
        c.shell.call(["gh", "pr", "checks", BOOTSTRAP_BRANCH, "--watch"])
    c.ui.say("When every check is green, merge the PR on GitHub (gate 2).")
    if c.ui.confirm("Have you merged it?", default=False):
        run_all(c, [(["git", "switch", "main"], None), (["git", "pull", "--ff-only"], None)])


# --- 4. Claude in GitHub -----------------------------------------------------------------


def secrets(c: Context) -> set[str] | None:
    out = c.shell.out(["gh", "secret", "list", "--json", "name", "-q", ".[].name"])
    return None if out is None else set(out.split())


def check_claude(c: Context) -> State:
    names = secrets(c)
    if names is None:
        return "todo", "can't list repo secrets"
    if "CLAUDE_CODE_OAUTH_TOKEN" in names:
        return "done", "CLAUDE_CODE_OAUTH_TOKEN is set"
    return "todo", "Claude's review, triage, evals and intent-to-spec skip until then"


def run_claude(c: Context) -> None:
    c.ui.say("Claude Code will start. Type  /install-github-app  and follow it,")
    c.ui.say("then type  /exit  to come back here.")
    if c.ui.confirm("Start Claude Code now?") and c.shell.call(["claude"]) == 127:
        c.ui.say("Claude Code isn't on your PATH. Finish the Tools step, open a new terminal,")
        c.ui.say("then run setup again.")


# --- 5. Semgrep (optional) ----------------------------------------------------------------


def check_semgrep(c: Context) -> State:
    names = secrets(c) or set()
    if "SEMGREP_APP_TOKEN" in names:
        return "done", "SEMGREP_APP_TOKEN is set"
    return "todo", "without it, make security uses Semgrep's open-source rules"


def run_semgrep(c: Context) -> None:
    c.ui.say("Sign in with GitHub, add this repo, and create a CI token.")
    c.ui.open_url(SEMGREP_URL)
    c.ui.say("Paste the token when gh asks for it (it isn't shown).")
    c.shell.call(["gh", "secret", "set", "SEMGREP_APP_TOKEN"])


# --- 6. Agents' GitHub App (optional) -------------------------------------------------------


AGENT_NAMES = ("claude", "antigravity", "junie")


def configured_bots(c: Context) -> list[str]:
    folder = c.config_dir()
    stems = [("shared App", "agent")] + [(name, f"agent-{name}") for name in AGENT_NAMES]
    return [
        label
        for label, stem in stems
        if (folder / f"{stem}.json").is_file() and (folder / f"{stem}.pem").is_file()
    ]


def agents_without_bot(c: Context) -> list[str]:
    bots = configured_bots(c)
    return [] if "shared App" in bots else [a for a in AGENT_NAMES if a not in bots]


def no_bot_warning(missing: list[str]) -> str:
    verb = "has" if len(missing) == 1 else "have"
    return f"{', '.join(missing)} {verb} no bot (add one, or a shared App, if you use it)"


def check_agent_app(c: Context) -> State:
    if (c.root / "src/app").is_dir():
        return "blocked", "after Bootstrap (its config folder uses the project name)"
    bots = configured_bots(c)
    if not bots:
        return "todo", "needed before agents build in parallel lanes"
    missing = agents_without_bot(c)
    return "done", "bots: " + ", ".join(bots) + ("; " + no_bot_warning(missing) if missing else "")


def newest_key() -> str:
    keys = sorted(
        (Path.home() / "Downloads").glob("*.private-key.pem"), key=lambda p: p.stat().st_mtime
    )
    return str(keys[-1]) if keys else ""


def write_private(path: Path, text: str) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(text)
    path.chmod(0o600)


def run_agent_app(c: Context) -> None:
    def mode(value: str) -> str | None:
        return None if value in ("shared", "per-agent") else "type shared or per-agent"

    def agents(value: str) -> str | None:
        names = [n.strip() for n in value.split(",") if n.strip()]
        unknown = [n for n in names if n not in AGENT_NAMES]
        if not names or unknown:
            return "choose from " + ", ".join(AGENT_NAMES)
        return None

    c.ui.say("One App for all agents is simplest. One App per agent shows each agent as")
    c.ui.say("its own bot on GitHub and lets you revoke one without the others.")
    if (
        c.ui.ask(
            "One App shared by all agents, or one per agent? (shared/per-agent)", "shared", mode
        )
        == "shared"
    ):
        create_app(c, None)
    else:
        chosen = c.ui.ask("Which agents? (comma-separated)", ",".join(AGENT_NAMES), agents)
        for agent in dict.fromkeys(n.strip() for n in chosen.split(",") if n.strip()):
            create_app(c, agent)
        missing = agents_without_bot(c)
        if missing:
            c.ui.say(no_bot_warning(missing) + ": its pushes would fail.")
    c.ui.say("PRs the agents open aren't yours, so make them need your approval:")
    c.ui.say("Settings -> Rules -> main -> Require approvals: 1, and keep every agents' App")
    c.ui.say("off the bypass list. (Or keep 0 approvals and treat your merge click as the gate.)")


def create_app(c: Context, agent: str | None) -> None:
    """Walk through creating one App and save its config; agent=None is the shared App."""
    project = c.project()
    # <owner>-<agent>, so its PRs show as e.g. jomaries777-claude[bot]. An org's repo
    # gets an App owned by the org, so it can be installed there.
    owner = c.full_name.split("/")[0] or "<username>"
    in_org = bool(c.repo.get("isInOrganization"))
    app_name = f"{owner}-{agent}" if agent else f"{owner}-agents"
    stem = f"agent-{agent}" if agent else "agent"
    c.ui.say(f"\n--- {app_name} ---")
    if len(app_name) > APP_NAME_LIMIT:
        c.ui.say(f"{app_name} is over GitHub's {APP_NAME_LIMIT} characters: use a shorter")
        c.ui.say("prefix, such as your initials, and keep the -<agent> ending.")
    c.ui.say(f"Already made {app_name} for another project? Then reuse it: on its page,")
    c.ui.say("Install App -> the gear -> add this repo, and generate a new private key.")
    c.ui.say("Otherwise, create the App in your browser with these settings:")
    for line in (
        f"  Name: {app_name}        Homepage URL: https://github.com/{c.full_name}",
        "  Webhook: untick Active",
        "  Repository permissions: Contents and Pull requests read/write; nothing else",
        "  Where can it be installed: Only on this account",
        f"GitHub shows its PRs and comments as {app_name.lower()}[bot]. If someone else",
        "already took the name, add a suffix; the bot is then named after that.",
        "Then: note the App ID, Generate a private key (.pem), and Install App on",
        "this repo only. The number at the end of the install page's URL is the",
        "installation ID.",
    ):
        c.ui.say(line)
    c.ui.open_url(ORG_APP_URL.format(org=owner) if in_org else NEW_APP_URL)

    def number(value: str) -> str | None:
        return None if DIGITS.fullmatch(value) else "digits only"

    def pem(value: str) -> str | None:
        return None if Path(value).expanduser().is_file() else "no such file"

    app_id = c.ui.ask("App ID", valid=number)
    installation_id = c.ui.ask("Installation ID", valid=number)
    key = Path(c.ui.ask("Downloaded .pem file", newest_key(), pem)).expanduser()

    folder = c.config_dir()
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    target = folder / f"{stem}.pem"
    shutil.move(key, target)
    target.chmod(0o600)
    config = {
        "app_id": app_id,
        "installation_id": installation_id,
        "key_path": f"~/.config/{project}/{stem}.pem",
    }
    write_private(folder / f"{stem}.json", json.dumps(config, indent=2) + "\n")
    c.ui.say(f"Saved {folder}/{stem}.json and {stem}.pem (private to you, never committed).")

    # Test exactly this bot: drop a token cached for earlier IDs, and ignore any
    # AGENT_BOT or AGENT_CONFIG set in the user's shell.
    agent_token.cache_path(c.root, folder / f"{stem}.json").unlink(missing_ok=True)
    env = {"AGENT_BOT": agent or "", "AGENT_CONFIG": ""}
    token = c.shell.out(["uv", "run", "-q", "scripts/agent_token.py"], env=env)
    if token and token.startswith("ghs_"):
        c.ui.say(f"Token check passed: {agent or 'the agents'} can push with this App.")
    else:
        c.ui.say("Token check: could not get a token. Check the IDs and that the App is installed.")


# --- 7. Deploys (optional) -------------------------------------------------------------------


def deploy_configured(c: Context) -> bool:
    return DEPLOY_MARKER not in (c.root / "scripts/deploy.sh").read_text()


def check_deploys(c: Context) -> State:
    if (c.shell.out(["gh", "variable", "get", "DEPLOY_ENABLED"]) or "").strip() == "true":
        return "done", "DEPLOY_ENABLED is true"
    if not deploy_configured(c):
        return "todo", "first put your deploy command in scripts/deploy.sh"
    return "todo", "environments and URLs, then DEPLOY_ENABLED=true"


def run_deploys(c: Context) -> None:
    if not deploy_configured(c):
        c.ui.say("scripts/deploy.sh still refuses to deploy. Put your real command in it")
        c.ui.say("(it receives staging|production and the folder holding the built wheel).")
        if c.ui.confirm("Open it in your editor now?", default=False):
            editor = shlex.split(os.environ.get("EDITOR") or "nano") or ["nano"]
            c.shell.call([*editor, "scripts/deploy.sh"])
        if not deploy_configured(c):
            c.ui.say("Deploys stay off. Run setup again after editing scripts/deploy.sh.")
            return

    if c.repo.get("visibility") == "PRIVATE":
        c.ui.say("This repo is private. On GitHub Free, production gets no required reviewer,")
        c.ui.say("so your tag push is the only release gate.")

    def https(value: str) -> str | None:
        return None if HTTPS_URL.fullmatch(value) else "use an https:// URL"

    staging = c.ui.ask("Staging URL (serves /health)", valid=https)
    production = c.ui.ask("Production URL (serves /health)", valid=https)

    base = f"repos/{c.full_name}/environments"
    if c.shell.out(["gh", "api", "-X", "PUT", f"{base}/staging"]) is None:
        c.ui.say("Could not create the staging environment (do you have admin rights?).")
        return
    user_id = (c.shell.out(["gh", "api", "user", "-q", ".id"]) or "").strip()
    prod = ["gh", "api", "-X", "PUT", f"{base}/production", "--input", "-"]
    reviewed = user_id.isdigit() and (
        c.shell.out(prod, stdin=json.dumps({"reviewers": [{"type": "User", "id": int(user_id)}]}))
        is not None
    )
    if not reviewed:
        c.ui.say("Production has no required reviewer (GitHub Free doesn't offer one on")
        c.ui.say("private repos, or your account couldn't be added).")
        if c.shell.out(prod, stdin="{}") is None:
            c.ui.say("Could not create the production environment (do you have admin rights?).")
            return
    c.shell.out(["gh", "variable", "set", "STAGING_URL", "--body", staging])
    c.shell.out(["gh", "variable", "set", "PROD_URL", "--body", production])
    if c.ui.confirm("Turn deploys on now (DEPLOY_ENABLED=true)?", default=reviewed):
        c.shell.out(["gh", "variable", "set", "DEPLOY_ENABLED", "--body", "true"])
        c.ui.say("Next: rehearse once (README Part D), then give Claude's App (or the shared")
        c.ui.say("one) the Actions read/write permission so its deploy tools work.")
    else:
        c.ui.say("DEPLOY_ENABLED stays off. Later: gh variable set DEPLOY_ENABLED --body true")


# --- the walk-through ---------------------------------------------------------------------------


@dataclass
class Step:
    title: str
    why: str
    check: Callable[[Context], State]
    run: Callable[[Context], None]
    optional: bool = False
    preview: Callable[[Context], list[str]] | None = None


STEPS = [
    Step(
        "Bootstrap",
        "Rename the package, install, run make test, apply GitHub settings.",
        check_bootstrap,
        run_bootstrap,
    ),
    Step(
        "Bootstrap pull request",
        "main only takes PRs: commit on a branch and open one.",
        check_bootstrap_pr,
        run_bootstrap_pr,
    ),
    Step(
        "Claude in GitHub",
        "Store CLAUDE_CODE_OAUTH_TOKEN with /install-github-app.",
        check_claude,
        run_claude,
    ),
    Step(
        "Semgrep token (optional)",
        "Use your Semgrep account in make security and CI.",
        check_semgrep,
        run_semgrep,
        optional=True,
    ),
    Step(
        "Agents' GitHub App (optional)",
        "Lanes push as an App with 1-hour tokens, not as you.",
        check_agent_app,
        run_agent_app,
        optional=True,
    ),
    Step(
        "Deploys (optional)",
        "Environments, URLs and DEPLOY_ENABLED for releases.",
        check_deploys,
        run_deploys,
        optional=True,
    ),
]
TOOLS_STEP = Step(
    "Tools",
    "git, gh, uv, gitleaks, Claude Code and Spec Kit, and gh login.",
    check_tools,
    run_tools,
    preview=preview_tools,
)
MARK = {"done": "[x]", "todo": "[ ]", "waiting": "[~]", "blocked": "[-]"}
LABEL = {"done": "done", "todo": "to do", "waiting": "waiting for you", "blocked": "later"}


def walk(step: Step, c: Context, check_only: bool, number: int) -> State:
    state, detail = step.check(c)
    c.ui.say(f"\n{number}. {step.title}: {LABEL[state]} ({detail})")
    if check_only or state in ("done", "blocked"):
        return state, detail
    c.ui.say(f"   {step.why}")
    commands = step.preview(c) if step.preview else []
    if commands:
        c.ui.say("   It will run:")
        for command in commands:
            c.ui.say(f"     {command}")
    if c.ui.confirm("   Do it now?", default=not step.optional):
        step.run(c)
        state, detail = step.check(c)
        c.ui.say(f"   -> {LABEL[state]} ({detail})")
    return state, detail


def main(
    argv: Sequence[str] | None = None,
    root: Path = ROOT,
    shell: Any = None,
    ui: UI | None = None,
) -> int:
    parser = argparse.ArgumentParser(prog="setup.sh", description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="report only; change nothing")
    args = parser.parse_args(argv)
    shell = shell or Shell(root)
    ui = ui or UI()
    c = Context(root=root, shell=shell, ui=ui)

    ui.say("Project setup. Each step says what it does and asks first; run this again any time.")
    results = [(TOOLS_STEP, walk(TOOLS_STEP, c, args.check, 1))]

    if not shell.has("gh") or shell.out(["gh", "auth", "status"]) is None:
        ui.say("\ngh isn't installed or logged in. Run: brew install gh && gh auth login")
        ui.say("then run setup again.")
        return 2
    fields = "nameWithOwner,visibility,isTemplate,isInOrganization"
    out = shell.out(["gh", "repo", "view", "--json", fields])
    if out is None:
        ui.say("\nThis folder isn't a GitHub repo gh can see. Create yours from the template:")
        ui.say(f"  gh repo create <name> --template {TEMPLATE} --public --clone")
        return 2
    c.repo = json.loads(out)
    if c.repo.get("isTemplate"):
        ui.say("\nThis is the template itself. Create your own repo from it, then run setup there:")
        ui.say(f"  gh repo create <name> --template {c.full_name} --public --clone")
        return 2

    for number, step in enumerate(STEPS, start=2):
        results.append((step, walk(step, c, args.check, number)))

    ui.say("\nSummary")
    for step, (state, detail) in results:
        ui.say(f"  {MARK[state]} {step.title}: {detail}")
    ui.say("\nNext: build your first feature with Spec Kit (README Part B).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
