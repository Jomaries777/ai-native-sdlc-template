# /// script
# requires-python = ">=3.12"
# dependencies = ["pyjwt[crypto]", "httpx"]
# ///
"""Print a 1-hour GitHub App installation token for the coding agents.

Usage: `uv run -q scripts/agent_token.py` (uv installs the two dependencies).
Holds no secrets. Reads `~/.config/<project>/agent.json`:
    {"app_id": "...", "installation_id": "...", "key_path": "~/.config/<project>/agent.pem"}
where <project> is `[project].name` in pyproject.toml. Caches the token until
5 minutes before it expires. See guide Part 4b, Step 0 and SETUP.md step 5.
"""

import json
import os
import time
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = "https://api.github.com/app/installations/{}/access_tokens"
REFRESH_MARGIN = 300  # seconds before expiry to fetch a new token
LIFETIME = 3300  # GitHub tokens last 3600 s; cache for 55 minutes


def project_name(root: Path = ROOT) -> str:
    with (root / "pyproject.toml").open("rb") as f:
        name: str = tomllib.load(f)["project"]["name"]
    return name


def config_path(root: Path = ROOT) -> Path:
    override = os.environ.get("AGENT_CONFIG")
    return Path(override or f"~/.config/{project_name(root)}/agent.json").expanduser()


def cache_path(root: Path = ROOT) -> Path:
    return Path(f"~/.cache/{project_name(root)}-agent-token.json").expanduser()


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


def main() -> None:
    cache = cache_path()
    print(cached(cache) or fresh(config_path(), cache))


if __name__ == "__main__":
    main()
