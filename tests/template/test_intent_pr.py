"""scripts/intent_pr.py: intent file rules, dedupe and draft PRs (spec 001 US2, data-model.md)."""

import base64
import json
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

import pytest

from tests.conftest import ROOT, load_script

sys.path.insert(0, str(ROOT / "scripts"))  # intent_pr.py imports its sibling gh_cli
intent_pr = load_script("scripts/intent_pr.py")

ISSUE_URL = "https://github.com/me/demo/issues/12"
RUN_LINK = "https://github.com/me/demo/actions/runs/999"
PR_URL = "https://github.com/me/demo/pull/8"


def content(body: str = "Builds fail on Fridays.", source: str = ISSUE_URL) -> str:
    return f"""# Intent: faster builds

Source: {source}

## Problem
{body}
## Outcome
Builds take under 5 minutes.
## Users and systems affected
CI.
## Constraints
Weekends only.
## Out of scope
Runners.
## Open questions
None.
"""


def issue_source(**overrides: object) -> object:
    fields: dict[str, object] = {
        "kind": "issue", "ref": 12, "title": "Faster builds", "link": ISSUE_URL,
    }  # fmt: skip
    return intent_pr.IntentSource(**(fields | overrides))


def monitor_source() -> object:
    return intent_pr.IntentSource(
        kind="monitor", ref="ci_pass_rate_main", title="restore CI 2026-12-05", link=RUN_LINK
    )


class Gh:
    def __init__(
        self,
        open_prs: Sequence[dict[str, object]] = (),
        issue_state: str = "OPEN",
        branch_exists: bool = False,
        failing: Sequence[tuple[str, ...]] = (),
        later_prs: Sequence[dict[str, object]] | None = None,
        issue_view_raw: str | None = None,
    ) -> None:
        self.open_prs, self.issue_state = list(open_prs), issue_state
        self.branch_exists = branch_exists
        self.later_prs = None if later_prs is None else list(later_prs)
        self.issue_view_raw = issue_view_raw
        self.failing = [tuple(f) for f in failing]
        self.calls: list[list[str]] = []

    def __call__(self, cmd: Sequence[str]) -> str:
        cmd = list(cmd)
        self.calls.append(cmd)
        if any(tuple(cmd[: len(f)]) == f for f in self.failing):
            raise subprocess.CalledProcessError(1, cmd, stderr="HTTP 502")
        if is_pr_query(cmd):
            seen = len([c for c in self.calls if is_pr_query(c)])
            prs = self.later_prs if self.later_prs is not None and seen > 1 else self.open_prs
            return json.dumps([rest_pr(pr) for pr in prs])
        if cmd[:3] == ["gh", "issue", "view"]:
            if self.issue_view_raw is not None:
                return self.issue_view_raw
            return json.dumps({"state": self.issue_state, "title": "Faster builds",
                               "url": ISSUE_URL})  # fmt: skip
        if cmd[:3] == ["gh", "api", "repos/{owner}/{repo}/git/ref/heads/main"]:
            return "abc123\n"
        if cmd[:5] == ["gh", "api", "-X", "POST", "repos/{owner}/{repo}/git/refs"]:
            if self.branch_exists:
                self.branch_exists = False
                raise subprocess.CalledProcessError(
                    1, cmd, stderr="gh: Reference already exists (HTTP 422)"
                )
            return "{}"
        if cmd[:3] == ["gh", "pr", "create"]:
            return f"{PR_URL}\n"
        return ""

    def named(self, *prefix: str) -> list[list[str]]:
        return [c for c in self.calls if tuple(c[1 : 1 + len(prefix)]) == prefix]

    def writes(self) -> list[list[str]]:
        return [c for c in self.calls if c[1] == "api" and "-X" in c]

    def put_text(self) -> str:
        (put,) = self.named("api", "-X", "PUT")
        raw = next(a for a in put if a.startswith("content=")).removeprefix("content=")
        return base64.b64decode(raw).decode()


def rest_pr(pr: dict[str, object]) -> dict[str, object]:
    """A REST `pulls` entry; isCrossRepository True means its head is a fork."""
    head = "someone/demo" if pr.get("isCrossRepository") else "me/demo"
    return {
        "number": pr["number"],
        "html_url": pr["url"],
        "head": {"repo": {"full_name": head}},
        "base": {"repo": {"full_name": "me/demo"}},
    }


def is_pr_query(cmd: list[str]) -> bool:
    return cmd[:2] == ["gh", "api"] and cmd[2].startswith("repos/{owner}/{repo}/pulls?")


def option(call: list[str], name: str) -> str:
    return call[call.index(name) + 1]


# IntentFile.path: slug and fallback ------------------------------------------------------


@pytest.mark.parametrize(
    ("title", "slug"),
    [
        ("Faster builds", "faster-builds"),
        ("../../etc/passwd", "etc-passwd"),
        ("Fix: CI/CD on main!!", "fix-ci-cd-on-main"),
        ("Café ünïcode", "cafe-unicode"),
        ("a\x00b\x1bc", "a-b-c"),
    ],
)
def test_slugify(title: str, slug: str) -> None:
    assert intent_pr.slugify(title, "issue-1") == slug


def test_slugify_caps_at_60_without_trailing_hyphen() -> None:
    slug = intent_pr.slugify("word " * 40, "issue-1")
    assert len(slug) <= 60
    assert intent_pr.SLUG_RE.fullmatch(slug)


@pytest.mark.parametrize("title", ["", "!!!", "../", "日本語"])
def test_slugify_falls_back(title: str) -> None:
    assert intent_pr.slugify(title, "issue-12") == "issue-12"


def test_slug_fallbacks_per_kind() -> None:
    assert intent_pr.slug_for(issue_source(title="???")) == "issue-12"
    blank = intent_pr.IntentSource(kind="monitor", ref="ci_pass_rate_main", title="", link="x")
    assert intent_pr.slug_for(blank) == "monitor-ci-pass-rate-main"


# IntentFile.branch -------------------------------------------------------------------------


def test_branch_names() -> None:
    assert intent_pr.branch_for(issue_source()) == "intent/issue-12"
    assert intent_pr.branch_for(monitor_source()) == "intent/monitor-ci_pass_rate_main"


@pytest.mark.parametrize(
    ("kind", "ref"),
    [("issue", "12; rm"), ("issue", 0), ("monitor", "../main"), ("monitor", "A B"), ("pr", 1)],
)
def test_bad_kind_or_ref_is_refused(kind: str, ref: object) -> None:
    with pytest.raises(ValueError):
        intent_pr.IntentSource(kind=kind, ref=ref, title="t", link="x")


# IntentSource.title and IntentSource.body ------------------------------------------------


def test_title_drops_control_characters_and_caps_at_200() -> None:
    source = issue_source(title="Bad\x00\x1b[31m title‮\n" + "x" * 300)
    assert len(source.title) <= 200
    assert not any(ch in source.title for ch in "\x00\x1b‮\n")
    assert source.title.startswith("Bad[31m title")


def test_body_is_cut_at_20000_with_a_note() -> None:
    source = issue_source(body="y" * 25_000)
    assert len(source.body) <= 20_000
    assert source.body.rstrip().endswith(intent_pr.TRUNCATED_NOTE.strip())
    assert issue_source(body="short").body == "short"


# IntentFile.content: headings, size, Source line -----------------------------------------


def test_good_content_passes() -> None:
    intent_pr.validate(["intents/faster-builds.md"], "faster-builds", content(), issue_source())


def test_twenty_thousand_character_body_still_passes() -> None:
    source = issue_source(body="z" * 30_000)
    text = content(body=source.body)
    assert len(source.body) == 20_000
    intent_pr.validate(["intents/faster-builds.md"], "faster-builds", text, source)


@pytest.mark.parametrize(
    "broken",
    [
        content().replace("## Outcome\n", ""),  # missing heading
        content().replace("## Problem", "## Tmp").replace("## Outcome", "## Problem")
        .replace("## Tmp", "## Outcome"),  # out of order
        content(body="w" * 24_001),  # too long
        content().replace(f"Source: {ISSUE_URL}\n", ""),  # no Source line
        content(body="ping @alice"),  # live mention
        content(body="reported by OctoCat"),  # author handle
    ],
)  # fmt: skip
def test_bad_content_is_refused(broken: str) -> None:
    with pytest.raises(ValueError):
        intent_pr.validate(
            ["intents/faster-builds.md"], "faster-builds", broken, issue_source(author="octocat")
        )


# One changed file, inside intents/ -------------------------------------------------------


@pytest.mark.parametrize(
    "paths",
    [
        [],
        ["intents/faster-builds.md", "intents/other.md"],
        ["intents/faster-builds.md", ".github/workflows/ci.yml"],
        ["intents/../faster-builds.md"],
        ["/intents/faster-builds.md"],
        ["specs/faster-builds.md"],
    ],
)
def test_one_file_inside_intents(paths: list[str]) -> None:
    with pytest.raises(ValueError):
        intent_pr.validate(paths, "faster-builds", content(), issue_source())


def test_slug_must_be_safe() -> None:
    with pytest.raises(ValueError):
        intent_pr.validate(["intents/../x.md"], "../x", content(), issue_source())


# IntentSource.author and @mentions (R8) ---------------------------------------------------


def test_strip_author_is_case_insensitive_and_whole_word() -> None:
    text = "By @OctoCat and octocat, not octocat2 or my-octocat."
    assert intent_pr.strip_author(text, "octocat") == "By […] and […], not octocat2 or my-octocat."
    assert intent_pr.strip_author(text, None) == text


def test_strip_author_catches_spaced_and_dotted_spellings() -> None:
    text = "From john doe, John_Doe, john.doe and @john-doe; not johnny-doe."
    assert intent_pr.strip_author(text, "john-doe") == "From […], […], […] and […]; not johnny-doe."


def test_defuse_mentions() -> None:
    """R8: no `@name` is left that GitHub could render as a mention (lane 2 review L1)."""
    text = "cc @alice, @org/team, mail a@b.com, `@bob` already"
    assert intent_pr.defuse_mentions(text) == (
        "cc \uff20alice, \uff20org/team, mail a@b.com, `\uff20bob` already"
    )


@pytest.mark.parametrize("text", ["hi @alice` there", "`@alice and more", "`x @alice y`"])
def test_defuse_mentions_survives_backticks(text: str) -> None:
    defused = intent_pr.defuse_mentions(text)
    assert "@alice" not in defused
    assert intent_pr.MENTION_RE.search(defused) is None


def test_defusing_never_grows_the_text() -> None:
    """data-model.md IntentFile.content: room for a full 20,000-character body (review L2)."""
    source = issue_source(body="@ab " * 5_000)
    text = intent_pr.finalize(content(body=source.body), source)
    intent_pr.validate(["intents/faster-builds.md"], "faster-builds", text, source)


@pytest.mark.parametrize(
    ("title", "author", "slug"),
    [
        ("Request from john doe", "john-doe", "request-from"),
        ("alice: dark mode", "alice", "dark-mode"),
        ("alice", "alice", "issue-12"),
    ],
)
def test_slug_never_carries_the_author(title: str, author: str, slug: str) -> None:
    """Q3 / FR-017: the committed path and PR body never hold the handle (review M1)."""
    assert intent_pr.slug_for(issue_source(title=title, author=author)) == slug


def test_validate_refuses_author_in_slug() -> None:
    with pytest.raises(ValueError):
        intent_pr.validate(
            ["intents/alice-wants-dark-mode.md"],
            "alice-wants-dark-mode",
            content(),
            issue_source(author="alice"),
        )


def test_source_line_must_match_whole_link() -> None:
    """Nit: `Source: .../runs/999` must not satisfy the link `.../runs/99`."""
    short = issue_source(link=ISSUE_URL[:-1])
    with pytest.raises(ValueError):
        intent_pr.validate(["intents/faster-builds.md"], "faster-builds", content(), short)


def test_finalize_strips_defuses_and_adds_source() -> None:
    raw = content(body="octocat says @alice should fix it").replace(f"Source: {ISSUE_URL}\n", "")
    text = intent_pr.finalize(raw, issue_source(author="octocat"))
    assert "octocat" not in text.lower()
    assert "\uff20alice" in text and "@alice" not in text
    assert f"Source: {ISSUE_URL}" in text
    intent_pr.validate(["intents/a.md"], "a", text, issue_source(author="octocat"))


# open_or_update_intent_pr: draft PR and dedupe (R7) ---------------------------------------


def test_monitor_opens_a_draft_pr() -> None:
    gh = Gh()
    outcome = intent_pr.open_or_update_intent_pr(monitor_source(), content(source=RUN_LINK), gh)
    assert outcome == f"opened {PR_URL}"
    (ref,) = gh.named("api", "-X", "POST")
    assert "ref=refs/heads/intent/monitor-ci_pass_rate_main" in ref
    assert "sha=abc123" in ref
    (put,) = gh.named("api", "-X", "PUT")
    assert put[4] == "repos/{owner}/{repo}/contents/intents/restore-ci-2026-12-05.md"
    assert "branch=intent/monitor-ci_pass_rate_main" in put
    assert f"Source: {RUN_LINK}" in gh.put_text()
    (create,) = gh.named("pr", "create")
    assert "--draft" in create
    assert option(create, "--base") == "main"
    assert option(create, "--head") == "intent/monitor-ci_pass_rate_main"
    assert RUN_LINK in option(create, "--body")
    assert not gh.named("issue", "comment")


def test_monitor_comments_on_the_open_pr() -> None:
    gh = Gh(open_prs=[{"number": 8, "url": PR_URL}])
    outcome = intent_pr.open_or_update_intent_pr(monitor_source(), content(source=RUN_LINK), gh)
    assert outcome == f"commented {PR_URL}"
    (comment,) = gh.named("pr", "comment")
    assert comment[3] == PR_URL and RUN_LINK in option(comment, "--body")
    assert gh.writes() == [] and gh.named("pr", "create") == []


def test_fork_pr_on_the_same_branch_name_is_ignored() -> None:
    """Review H1: a fork's PR from `intent/monitor-…` is not ours; open our own."""
    gh = Gh(open_prs=[{"number": 9, "url": "https://fork/pull/9", "isCrossRepository": True}])
    outcome = intent_pr.open_or_update_intent_pr(monitor_source(), content(source=RUN_LINK), gh)
    assert outcome == f"opened {PR_URL}"
    assert gh.named("pr", "comment") == []
    (query,) = [c for c in gh.calls if is_pr_query(c)]
    assert query[2] == (
        "repos/{owner}/{repo}/pulls?state=open"
        "&head={owner}:intent/monitor-ci_pass_rate_main&per_page=100"
    )  # review N1: GitHub filters to this repo's branch, not a 30-row client-side list


def test_pr_opened_meanwhile_stops_the_branch_delete() -> None:
    """Review M2: re-check for an open PR before deleting a stale branch."""
    gh = Gh(branch_exists=True, later_prs=[{"number": 8, "url": PR_URL}])
    outcome = intent_pr.open_or_update_intent_pr(monitor_source(), content(source=RUN_LINK), gh)
    assert outcome == f"commented {PR_URL}"
    assert gh.named("api", "-X", "DELETE") == []
    assert gh.named("pr", "create") == []


def test_issue_with_open_pr_is_skipped() -> None:
    gh = Gh(open_prs=[{"number": 8, "url": PR_URL}])
    outcome = intent_pr.open_or_update_intent_pr(issue_source(), content(), gh)
    assert outcome.startswith("skipped:")
    assert gh.writes() == [] and gh.named("pr", "comment") == []


def test_issue_closed_meanwhile_pushes_nothing() -> None:
    gh = Gh(issue_state="CLOSED")
    outcome = intent_pr.open_or_update_intent_pr(issue_source(), content(), gh)
    assert outcome.startswith("skipped:") and "closed" in outcome
    assert gh.writes() == [] and gh.named("pr", "create") == []


def test_issue_pr_comments_on_the_issue_without_author() -> None:
    gh = Gh()
    source = issue_source(title="octocat wants faster builds", author="octocat")
    outcome = intent_pr.open_or_update_intent_pr(source, content(body="from octocat"), gh)
    assert outcome == f"opened {PR_URL}"
    (create,) = gh.named("pr", "create")
    assert "#12" in option(create, "--body")
    assert "octocat" not in " ".join(create).lower()
    assert "octocat" not in gh.put_text().lower()
    (comment,) = gh.named("issue", "comment")
    assert comment[3] == "12" and PR_URL in option(comment, "--body")


def test_stale_branch_is_replaced() -> None:
    gh = Gh(branch_exists=True)
    intent_pr.open_or_update_intent_pr(monitor_source(), content(source=RUN_LINK), gh)
    (delete,) = gh.named("api", "-X", "DELETE")
    assert delete[4] == "repos/{owner}/{repo}/git/refs/heads/intent/monitor-ci_pass_rate_main"
    assert len(gh.named("api", "-X", "POST")) == 2


def test_other_branch_errors_are_raised() -> None:
    gh = Gh(failing=[("gh", "api", "-X", "POST")])
    with pytest.raises(subprocess.CalledProcessError):
        intent_pr.open_or_update_intent_pr(monitor_source(), content(source=RUN_LINK), gh)
    assert gh.named("api", "-X", "DELETE") == []


def test_invalid_content_touches_nothing() -> None:
    gh = Gh()
    with pytest.raises(ValueError):
        intent_pr.open_or_update_intent_pr(issue_source(), "# Intent: no headings\n", gh)
    assert gh.calls == []


# publish CLI exit codes -------------------------------------------------------------------


def draft_dir(tmp_path: Path, files: dict[str, str]) -> Path:
    out = tmp_path / "draft"
    for rel, text in files.items():
        (out / rel).parent.mkdir(parents=True, exist_ok=True)
        (out / rel).write_text(text)
    return out


def publish(tmp_path: Path, gh: Gh, *extra: str, files: dict[str, str] | None = None) -> int:
    folder = draft_dir(tmp_path, files or {"intents/faster-builds.md": content()})
    args = ["publish", "--from", str(folder), "--slug", "faster-builds"]
    args += ["--branch", "intent/issue-12", "--source-kind", "issue", "--source-ref", "12"]
    return int(intent_pr.main([*args, *extra], runner=gh))


def test_publish_opens_pr_and_writes_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    output = tmp_path / "out"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    gh = Gh()
    assert publish(tmp_path, gh, "--author", "octocat") == 0
    assert gh.named("pr", "create")
    assert f"intent_pr={PR_URL}\n" in output.read_text()


def test_publish_refuses_extra_files(tmp_path: Path) -> None:
    gh = Gh()
    files = {"intents/faster-builds.md": content(), ".github/workflows/x.yml": "on: push"}
    assert publish(tmp_path, gh, files=files) == 1
    assert gh.writes() == []


def test_publish_refuses_symlinks(tmp_path: Path) -> None:
    folder = draft_dir(tmp_path, {})
    (folder / "intents").mkdir(parents=True)
    (folder / "intents/faster-builds.md").symlink_to(ROOT / "README.md")
    gh = Gh()
    args = ["publish", "--from", str(folder), "--slug", "faster-builds", "--branch",
            "intent/issue-12", "--source-kind", "issue", "--source-ref", "12"]  # fmt: skip
    assert intent_pr.main(args, runner=gh) == 1
    assert gh.writes() == []


def test_publish_refuses_bad_content(tmp_path: Path) -> None:
    gh = Gh()
    bad = {"intents/faster-builds.md": "# Intent: x\n"}
    assert publish(tmp_path, gh, files=bad) == 1
    assert gh.writes() == []


def test_publish_closed_issue_exits_zero_and_pushes_nothing(tmp_path: Path) -> None:
    gh = Gh(issue_state="CLOSED")
    assert publish(tmp_path, gh) == 0
    assert gh.writes() == [] and gh.named("pr", "create") == []


@pytest.mark.parametrize("raw", ["", "[]", "not json"])
def test_publish_odd_gh_output_exits_one(
    tmp_path: Path, raw: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Review L3: odd gh output fails cleanly, not with a traceback or "intent refused"."""
    gh = Gh(issue_view_raw=raw)
    assert publish(tmp_path, gh) == 1
    out = capsys.readouterr().out
    assert "unexpected gh output" in out and "intent refused" not in out
    assert gh.writes() == []


def test_publish_refuses_author_in_slug(tmp_path: Path) -> None:
    gh = Gh()
    files = {"intents/faster-builds.md": content()}
    assert publish(tmp_path, gh, "--author", "faster", files=files) == 1
    assert gh.writes() == []


def test_publish_gh_failure_exits_one(tmp_path: Path) -> None:
    gh = Gh(failing=[("gh", "pr", "create")])
    assert publish(tmp_path, gh) == 1


@pytest.mark.parametrize(
    "argv",
    [
        ["publish", "--from", ".", "--slug", "x", "--branch", "intent/issue-9",
         "--source-kind", "issue", "--source-ref", "12"],  # branch does not match ref
        ["publish", "--from", ".", "--slug", "../x", "--branch", "intent/issue-12",
         "--source-kind", "issue", "--source-ref", "12"],  # unsafe slug
        ["publish", "--from", ".", "--slug", "x", "--branch", "intent/issue-x",
         "--source-kind", "issue", "--source-ref", "x"],  # issue ref not a number
        ["publish", "--from", ".", "--slug", "x", "--branch", "intent/pr-1",
         "--source-kind", "pr", "--source-ref", "1"],  # unknown kind
        [],
    ],
)  # fmt: skip
def test_publish_bad_arguments_exit_two(argv: list[str]) -> None:
    gh = Gh()
    with pytest.raises(SystemExit) as stop:
        intent_pr.main(argv, runner=gh)
    assert stop.value.code == 2
    assert gh.calls == []


@pytest.mark.parametrize(
    "secret",
    [
        "ghp_" + "A" * 36,
        "ghs_" + "b" * 36,
        "github_pat_" + "C" * 40,
        "sk-ant-oat01-" + "d" * 40,
        "-----BEGIN OPENSSH PRIVATE KEY-----",
        "TOKEN_sk-ant-oat01-" + "e" * 40,  # re-check: glued to a word
        "xghs_" + "f" * 36,
    ],
)
def test_secret_shaped_text_is_refused(secret: str) -> None:
    """Lane 3 review H1: a hijacked drafter must not publish a token it read."""
    with pytest.raises(ValueError, match="secret"):
        intent_pr.validate(
            ["intents/faster-builds.md"], "faster-builds", content(body=secret), issue_source()
        )


def test_redact_secrets() -> None:
    text = "log: ghp_" + "A" * 36 + " and sk-ant-oat01-" + "b" * 30 + " end"
    redacted = intent_pr.redact_secrets(text)
    assert redacted == "log: [redacted secret] and [redacted secret] end"
    assert intent_pr.SECRET_RE.search(redacted) is None


PEM_BODY = "MIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcwggSjAgEAAoIBAQC7" * 3
KEY = "PRIVATE " + "KEY-----"  # split so secret scanners skip this fake key


def test_redact_secrets_removes_the_whole_private_key_block() -> None:
    """Security review: redacting only the BEGIN line left the key itself in the intent."""
    text = f"before\n-----BEGIN RSA {KEY}\n{PEM_BODY}\n{PEM_BODY}\n-----END RSA {KEY}\nafter"
    redacted = intent_pr.redact_secrets(text)
    assert redacted == "before\n[redacted secret]\nafter"


def test_redact_secrets_removes_a_truncated_private_key_to_the_end() -> None:
    text = f"see -----BEGIN OPENSSH {KEY}\n{PEM_BODY}\n{PEM_BODY}"
    assert intent_pr.redact_secrets(text) == "see [redacted secret]"


def test_secret_in_the_title_never_reaches_gh() -> None:
    """Security review: the PR title and commit message took the raw title."""
    token = "ghp_" + "A" * 36
    gh = Gh()
    intent_pr.open_or_update_intent_pr(
        issue_source(title=f"Leaked {token} in logs"), content(), gh, slug="leaked-token"
    )
    sent = json.dumps(gh.calls)
    assert token not in sent and token.lower() not in sent
    assert "[redacted secret]" in sent


def test_secret_in_the_title_stays_out_of_the_slug() -> None:
    token = "ghp_" + "A" * 36
    slug = intent_pr.slug_for(issue_source(title=f"Leaked {token} in logs"))
    assert "aaaaaaaaaa" not in slug
    assert slug == "leaked-redacted-secret-in-logs"
