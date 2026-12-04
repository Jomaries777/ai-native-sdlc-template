"""Smoke test after a build or deploy (guide Part 7, Step 3).

    uv run python scripts/smoke.py --url https://example.org   # <url>/health answers 200
    uv run python scripts/smoke.py --wheel dist/app-0.1.0-py3-none-any.whl

--url retries for about a minute. --wheel installs the wheel into a fresh
virtual environment and runs its console script with --version, for a CLI
with no server. Exits 0 when healthy.
"""

import argparse
import subprocess
import sys
import tempfile
import time
import tomllib
import urllib.request
from collections.abc import Callable, Sequence
from pathlib import Path
from urllib.error import URLError

ROOT = Path(__file__).resolve().parents[1]


def check_url(
    url: str,
    attempts: int = 10,
    delay: float = 6.0,
    opener: Callable[[str, float], int] | None = None,
) -> bool:
    """True once <url>/health returns 200."""
    if not url.startswith(("https://", "http://")):
        raise ValueError(f"not an http(s) URL: {url!r}")
    health = url.rstrip("/") + "/health"

    def default_open(target: str, timeout: float) -> int:
        with urllib.request.urlopen(target, timeout=timeout) as response:  # noqa: S310
            status: int = response.status
            return status

    open_url = opener or default_open
    for attempt in range(1, attempts + 1):
        try:
            if open_url(health, 5.0) == 200:
                print("healthy")
                return True
        except (URLError, OSError, ValueError) as error:
            print(f"attempt {attempt}: {error}")
        if attempt < attempts:
            time.sleep(delay)
    return False


def console_script(root: Path = ROOT) -> str:
    with (root / "pyproject.toml").open("rb") as f:
        scripts: dict[str, str] = tomllib.load(f)["project"]["scripts"]
    return next(iter(scripts))


def check_wheel(wheel: Path, script: str) -> bool:
    """Install the wheel in a clean venv and run `<script> --version`."""
    with tempfile.TemporaryDirectory() as tmp:
        venv = Path(tmp) / "venv"
        subprocess.run(["uv", "venv", "--quiet", str(venv)], check=True)
        python = venv / "bin" / "python"
        subprocess.run(
            ["uv", "pip", "install", "--quiet", "--python", str(python), str(wheel)], check=True
        )
        result = subprocess.run(
            [str(venv / "bin" / script), "--version"], capture_output=True, text=True, check=False
        )
    print(result.stdout.strip() or result.stderr.strip())
    return result.returncode == 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--url", help="base URL of the deployed app")
    target.add_argument("--wheel", type=Path, help="built wheel to install and run")
    args = parser.parse_args(argv)
    ok = check_url(args.url) if args.url else check_wheel(args.wheel, console_script())
    if not ok:
        print("smoke test failed", file=sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
