"""AC-009: relabelling an issue whose intent PR is open opens no second PR."""

from collections.abc import Callable
from pathlib import Path

import pytest
from issue_helpers import chain, scenario, writes


@pytest.mark.acceptance
def test_ac_009_relabel_no_duplicate(
    tmp_path: Path,
    fake_gh: Callable[..., Path],
    gh_calls: Callable[[Path], list[list[str]]],
    git_repo: Callable[..., Path],
) -> None:
    log = fake_gh(scenario(pr_open=True))
    flow = chain(tmp_path, git_repo)

    result = flow.run()

    assert result.returncode == 0, result.stdout + result.stderr
    assert flow.outputs["skip"] == "true"
    assert "::notice::" in result.stdout
    assert writes(gh_calls(log)) == []
    assert not (flow.out / "issue.md").exists()
