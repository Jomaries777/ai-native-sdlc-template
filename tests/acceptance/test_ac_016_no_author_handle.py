"""AC-016: the intent links the issue by number and never carries the author's handle."""

from collections.abc import Callable
from pathlib import Path

import pytest
from issue_helpers import AUTHOR, ISSUE_URL, chain, option, scenario, written_files

BODY = f"""Hi, @{AUTHOR} here. {AUTHOR} thinks builds are slow; cc @alice and @{AUTHOR.upper()}.
"""


@pytest.mark.acceptance
def test_ac_016_no_author_handle(
    tmp_path: Path,
    fake_gh: Callable[..., Path],
    gh_calls: Callable[[Path], list[list[str]]],
    git_repo: Callable[..., Path],
) -> None:
    log = fake_gh(scenario(title=f"{AUTHOR}: faster builds", body=BODY))
    flow = chain(tmp_path, git_repo)

    result = flow.run()

    assert result.returncode == 0, result.stdout + result.stderr
    calls = gh_calls(log)
    ((path, text),) = written_files(calls).items()
    (create,) = [c for c in calls if c[:2] == ["pr", "create"]]
    published = " ".join([path, text, *create]).lower()
    assert AUTHOR not in published
    assert f"Source: {ISSUE_URL}" in text.splitlines()
    assert "#12" in option(create, "--body")
    assert "@alice" not in text  # other mentions are defused
