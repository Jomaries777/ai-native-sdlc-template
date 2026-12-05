"""AC-012 [abuse]: a label from an account without write access writes nothing."""

from collections.abc import Callable
from pathlib import Path

import pytest
from issue_helpers import ACTOR, chain, scenario


@pytest.mark.acceptance
@pytest.mark.parametrize(("permission", "role"), [("read", "read"), ("read", "triage"),
                                                  ("none", "none")])  # fmt: skip
def test_ac_012_non_writer_label_ignored(
    tmp_path: Path,
    fake_gh: Callable[..., Path],
    gh_calls: Callable[[Path], list[list[str]]],
    git_repo: Callable[..., Path],
    permission: str,
    role: str,
) -> None:
    log = fake_gh(scenario(permission=permission, role=role))
    flow = chain(tmp_path, git_repo)

    result = flow.run()

    assert result.returncode == 0, result.stdout + result.stderr
    assert flow.outputs["skip"] == "true"
    assert "::notice::" in result.stdout
    assert not (flow.out / "issue.md").exists()
    assert gh_calls(log) == [["api", f"repos/{{owner}}/{{repo}}/collaborators/{ACTOR}/permission"]]
