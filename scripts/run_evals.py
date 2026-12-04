"""Run the eval set: each evals/<NNN-name>/ holds task.md (the prompt) and check.sh.

For every eval, create a throwaway git worktree from --base (default HEAD), run
`claude -p "<task.md>"` there with edits allowed, then run check.sh in it.
check.sh exits 0 when the result is right. Prints pass/fail per eval and the
pass rate, and exits 1 when the pass rate is below --threshold (default 80%).
Folders starting with "_" or "." are skipped (e.g. evals/_example/).

Usage: uv run python scripts/run_evals.py [--base REF] [--threshold 0.8] [--only NAME]
"""

import argparse
import subprocess
import sys
import tempfile
from collections.abc import Callable, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALLOWED_TOOLS = "Read,Grep,Glob,Edit,Write,Bash(make test),Bash(uv run pytest:*)"
TIMEOUT = 15 * 60  # seconds per Claude run

# (command, cwd, timeout) -> exit code
Runner = Callable[[Sequence[str], Path, int], int]


def run(cmd: Sequence[str], cwd: Path, timeout: int) -> int:
    try:
        return subprocess.run(list(cmd), cwd=cwd, timeout=timeout, check=False).returncode
    except subprocess.TimeoutExpired:
        print(f"  timed out after {timeout}s: {cmd[0]}")
        return 124


def find_evals(evals_dir: Path, only: str | None = None) -> list[Path]:
    """Eval folders that have both task.md and check.sh, in name order."""
    found = []
    for folder in sorted(p for p in evals_dir.glob("*") if p.is_dir()):
        if folder.name.startswith(("_", ".")) or (only and folder.name != only):
            continue
        if (folder / "task.md").is_file() and (folder / "check.sh").is_file():
            found.append(folder)
    return found


def run_eval(folder: Path, base: str, repo: Path, runner: Runner = run) -> bool:
    """Run one eval in a fresh worktree; True when check.sh passes."""
    task = (folder / "task.md").read_text()
    with tempfile.TemporaryDirectory(prefix=f"eval-{folder.name}-") as tmp:
        worktree = Path(tmp) / "wt"
        if runner(["git", "worktree", "add", "--detach", str(worktree), base], repo, 120):
            print(f"  could not create a worktree from {base}")
            return False
        try:
            runner(["uv", "sync", "--all-groups", "--quiet"], worktree, 600)
            claude = ["claude", "-p", task, "--permission-mode", "acceptEdits"]
            runner([*claude, "--allowedTools", ALLOWED_TOOLS], worktree, TIMEOUT)
            return runner(["bash", str(folder.resolve() / "check.sh")], worktree, 600) == 0
        finally:
            runner(["git", "worktree", "remove", "--force", str(worktree)], repo, 120)


def main(argv: Sequence[str] | None = None, repo: Path = ROOT, runner: Runner = run) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", default="HEAD", help="git ref to start each eval from")
    parser.add_argument("--threshold", type=float, default=0.8, help="minimum pass rate")
    parser.add_argument("--only", help="run a single eval folder by name")
    args = parser.parse_args(argv)

    evals = find_evals(repo / "evals", args.only)
    if not evals:
        print("No evals yet. Add evals/<NNN-name>/task.md and check.sh (see evals/README.md).")
        return 0

    passed = 0
    for folder in evals:
        ok = run_eval(folder, args.base, repo, runner)
        passed += ok
        print(f"{'PASS' if ok else 'FAIL'}  {folder.name}")
    rate = passed / len(evals)
    print(f"Pass rate: {passed}/{len(evals)} = {rate:.0%} (threshold {args.threshold:.0%})")
    return 0 if rate >= args.threshold else 1


if __name__ == "__main__":
    sys.exit(main())
