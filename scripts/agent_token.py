# /// script
# requires-python = ">=3.12"
# dependencies = ["pyjwt[crypto]", "httpx"]
# ///
"""Print a 1-hour GitHub App installation token for the coding agents.

Usage: `uv run -q scripts/agent_token.py` (uv installs the two dependencies).
Holds no secrets. Reads `~/.config/<project>/agent.json`:
    {"app_id": "...", "installation_id": "...", "key_path": "~/.config/<project>/agent.pem"}
where <project> is `[project].name` in pyproject.toml.

One bot per agent (optional): `AGENT_BOT=claude uv run -q scripts/agent_token.py`
reads `agent-claude.json` instead, if it exists, and falls back to the shared
`agent.json` if not. `AGENT_CONFIG=<path>` overrides both.

Each config has its own cache, holding the token until 5 minutes before it
expires. See guide Part 4b, Step 0 and SETUP.md step 5.
"""

import hashlib
import json
import os
import re
import time
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = "https://api.github.com/app/installations/{}/access_tokens"
REFRESH_MARGIN = 300  # seconds before expiry to fetch a new token
LIFETIME = 3300  # GitHub tokens last 3600 s; cache for 55 minutes
BOT_NAME = re.compile(r"^[a-z][a-z0-9]{0,30}$")


def project_name(root: Path = ROOT) -> str:
    with (root / "pyproject.toml").open("rb") as f:
        name: str = tomllib.load(f)["project"]["name"]
    return name


def config_dir(root: Path = ROOT) -> Path:
    return Path(f"~/.config/{project_name(root)}").expanduser()


def config_path(root: Path = ROOT) -> Path:
    """AGENT_CONFIG, else this agent's own bot (AGENT_BOT=<name>), else the shared one."""
    override = os.environ.get("AGENT_CONFIG")
    if override:
        return Path(override).expanduser()
    agent = os.environ.get("AGENT_BOT", "")
    if agent and not BOT_NAME.fullmatch(agent):
        raise SystemExit(
            f"agent_token: AGENT_BOT must be a lowercase name like claude, not {agent!r}"
        )
    own = config_dir(root) / f"agent-{agent}.json"
    return own if agent and own.is_file() else config_dir(root) / "agent.json"


def cache_path(root: Path = ROOT, config: Path | None = None) -> Path:
    """One cache per config, so one bot never pushes with another bot's token."""
    config = config or config_path(root)
    name = config.stem
    if config.parent != config_dir(root):  # an AGENT_CONFIG override
        name += "-" + hashlib.sha256(str(config.resolve()).encode()).hexdigest()[:8]
    return Path(f"~/.cache/{project_name(root)}-{name}-token.json").expanduser()


def cached(cache: Path, now: float | None = None) -> str | None:
    """Return the cached token if it is valid for at least 5 more minutes."""
    now = time.time() if now is None else now
    try:
        data = json.loads(cache.read_text())
        token: str = data["token"]
        return token if data["expires"] - now > REFRESH_MARGIN else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def fresh(config: Path, cache: Path) -> str:
    """Exchange the App's key for a new installation token and cache it."""
    import httpx
    import jwt

    cfg = json.loads(config.read_text())
    key = Path(cfg["key_path"]).expanduser().read_text()
    now = int(time.time())
    app_jwt = jwt.encode(
        {"iat": now - 60, "exp": now + 540, "iss": cfg["app_id"]}, key, algorithm="RS256"
    )
    response = httpx.post(
        API.format(cfg["installation_id"]),
        headers={"Authorization": f"Bearer {app_jwt}", "Accept": "application/vnd.github+json"},
        timeout=10,
    )
    response.raise_for_status()
    token: str = response.json()["token"]
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps({"token": token, "expires": now + LIFETIME}))
    cache.chmod(0o600)
    return token


def main(root: Path = ROOT) -> None:
    config = config_path(root)
    if not config.is_file():
        bot = os.environ.get("AGENT_BOT", "")
        tried = f"agent-{bot}.json or agent.json in {config.parent}" if bot else str(config)
        if os.environ.get("AGENT_CONFIG"):
            tried = str(config)
        raise SystemExit(
            f"agent_token: no App config ({tried}). Create the agents' GitHub App with "
            "scripts/setup.sh, or by hand (SETUP.md step 5)."
        )
    cache = cache_path(root, config)
    print(cached(cache) or fresh(config, cache))


if __name__ == "__main__":
    main()
