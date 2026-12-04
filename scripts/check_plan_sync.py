"""Pre-commit hook: fail when src/ changes without a plan.md change in the same commit.

Skip it for a tiny fix with `SKIP=plan-sync git commit ...`.
"""

import subprocess
import sys


def staged_files() -> list[str]:
    """Return the paths staged for the next commit."""
    out = subprocess.run(
        ["git", "diff", "--cached", "--name-only"], capture_output=True, text=True, check=True
    ).stdout
    return out.split()


def needs_plan_update(files: list[str]) -> bool:
    """True when code under src/ changed but no plan.md did."""
    code = any(f.startswith("src/") for f in files)
    plan = any(f.endswith("plan.md") for f in files)
    return code and not plan


def main() -> int:
    if needs_plan_update(staged_files()):
        print(
            "src/ changed but no plan.md changed. Update the plan, "
            "or run with SKIP=plan-sync for a tiny fix.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
