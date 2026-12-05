"""Acceptance-criteria gate for specs/*/spec.md.

Always fails when a spec has no [abuse] acceptance criterion, or has a Status
line this script does not know. Fails when an AC-NNN has no tests/acceptance
test and its spec's Status is Done (or the spec has no Status line). While a
spec is Draft, Approved or Building, its untested criteria are only listed,
so the spec PR and the lane PRs can merge before the last lane adds the tests.

Run from the repo root (`make acceptance` does this first).
"""

import re
import sys
from pathlib import Path

SPEC_ID = re.compile(r"AC-\d{3}")
TEST_ID = re.compile(r"ac_\d{3}")
# Matches Spec Kit's "**Status**: Draft" and "Status: **APPROVED — gate 1**".
STATUS = re.compile(r"^[*_\s]*Status[*_]*\s*:[*_\s]*([A-Za-z]+)", re.MULTILINE | re.IGNORECASE)
IN_PROGRESS = ("draft", "approved", "building")
DONE = "done"


def check(root: Path) -> tuple[list[str], list[str], int]:
    """Return (errors, pending notes, number of acceptance criteria) for the repo at root."""
    errors: list[str] = []
    required: set[str] = set()
    in_progress: dict[str, set[str]] = {}
    for spec in sorted(root.glob("specs/*/spec.md")):
        name = str(spec.relative_to(root))
        text = spec.read_text(encoding="utf-8")
        if "[abuse]" not in text:
            errors.append(f"{name}: no [abuse] acceptance criterion (see spec-policy skill)")
        ids = set(SPEC_ID.findall(text))
        match = STATUS.search(text)
        status = match.group(1).lower() if match else DONE
        if status in IN_PROGRESS:
            in_progress[f"{name} (Status: {status.capitalize()})"] = ids
        else:
            required.update(ids)
            if status != DONE:
                errors.append(
                    f"{name}: unknown Status {match.group(1) if match else ''!r}; "
                    "use Draft, Approved, Building or Done"
                )

    tested = {
        match.upper().replace("_", "-")
        for path in root.glob("tests/acceptance/**/*.py")
        for match in TEST_ID.findall(path.read_text(encoding="utf-8"))
    }
    missing = sorted(required - tested)
    if missing:
        errors.append(f"No acceptance test for: {', '.join(missing)}")
    pending = [
        f"{name}: no acceptance test yet for {', '.join(sorted(ids - tested))}"
        " (required once its Status is Done)"
        for name, ids in in_progress.items()
        if ids - tested
    ]
    return errors, pending, len(required.union(*in_progress.values()))


def main(root: Path = Path()) -> int:
    errors, pending, count = check(root)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    if pending:
        print("\n".join(pending))
        print(f"{count} acceptance criteria; specs not yet Done may still miss tests.")
        return 0
    print(f"All {count} acceptance criteria have tests.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
