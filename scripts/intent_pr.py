"""Turn a finding or an issue into a draft PR that adds one intents/<slug>.md.

The one place where outside text becomes a write-intent file (spec 001 US2/US3,
data-model.md IntentSource and IntentFile). Every PR:

- adds exactly one file, `intents/<slug>.md`, checked against the write-intent
  headings, a 24,000-character limit and a `Source:` line;
- has the issue author's login removed (also spelled with spaces, dots or
  underscores, and never in the slug) and every `@mention` defused by turning
  `@` into the full-width at sign U+FF20, which GitHub never links (Q3, R8);
- is opened as a DRAFT on a fixed branch (`intent/issue-<n>` or
  `intent/monitor-<metric>`), so the same source never gets two PRs (R7; PRs
  from forks that reuse the branch name are ignored), and
  a human clicks "Ready for review" to run CI and merges it (gate 1, R1);
- is written through the GitHub API (`gh api`), so no git credentials are
  needed and nothing outside the branch is touched.

Library: `open_or_update_intent_pr(source, content, runner)` (used by detect.py).
CLI:
    intent_pr.py publish --from DIR --slug SLUG --branch BRANCH \\
        --source-kind issue|monitor --source-ref N|METRIC [--author LOGIN]
DIR must hold exactly one file, intents/<slug>.md. Exit 0 (opened, commented or
skipped), 1 (refused or gh failed), 2 (bad arguments).
"""

import argparse
import base64
import json
import os
import re
import subprocess
import sys
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Literal

from gh_cli import Runner, run, run_json

BASE = "main"
SLUG_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
METRIC_RE = re.compile(r"[a-z0-9_]{1,50}")
MAX_SLUG, MAX_TITLE, MAX_BODY, MAX_CONTENT = 60, 200, 20_000, 24_000
TRUNCATED_NOTE = "\n\n> Truncated: the source text was longer than 20,000 characters.\n"
HEADINGS = (
    "## Problem",
    "## Outcome",
    "## Users and systems affected",
    "## Constraints",
    "## Out of scope",
    "## Open questions",
)
MENTION_RE = re.compile(r"(?<!\w)@(?=[A-Za-z0-9])")  # `@name`, but not `a@b.com`
SAFE_AT = "\uff20"  # full-width at sign: reads the same, never a mention, same length
REDACTED = "[…]"
SECRET_RE = re.compile(  # tokens a hijacked drafter could have read (lane 3 review H1)
    r"(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|sk-ant-[A-Za-z0-9_-]{20,})"
    # a private key: the whole block, or everything after BEGIN if it is cut off
    r"|(?s:-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z))"
)
API = "repos/{owner}/{repo}"  # gh fills these from GH_REPO or the checkout

Kind = Literal["issue", "monitor"]


def redact_secrets(text: str) -> str:
    """Replace anything shaped like a token or private key (an issue may quote a leak)."""
    return SECRET_RE.sub("[redacted secret]", text)


def clean_title(text: str) -> str:
    """One line, control and format characters removed, at most 200 characters."""
    kept = "".join(" " if ch in "\n\r\t" else ch for ch in text)
    kept = "".join(ch for ch in kept if unicodedata.category(ch) not in ("Cc", "Cf"))
    return " ".join(kept.split())[:MAX_TITLE]


def clip_body(text: str) -> str:
    """At most 20,000 characters; a cut body ends with a `> Truncated` note."""
    if len(text) <= MAX_BODY:
        return text
    return text[: MAX_BODY - len(TRUNCATED_NOTE)] + TRUNCATED_NOTE


@dataclass(frozen=True)
class IntentSource:
    kind: Kind
    ref: int | str
    title: str
    link: str
    body: str = ""
    author: str | None = None

    def __post_init__(self) -> None:
        if self.kind == "issue":
            if not (isinstance(self.ref, int) and self.ref > 0):
                raise ValueError(f"issue ref must be a positive number, got {self.ref!r}")
        elif self.kind == "monitor":
            if not (isinstance(self.ref, str) and METRIC_RE.fullmatch(self.ref)):
                raise ValueError(f"monitor ref must match {METRIC_RE.pattern}, got {self.ref!r}")
        else:
            raise ValueError(f"unknown source kind {self.kind!r}")
        object.__setattr__(self, "title", clean_title(self.title))
        object.__setattr__(self, "body", clip_body(self.body))


def slugify(text: str, fallback: str) -> str:
    """Lowercase ASCII letters, digits and single hyphens, at most 60 characters."""
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")
    slug = slug[:MAX_SLUG].rstrip("-")
    return slug or fallback


def author_words(author: str | None) -> str:
    """The author's login as slug words (`John_Doe` -> `john-doe`), or ""."""
    return slugify(author or "", "")


def slug_has_author(slug: str, author: str | None) -> bool:
    words = author_words(author)
    return bool(words) and re.search(rf"(?:^|-){re.escape(words)}(?:-|$)", slug) is not None


def slug_for(source: IntentSource) -> str:
    fallback = slugify(f"{source.kind}-{source.ref}", "intent")
    slug = slugify(redact_secrets(strip_author(source.title, source.author)), fallback)
    words = author_words(source.author)
    while slug_has_author(slug, source.author):
        slug = re.sub(rf"(?:^|-){re.escape(words)}(?=-|$)", "", slug).strip("-")
    return slug or fallback


def branch_for(source: IntentSource) -> str:
    return f"intent/{source.kind}-{source.ref}"


def strip_author(text: str, author: str | None) -> str:
    """Remove the author's login (with or without @), whole words, any case (Q3).

    `john-doe` also matches `john doe`, `john_doe` and `john.doe`. A short or
    common login (`go`) also removes that ordinary word: privacy wins.
    """
    if not author:
        return text
    parts = [re.escape(part) for part in author.split("-") if part]
    if not parts:
        return text
    login = r"[-_. ]?".join(parts)
    pattern = re.compile(rf"(?<![\w-])[@{SAFE_AT}]?{login}(?![\w-])", re.IGNORECASE)
    return pattern.sub(REDACTED, text)


def defuse_mentions(text: str) -> str:
    """Turn every `@name` into U+FF20 + `name`, so nothing in the PR notifies anyone (R8).

    Unlike wrapping in backticks, this cannot be undone by stray backticks in
    the source text, and it never makes the text longer.
    """
    return MENTION_RE.sub(SAFE_AT, text)


def finalize(content: str, source: IntentSource) -> str:
    """Strip the author, defuse mentions and make sure the `Source:` line is there."""
    text = defuse_mentions(strip_author(content, source.author))
    if not has_source_line(text, source.link):
        head, _, rest = text.partition("\n")
        text = f"{head}\n\nSource: {source.link}\n{rest}"
    return text


def has_source_line(text: str, link: str) -> bool:
    return f"Source: {link}" in (line.strip() for line in text.splitlines())


def check_paths(paths: Sequence[str], slug: str) -> None:
    """Exactly one changed path, `intents/<slug>.md`, inside intents/."""
    if not (SLUG_RE.fullmatch(slug) and len(slug) <= MAX_SLUG):
        raise ValueError(f"unsafe slug {slug!r}")
    expected = f"intents/{slug}.md"
    if list(paths) != [expected]:
        raise ValueError(f"expected exactly one file, {expected}; got {list(paths)}")
    parts = PurePosixPath(expected).parts
    if parts[0] != "intents" or ".." in parts or len(parts) != 2:
        raise ValueError(f"{expected} is not inside intents/")


def validate(paths: Sequence[str], slug: str, content: str, source: IntentSource) -> None:
    """data-model.md IntentFile rules; raises ValueError naming the first broken one."""
    check_paths(paths, slug)
    if slug_has_author(slug, source.author):
        raise ValueError("the slug holds the author's login")
    if len(content) > MAX_CONTENT:
        raise ValueError(f"intent is {len(content)} characters, over {MAX_CONTENT}")
    lines = content.splitlines()
    positions = []
    for heading in HEADINGS:
        if heading not in lines:
            raise ValueError(f"missing heading {heading!r}")
        positions.append(lines.index(heading))
    if positions != sorted(positions):
        raise ValueError("headings are out of order")
    if not has_source_line(content, source.link):
        raise ValueError(f"missing the line 'Source: {source.link}'")
    if source.author and strip_author(content, source.author) != content:
        raise ValueError("the author's login is still in the intent")
    if MENTION_RE.search(content):
        raise ValueError("a live @mention is still in the intent")
    if SECRET_RE.search(content):
        raise ValueError("the intent holds something shaped like a secret (token or key)")


def pr_body(path: str, source: IntentSource) -> str:
    origin = f"#{source.ref}" if source.kind == "issue" else f"the monitor run {source.link}"
    return (
        f"Adds `{path}`, drafted from {origin}.\n\n"
        "This is a draft, so CI has not run yet. Read the intent and edit it if needed, "
        "then click **Ready for review** to run CI. Merging it is gate 1; the next step "
        "is `/speckit-specify`. It never merges by itself.\n"
    )


class GhOutputError(Exception):
    """gh answered, but not with the shape we asked for."""


def open_pr_url(branch: str, runner: Runner) -> str | None:
    """Our open PR from `branch`, or None.

    GitHub filters by `head=<owner>:<branch>`, so PRs from forks that reuse the
    branch name never count, however many there are (no 30-row client-side list).
    """
    query = f"{API}/pulls?state=open&head={{owner}}:{branch}&per_page=100"
    prs = run_json(["gh", "api", query], runner) or []
    if not isinstance(prs, list) or not all(isinstance(pr, dict) for pr in prs):
        raise GhOutputError(f"gh api pulls returned {prs!r:.200}")
    ours = [
        pr
        for pr in prs
        if pr.get("html_url")
        and pr.get("head", {}).get("repo", {}).get("full_name")
        == pr.get("base", {}).get("repo", {}).get("full_name")
    ]
    return str(ours[0]["html_url"]) if ours else None


def issue_state(ref: int | str, runner: Runner, fields: str = "state") -> dict[str, str]:
    issue = run_json(["gh", "issue", "view", str(ref), "--json", fields], runner)
    if not isinstance(issue, dict) or "state" not in issue:
        raise GhOutputError(f"gh issue view returned {issue!r:.200}")
    return issue


def create_branch(branch: str, runner: Runner) -> str | None:
    """Start `branch` at main and return None. A stale one (no open PR uses it) is
    replaced; if a PR from it was opened meanwhile, return that PR's URL instead.
    """
    sha = runner(["gh", "api", f"{API}/git/ref/heads/{BASE}", "--jq", ".object.sha"]).strip()
    create = ["gh", "api", "-X", "POST", f"{API}/git/refs"]
    create += ["-f", f"ref=refs/heads/{branch}", "-f", f"sha={sha}"]
    try:
        runner(create)
    except subprocess.CalledProcessError as error:
        if "Reference already exists" not in (error.stderr or ""):
            raise
        meanwhile = open_pr_url(branch, runner)
        if meanwhile:
            return meanwhile
        runner(["gh", "api", "-X", "DELETE", f"{API}/git/refs/heads/{branch}"])
        runner(create)
    return None


def open_or_update_intent_pr(
    source: IntentSource, content: str, runner: Runner = run, slug: str | None = None
) -> str:
    """Return "opened <url>", "commented <url>" or "skipped: <reason>"."""
    slug = slug or slug_for(source)
    branch, path = branch_for(source), f"intents/{slug}.md"
    text = finalize(content, source)
    validate([path], slug, text, source)
    title = redact_secrets(defuse_mentions(strip_author(source.title, source.author))) or slug

    existing = open_pr_url(branch, runner)
    if existing:
        return already_open(existing, source, runner)
    if source.kind == "issue" and issue_state(source.ref, runner)["state"] != "OPEN":
        return f"skipped: issue #{source.ref} is closed"

    meanwhile = create_branch(branch, runner)
    if meanwhile:
        return already_open(meanwhile, source, runner)
    encoded = base64.b64encode(text.encode()).decode()
    runner(
        ["gh", "api", "-X", "PUT", f"{API}/contents/{path}",
         "-f", f"message=intent: {title}", "-f", f"content={encoded}", "-f", f"branch={branch}"]
    )  # fmt: skip
    url = runner(
        ["gh", "pr", "create", "--draft", "--base", BASE, "--head", branch,
         "--title", f"intent: {title}", "--body", pr_body(path, source)]
    ).strip()  # fmt: skip
    if source.kind == "issue":
        runner(["gh", "issue", "comment", str(source.ref), "--body", f"Intent PR: {url}"])
    return f"opened {url}"


def already_open(url: str, source: IntentSource, runner: Runner) -> str:
    if source.kind == "monitor":
        runner(["gh", "pr", "comment", url, "--body", f"Still breaching. Source: {source.link}"])
        return f"commented {url}"
    return f"skipped: an intent PR is already open, {url}"


def collect(folder: Path) -> dict[str, str]:
    """Every file under `folder` as {relative posix path: text}; links are refused."""
    files: dict[str, str] = {}
    for path in sorted(folder.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"{path.relative_to(folder)} is a link")
        if path.is_file():
            files[path.relative_to(folder).as_posix()] = path.read_text()
    return files


def run_link() -> str:
    server = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
    repo, run_id = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_RUN_ID")
    if not (repo and run_id):
        return "a local run (no GITHUB_RUN_ID)"
    return f"{server}/{repo}/actions/runs/{run_id}"


def heading_title(text: str) -> str:
    first = text.splitlines()[0] if text else ""
    return first.removeprefix("# Intent:").strip()


def publish(args: argparse.Namespace, runner: Runner) -> str:
    files = collect(args.source_dir)
    check_paths(list(files), args.slug)
    text = files[f"intents/{args.slug}.md"]
    if args.source_kind == "issue":
        issue = issue_state(args.source_ref, runner, fields="state,title,url")
        if issue["state"] != "OPEN":
            return f"skipped: issue #{args.source_ref} is closed"
        source = IntentSource("issue", args.source_ref, issue["title"], issue["url"],
                              author=args.author)  # fmt: skip
    else:
        source = IntentSource("monitor", args.source_ref, heading_title(text), run_link())
    return open_or_update_intent_pr(source, text, runner, slug=args.slug)


def parse(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    pub = sub.add_parser("publish", help="validate DIR's one intent file and open a draft PR")
    pub.add_argument("--from", dest="source_dir", type=Path, required=True)
    pub.add_argument("--slug", required=True)
    pub.add_argument("--branch", required=True)
    pub.add_argument("--source-kind", choices=("issue", "monitor"), required=True)
    pub.add_argument("--source-ref", required=True)
    pub.add_argument("--author")
    args = parser.parse_args(argv)
    if args.source_kind == "issue":
        if not args.source_ref.isdigit() or int(args.source_ref) < 1:
            parser.error("--source-ref must be an issue number for --source-kind issue")
        args.source_ref = int(args.source_ref)
    elif not METRIC_RE.fullmatch(args.source_ref):
        parser.error(f"--source-ref must match {METRIC_RE.pattern} for --source-kind monitor")
    if not (SLUG_RE.fullmatch(args.slug) and len(args.slug) <= MAX_SLUG):
        parser.error(f"--slug must match {SLUG_RE.pattern}, at most {MAX_SLUG} characters")
    if args.branch != f"intent/{args.source_kind}-{args.source_ref}":
        parser.error(f"--branch must be intent/{args.source_kind}-{args.source_ref}")
    return args


def main(argv: Sequence[str] | None = None, runner: Runner = run) -> int:
    args = parse(argv)
    try:
        outcome = publish(args, runner)
    except (GhOutputError, json.JSONDecodeError, KeyError, TypeError) as error:
        print(f"::error::unexpected gh output: {error}")
        return 1
    except ValueError as error:
        print(f"::error::intent refused: {error}")
        return 1
    except subprocess.CalledProcessError as error:
        print(f"::error::gh failed: {' '.join(map(str, error.cmd[:3]))}")
        return 1
    if outcome.startswith("skipped"):
        print(f"::notice::{outcome}")
        return 0
    print(outcome)
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with Path(output).open("a") as out:
            out.write(f"intent_pr={outcome.split(' ', 1)[1]}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
