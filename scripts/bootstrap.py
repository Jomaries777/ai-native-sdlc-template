"""Bootstrap a repository created from ai-native-sdlc-template.

Run it through `scripts/bootstrap.sh <new-name> [--skip-github] [--dry-run] [--force]`.

1. Renames the placeholder package `app` to <new-name> (idempotent).
2. Locks and installs dependencies, installs pre-commit hooks, runs `make test`.
3. Applies GitHub settings that templates don't copy (idempotent): the
   `ui-approved`, `intent`, `indicators`, `drill` and `monitor` labels, the
   `main` ruleset with required checks, Dependabot alerts, and CodeQL default setup when the
   repository is public.
"""

import argparse
import json
import keyword
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

PLACEHOLDER = "app"
NAME = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")
MAX_NAME = 50
REQUIRED_CHECKS = ["lint", "unit", "acceptance", "security", "ui-review"]
LABELS = (
    ("ui-approved", "0E8A16", "UI screenshots reviewed against their mocks"),
    ("intent", "5319E7", "Turn this issue into an intent PR"),  # spec 001: issue-to-intent.yml
    ("indicators", "1D76DB", "Weekly SDLC indicators report"),  # spec 001: indicators.yml
    ("drill", "B60205", "Weekly staging rollback drill failed"),  # spec 001: rollback-drill.yml
    ("monitor", "FBCA04", "CI pass rate dropped below its baseline"),  # spec 001: monitor.yml
)
# GitHub's answer when rulesets aren't available (a private repo on GitHub Free).
# Users see "GitHub Pro", organizations "GitHub Team".
NO_RULESETS = "Upgrade to GitHub"
ROOT = Path(__file__).resolve().parents[1]

# Files that hold the placeholder name, and how to rewrite each one.
WORD = re.compile(rf"\b{PLACEHOLDER}\b")

Runner = Callable[[Sequence[str], str | None], str]


def run(cmd: Sequence[str], stdin: str | None = None) -> str:
    """Run a command, fail loudly, and return its stdout."""
    return subprocess.run(list(cmd), input=stdin, capture_output=True, text=True, check=True).stdout


def validate_name(name: str) -> str:
    """Return the Python package name for a project name, or raise ValueError.

    Example:
        >>> validate_name("budget-cli")
        'budget_cli'
    """
    if len(name) > MAX_NAME or not NAME.fullmatch(name):
        raise ValueError(
            f"invalid name {name!r}: use lowercase letters, digits and single hyphens, "
            f"starting with a letter, at most {MAX_NAME} characters"
        )
    package = name.replace("-", "_")
    if keyword.iskeyword(package) or package in sys.stdlib_module_names:
        raise ValueError(f"invalid name {name!r}: {package!r} is a Python keyword or module")
    return package


def rename(root: Path, name: str, dry_run: bool = False) -> list[str]:
    """Replace the placeholder package with `name`. Return what changed (or would)."""
    package = validate_name(name)
    if package == PLACEHOLDER:
        return []
    edits: list[tuple[Path, str]] = []

    pyproject = root / "pyproject.toml"
    text = pyproject.read_text()
    new = re.sub(rf'^name = "{PLACEHOLDER}"$', f'name = "{name}"', text, flags=re.M)
    new = re.sub(
        rf'^{PLACEHOLDER} = "{PLACEHOLDER}\.cli:main"$',
        f'{name} = "{package}.cli:main"',
        new,
        flags=re.M,
    )
    edits.append((pyproject, new))

    for relative, old, replacement in (
        ("CLAUDE.md", f"# {PLACEHOLDER}\n", f"# {name}\n"),
        (
            ".claude/claude-security-guidance.md",
            f"# Security guidance for {PLACEHOLDER}\n",
            f"# Security guidance for {name}\n",
        ),
    ):
        path = root / relative
        text = path.read_text()
        if text.startswith(old):
            edits.append((path, replacement + text[len(old) :]))

    old_dir, new_dir = root / "src" / PLACEHOLDER, root / "src" / package
    # Word rewrites run once, while src/app still exists: on a re-run the repo
    # may already hold code where "app" means something else.
    if old_dir.is_dir():
        word_files = [
            *sorted((root / "tests/unit").rglob("*.py")),
            root / "evals/_example/check.sh",
            *sorted(old_dir.rglob("*.py")),
        ]
        for path in word_files:
            if path.exists():
                edits.append((path, WORD.sub(package, path.read_text())))

    changed = [str(p.relative_to(root)) for p, new in edits if p.read_text() != new]
    readme = root / "README.md"
    if old_dir.is_dir():
        changed += [f"src/{PLACEHOLDER} -> src/{package}", "README.md"]
    if dry_run:
        return changed

    for path, new in edits:
        if path.read_text() != new:
            path.write_text(new)
    if old_dir.is_dir():
        shutil.move(old_dir, new_dir)
        # Keep the setup and Spec Kit guide; only the title becomes the project's.
        _, _, rest = readme.read_text().partition("\n")
        readme.write_text(f"# {name}\n{rest}")
    return changed


def ruleset_body() -> dict[str, Any]:
    """The `main` branch ruleset (guide Part 3, Step 3)."""
    return {
        "name": "main",
        "target": "branch",
        "enforcement": "active",
        "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
        "rules": [
            {
                "type": "pull_request",
                "parameters": {
                    "required_approving_review_count": 0,
                    "dismiss_stale_reviews_on_push": False,
                    "require_code_owner_review": False,
                    "require_last_push_approval": False,
                    "required_review_thread_resolution": False,
                },
            },
            {
                "type": "required_status_checks",
                "parameters": {
                    "strict_required_status_checks_policy": False,
                    "required_status_checks": [{"context": c} for c in REQUIRED_CHECKS],
                },
            },
            {"type": "non_fast_forward"},
            {"type": "deletion"},
        ],
    }


def repo_info(runner: Runner = run) -> dict[str, Any]:
    out = runner(["gh", "repo", "view", "--json", "nameWithOwner,visibility,isTemplate"], None)
    info: dict[str, Any] = json.loads(out)
    return info


OWNER = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")


def set_codeowners(root: Path, owner: str, dry_run: bool = False) -> bool:
    """Point every CODEOWNERS rule at @owner. Return True when the file changes."""
    if not OWNER.fullmatch(owner):
        raise ValueError(f"unexpected GitHub owner name {owner!r}")
    path = root / ".github/CODEOWNERS"
    if not path.exists():
        return False
    text = path.read_text()
    new = re.sub(r"(?m)^(/\S+\s+)@\S+.*$", rf"\g<1>@{owner}", text)
    if new != text and not dry_run:
        path.write_text(new)
    return new != text


def apply_github(repo: dict[str, Any], runner: Runner = run, dry_run: bool = False) -> list[str]:
    """Apply repository settings. Return a description of each change."""
    full = repo["nameWithOwner"]
    try:
        rulesets = json.loads(runner(["gh", "api", f"repos/{full}/rulesets"], None) or "[]")
    except subprocess.CalledProcessError as error:
        if NO_RULESETS not in (error.stderr or ""):
            raise
        rulesets = None
    existing = next((r["id"] for r in rulesets or [] if r.get("name") == "main"), None)
    body = json.dumps(ruleset_body())
    steps: list[tuple[str, list[str], str | None]] = [
        (
            f"label {name}",
            [
                "gh",
                "label",
                "create",
                name,
                "--color",
                color,
                "--description",
                description,
                "--force",
                "--repo",
                full,
            ],
            None,
        )
        for name, color, description in LABELS
    ]
    if rulesets is not None:
        steps.append(
            (
                "ruleset main: " + ("updated" if existing else "created"),
                ["gh", "api", "-X", "PUT", f"repos/{full}/rulesets/{existing}", "--input", "-"]
                if existing
                else ["gh", "api", "-X", "POST", f"repos/{full}/rulesets", "--input", "-"],
                body,
            )
        )
    steps += [
        (
            "Dependabot alerts on",
            ["gh", "api", "-X", "PUT", f"repos/{full}/vulnerability-alerts"],
            None,
        ),
    ]
    if repo.get("visibility") == "PUBLIC":
        steps.append(
            (
                "CodeQL default setup on",
                [
                    "gh",
                    "api",
                    "-X",
                    "PATCH",
                    f"repos/{full}/code-scanning/default-setup",
                    "-f",
                    "state=configured",
                ],
                None,
            )
        )
    for _, cmd, stdin in steps:
        if not dry_run:
            runner(cmd, stdin)
    done = [label for label, _, _ in steps]
    if rulesets is None:
        done.append(
            "ruleset main: skipped (private repos on GitHub Free have no rulesets; "
            "make the repo public or upgrade, then re-run)"
        )
    return done


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="bootstrap.sh", description=__doc__.splitlines()[0])
    parser.add_argument("name", help="new project name, e.g. budget-cli")
    parser.add_argument("--skip-github", action="store_true", help="only rename and install")
    parser.add_argument("--dry-run", action="store_true", help="show changes, change nothing")
    parser.add_argument("--force", action="store_true", help="allow renaming the template itself")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None, root: Path = ROOT, runner: Runner = run) -> int:
    args = parse_args(argv)
    try:
        validate_name(args.name)
    except ValueError as error:
        print(f"bootstrap: {error}", file=sys.stderr)
        return 2

    repo: dict[str, Any] | None = None
    if not args.skip_github:
        if shutil.which("gh") is None:
            print(
                "bootstrap: gh is missing. Install: brew install gh && gh auth login",
                file=sys.stderr,
            )
            return 1
        repo = repo_info(runner)
        if repo.get("isTemplate") and args.name != PLACEHOLDER and not args.force:
            print(
                "bootstrap: this is the template repository itself. Use 'Use this template' "
                "on GitHub first, or pass --force.",
                file=sys.stderr,
            )
            return 2

    prefix = "would change" if args.dry_run else "changed"
    for item in rename(root, args.name, dry_run=args.dry_run) or ["nothing to rename"]:
        print(f"{prefix}: {item}")

    if not args.dry_run:
        for cmd in (
            ["uv", "lock"],
            ["uv", "sync", "--all-groups"],
            ["uv", "run", "pre-commit", "install"],
            ["make", "test"],
        ):
            print("$ " + " ".join(cmd))
            runner(cmd, None)

    if repo is not None:
        owner = repo["nameWithOwner"].split("/", 1)[0]
        if set_codeowners(root, owner, dry_run=args.dry_run):
            print(f"{prefix}: .github/CODEOWNERS -> @{owner}")
        for item in apply_github(repo, runner, dry_run=args.dry_run):
            print(f"github ({repo['nameWithOwner']}): {item}")

    print("Done. Next: SETUP.md step 2 (commit on a branch) and step 3 (/install-github-app).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
