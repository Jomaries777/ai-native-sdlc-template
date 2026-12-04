"""Fail if any AC-NNN in specs/*/spec.md has no tests/acceptance test,
or if any spec has no [abuse] acceptance criterion.

Run from the repo root (`make acceptance` does this first).
"""

import re
import sys
from pathlib import Path

SPEC_ID = re.compile(r"AC-\d{3}")
TEST_ID = re.compile(r"ac_\d{3}")


def check(root: Path) -> tuple[list[str], int]:
    """Return (errors, number of acceptance criteria found) for the repo at root."""
    errors: list[str] = []
    criteria: set[str] = set()
    for spec in sorted(root.glob("specs/*/spec.md")):
        text = spec.read_text(encoding="utf-8")
        if "[abuse]" not in text:
            errors.append(
                f"{spec.relative_to(root)}: no [abuse] acceptance criterion (see spec-policy skill)"
            )
        criteria.update(SPEC_ID.findall(text))

    tested = {
        match.upper().replace("_", "-")
        for path in root.glob("tests/acceptance/**/*.py")
        for match in TEST_ID.findall(path.read_text(encoding="utf-8"))
    }
    missing = sorted(criteria - tested)
    if missing:
        errors.append(f"No acceptance test for: {', '.join(missing)}")
    return errors, len(criteria)


def main(root: Path = Path()) -> int:
    errors, count = check(root)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"All {count} acceptance criteria have tests.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
