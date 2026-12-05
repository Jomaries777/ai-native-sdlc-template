"""Deploy tools for Claude Code: one tool per action and environment (guide Part 8, Gap 9).

| Tool                  | Environment         | Permission (.claude/settings.json) |
| status(env)           | staging, production | allow                              |
| deploy_staging(tag)   | staging             | allow                              |
| rollback_production   | production          | ask                                |
| deploy_production     | production          | does not exist: only your tag push |

Every call runs `gh` with a fresh token from the agents' GitHub App
(scripts/agent_token.py), so run history shows the bot, never you.
Registered in .mcp.json; run with `uv run --with "mcp>=2,<3" tools/deploy_mcp.py`.
"""

import os
import re
import subprocess
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
TAG = re.compile(r"^v\d+\.\d+\.\d+(-rc\d+)?$")
WORKFLOWS = {"staging": ["deploy-staging.yml"], "production": ["release.yml", "rollback.yml"]}

Gh = Callable[[Sequence[str]], str]


def agent_token() -> str:
    out = subprocess.run(
        ["uv", "run", "-q", str(ROOT / "scripts/agent_token.py")],
        capture_output=True,
        text=True,
        check=True,
        # Claude Code calls these tools: always Claude's own bot (or the shared one),
        # whatever AGENT_BOT or AGENT_CONFIG the shell happens to have.
        env={
            **{k: v for k, v in os.environ.items() if k != "AGENT_CONFIG"},
            "AGENT_BOT": "claude",
        },
    )
    return out.stdout.strip()


def gh(args: Sequence[str]) -> str:
    """Run gh as the agents' GitHub App."""
    env = {**os.environ, "GH_TOKEN": agent_token()}
    return subprocess.run(
        ["gh", *args], capture_output=True, text=True, check=True, env=env, cwd=ROOT
    ).stdout


def status(env: str, run_gh: Gh = gh) -> str:
    """Last 3 deploy runs and their results for 'staging' or 'production'."""
    if env not in WORKFLOWS:
        return "env must be staging or production"
    return "\n".join(
        f"## {workflow}\n" + run_gh(["run", "list", "--workflow", workflow, "--limit", "3"])
        for workflow in WORKFLOWS[env]
    )


def deploy_staging(tag: str, run_gh: Gh = gh) -> str:
    """Deploy an existing release tag to staging, then smoke-test it."""
    if not TAG.fullmatch(tag):
        return "invalid tag: expected vX.Y.Z or vX.Y.Z-rcN"
    return run_gh(["workflow", "run", "deploy-staging.yml", "-f", f"tag={tag}"]) or (
        f"Started deploy-staging.yml for {tag}. Check progress with status('staging')."
    )


def rollback_production(tag: str, run_gh: Gh = gh) -> str:
    """Redeploy a previous, known-good release tag to production."""
    if not TAG.fullmatch(tag):
        return "invalid tag: expected vX.Y.Z or vX.Y.Z-rcN"
    args = ["workflow", "run", "rollback.yml", "-f", f"tag={tag}", "-f", "target=production"]
    return run_gh(args) or (
        f"Started rollback.yml to {tag}. Check progress with status('production')."
    )


def build_server() -> Any:
    from mcp.server.mcpserver import MCPServer  # mcp 2.x

    server = MCPServer("deploy")

    # Thin wrappers expose only the documented argument, never the gh runner.
    @server.tool(name="status", description=status.__doc__)
    def _status(env: str) -> str:
        return status(env)

    @server.tool(name="deploy_staging", description=deploy_staging.__doc__)
    def _deploy_staging(tag: str) -> str:
        return deploy_staging(tag)

    @server.tool(name="rollback_production", description=rollback_production.__doc__)
    def _rollback_production(tag: str) -> str:
        return rollback_production(tag)

    return server


if __name__ == "__main__":
    build_server().run()
