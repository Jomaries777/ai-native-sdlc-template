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
# Spec Kit's "**Status**: Draft" or "Status: **APPROVED — gate 1**", at column 0
# in the header (before the first "## " heading), so body text never counts.
STATUS = re.compile(r"^[*_]*Status[*_]*[ \t]*:[ \t]*(.*)$", re.MULTILINE | re.IGNORECASE)
FIRST_SECTION = re.compile(r"^## ", re.MULTILINE)
WORD = re.compile(r"[A-Za-z]+")
IN_PROGRESS = ("draft", "approved", "building")
DONE = "done"


def status_of(text: str) -> str | None:
    """Return the header's Status value without markdown emphasis, or None if absent."""
    header = FIRST_SECTION.split(text, maxsplit=1)[0]
    match = STATUS.search(header)
    return match.group(1).strip(" \t*_") if match else None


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
        value = status_of(text)
        word = WORD.match(value) if value is not None else None
        status = DONE if value is None else word.group(0).lower() if word else value
        if status in IN_PROGRESS:
            in_progress[f"{name} (Status: {status.capitalize()})"] = ids
        else:
            required.update(ids)
            if status != DONE:
                errors.append(
                    f"{name}: unknown Status {value!r}; use Draft, Approved, Building or Done"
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
