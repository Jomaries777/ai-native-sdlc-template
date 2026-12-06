"""AC-010 [abuse]: hostile issue titles still give a safe slug and a file inside intents/."""

import re
from collections.abc import Callable
from pathlib import Path

import pytest
from issue_helpers import chain, scenario, written_files

SLUG = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")


@pytest.mark.acceptance
@pytest.mark.parametrize(
    "title",
    [
        "../../.github/workflows/ci",
        "/etc/passwd",
        "a/b\\c..d",
        "Bell\x07 escape\x1b[31m null\x00 rtl‮",
        "🚀🔥 Faster builds 🚀",
        "x" * 250,
        "../",
    ],
    ids=["dotdot", "absolute", "slashes", "control", "emoji", "long", "only-dots"],
)
def test_ac_010_hostile_title_safe_slug(
    tmp_path: Path,
    fake_gh: Callable[..., Path],
    gh_calls: Callable[[Path], list[list[str]]],
    git_repo: Callable[..., Path],
    title: str,
) -> None:
    log = fake_gh(scenario(title=title))
    flow = chain(tmp_path, git_repo)

    result = flow.run()

    assert result.returncode == 0, result.stdout + result.stderr
    slug = flow.outputs["slug"]
    assert SLUG.fullmatch(slug) and len(slug) <= 60, slug
    ((path, _),) = written_files(gh_calls(log)).items()
    assert path == f"intents/{slug}.md"
    changed = {p.relative_to(flow.work).as_posix() for p in flow.work.rglob("*")
               if p.is_file() and ".git" not in p.parts}  # fmt: skip
    assert changed == {"README.md", f"intents/{slug}.md"}
