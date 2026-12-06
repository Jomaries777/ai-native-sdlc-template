"""Weekly SDLC indicators report (spec 001-playbook-gaps, US4, guide Part 8 Gap 4).

    python3 scripts/indicators.py [--end YYYY-MM-DD] [--dry-run]

Builds the six-row weekly report (Plan, Design, PR, CI, Deploy, Incident) for the
7 UTC days ending on `--end` inclusive (default: most recent Friday before the run,
UTC), writes the markdown table to stdout and `$GITHUB_STEP_SUMMARY`, and (unless
`--dry-run`) opens or updates this week's `indicators` issue while closing older ones.
Failing sources become `unavailable` and exit 0.
"""

import argparse
import os
import re
import statistics
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path, PurePosixPath
from typing import Any

from gh_cli import Runner, close_issues_with_label, run, run_json

LABEL, IDLE, NA, LIMIT = "indicators", "no activity", "unavailable", 200
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ISSUE_NUM_RE = re.compile(r"/issues/(\d+)\s*$")
JsonList = Sequence[Mapping[str, Any]] | None


@dataclass(frozen=True)
class Feature:
    name: str
    intent_added: datetime | None = None
    spec_added: datetime | None = None
    tasks_added: datetime | None = None
    spec_commits: tuple[datetime, ...] = ()


@dataclass(frozen=True)
class SpecsHistory:
    features: tuple[Feature, ...] = ()
    loose_intents: tuple[datetime, ...] = ()


@dataclass(frozen=True)
class Row:
    name: str
    values: Sequence[tuple[str, str]]
    source: str


@dataclass(frozen=True)
class IndicatorsReport:
    window_end: date
    rows: Sequence[Row]


def median(items: Sequence[float]) -> float | None:
    """Median of `items`, or `None` if empty. Example: ``median([5.0, 2.0]) == 3.5``."""
    return float(statistics.median(items)) if items else None


def parse_end(raw: str) -> date:
    """Parse `YYYY-MM-DD` strictly or raise `ValueError`. Example: ``parse_end('2026-12-05')``."""
    if not DATE_RE.match(raw):
        raise ValueError(f"expected YYYY-MM-DD, got {raw!r}")
    return date.fromisoformat(raw)


def week_window(end: date) -> tuple[datetime, datetime]:
    """Return `[start, finish)` for 7 UTC days to `end`. Example: ``week_window(date.today())``."""
    finish = datetime.combine(end + timedelta(days=1), time.min, tzinfo=UTC)
    return finish - timedelta(days=7), finish


def acceptance_window(end: date) -> tuple[datetime, datetime]:
    """Return `[start, finish)` 4-8w before end. Example: ``acceptance_window(date.today())``."""
    _, finish = week_window(end)
    return finish - timedelta(weeks=8), finish - timedelta(weeks=4)


def _parse_iso(stamp: Any) -> datetime:
    if not isinstance(stamp, str):
        raise TypeError(f"expected ISO timestamp string, got {type(stamp).__name__}")
    dt = datetime.fromisoformat(stamp)
    if dt.tzinfo is None:
        raise ValueError(f"missing timezone in {stamp!r}")
    return dt.astimezone(UTC)


def _is_int(val: Any) -> bool:
    return isinstance(val, int) and not isinstance(val, bool)


def _checked(items: JsonList, pred: Callable[[Mapping[str, Any]], bool]) -> JsonList:
    return items if items is not None and all(pred(x) for x in items) else None


def _valid_merged_pr(pr: Mapping[str, Any]) -> bool:
    files = pr.get("files")
    if not isinstance(files, list) or not all(
        isinstance(f, Mapping) and isinstance(f.get("path"), str) for f in files
    ):
        return False
    try:
        _parse_iso(pr["createdAt"])
        _parse_iso(pr["mergedAt"])
    except (KeyError, TypeError, ValueError):
        return False
    return True


def _valid_run(run_item: Mapping[str, Any]) -> bool:
    conc = run_item.get("conclusion")
    return (
        (conc is None or isinstance(conc, str))
        and isinstance(run_item.get("status", "completed"), str)
        and isinstance(run_item.get("displayTitle", ""), str)
    )


def _valid_issue(issue: Mapping[str, Any]) -> bool:
    return (
        isinstance(issue.get("title"), str)
        and _is_int(issue.get("number", 0))
        and isinstance(issue.get("state", ""), str)
    )


def _is_loose_intent(parts: tuple[str, ...]) -> bool:
    is_md = len(parts) == 2 and parts[0] == "intents" and parts[1].endswith(".md")
    return is_md and parts[1].lower() != "readme.md"


def _apply_log_line(
    line: str,
    stamp: datetime,
    added: dict[str, datetime],
    commits: dict[str, list[datetime]],
    deleted_intents: list[datetime],
) -> None:
    cols = line.split("\t")
    code = cols[0]
    if code == "A" and len(cols) >= 2:
        added[cols[1]] = stamp
        commits.setdefault(cols[1], []).append(stamp)
    elif code.startswith("M") and len(cols) >= 2:
        commits.setdefault(cols[1], []).append(stamp)
    elif code.startswith("R") and len(cols) >= 3:
        added[cols[2]] = added.pop(cols[1], stamp)
        commits[cols[2]] = commits.pop(cols[1], []) + ([] if code == "R100" else [stamp])
    elif code == "D" and len(cols) >= 2:
        dropped = added.pop(cols[1], None)
        if dropped is not None and _is_loose_intent(PurePosixPath(cols[1]).parts):
            deleted_intents.append(dropped)
        commits.pop(cols[1], None)


def read_history(repo: Path, runner: Runner = run) -> SpecsHistory:
    """Read `specs/` and `intents/` git history. Example: ``read_history(Path('.'))``."""
    status = runner(["git", "-C", str(repo), "status", "--porcelain=v2", "--branch"])
    if "# branch.oid (initial)" in status:
        return SpecsHistory()
    out = runner(
        ["git", "-C", str(repo), "log", "--first-parent", "-m", "--reverse", "-M",
         "--name-status", "--format=COMMIT:%cI", "--", "intents", "specs"]
    )  # fmt: skip
    added: dict[str, datetime] = {}
    commits: dict[str, list[datetime]] = {}
    deleted_intents: list[datetime] = []
    stamp: datetime | None = None
    for raw in out.splitlines():
        if raw.startswith("COMMIT:"):
            stamp = _parse_iso(raw.removeprefix("COMMIT:").strip())
        elif raw.strip() and stamp is not None:
            _apply_log_line(raw.strip(), stamp, added, commits, deleted_intents)
    by_parts = {p: PurePosixPath(p).parts for p in added}
    names = sorted({pts[1] for pts in by_parts.values() if len(pts) >= 3 and pts[0] == "specs"})
    features = tuple(
        Feature(n, added.get(f"specs/{n}/intent.md"), added.get(f"specs/{n}/spec.md"),
                added.get(f"specs/{n}/tasks.md"), tuple(commits.get(f"specs/{n}/spec.md", ())))
        for n in names
    )  # fmt: skip
    live_loose = [added[p] for p in sorted(by_parts) if _is_loose_intent(by_parts[p])]
    loose = tuple(sorted([*deleted_intents, *live_loose]))
    return SpecsHistory(features=features, loose_intents=loose)


def _fmt_median(items: Sequence[float]) -> str:
    med = median(items)
    return f"{med:.1f}" if med is not None else IDLE


def _is_intent_pr(pr: Mapping[str, Any]) -> bool:
    files = pr.get("files")
    return isinstance(files, list) and any(
        isinstance(f, Mapping)
        and isinstance(f.get("path"), str)
        and _is_loose_intent(PurePosixPath(f["path"]).parts)
        for f in files
    )


def _safe_pr_median(prs: JsonList) -> str:
    if prs is None:
        return NA
    try:
        secs = [
            (_parse_iso(p["mergedAt"]) - _parse_iso(p["createdAt"])).total_seconds() for p in prs
        ]
    except (KeyError, TypeError, ValueError):
        return NA
    return _fmt_median([s / 3600.0 for s in secs])


def plan_row(history: SpecsHistory | None, merged_prs: JsonList, end: date) -> Row:
    """Build Plan row from history and PRs. Example: ``plan_row(None, None, date.today())``."""
    start, finish = week_window(end)
    acc_start, acc_end = acceptance_window(end)
    acc_end_day = (acc_end - timedelta(days=1)).date()
    acc_label = f"intent acceptance (4-8w, {acc_start.date()}..{acc_end_day})"
    if history is None:
        merged_val, acc_val = NA, NA
    else:
        intents = [f.intent_added for f in history.features if f.intent_added]
        intents += list(history.loose_intents)
        merged_val = str(sum(1 for t in intents if start <= t < finish))
        mature = [
            f for f in history.features if f.intent_added and acc_start <= f.intent_added < acc_end
        ]
        total = len(mature) + sum(1 for t in history.loose_intents if acc_start <= t < acc_end)
        accepted = sum(1 for f in mature if f.spec_added is not None)
        acc_val = f"{round(100 * accepted / total)}%" if total else IDLE
    prs = _checked(merged_prs, _valid_merged_pr)
    intent_prs = None if prs is None else [p for p in prs if _is_intent_pr(p)]
    vals = [("intents merged", merged_val), ("median h intent PR", _safe_pr_median(intent_prs)),
            (acc_label, acc_val)]  # fmt: skip
    return Row("Plan", vals, "specs/ and intents/ git log, gh pr list")


def design_row(history: SpecsHistory | None, end: date) -> Row:
    """Build Design row from `specs/` history. Example: ``design_row(None, date.today())``."""
    if history is None:
        vals = [NA, NA, NA]
    else:
        start, finish = week_window(end)
        specs = [f for f in history.features if f.spec_added and start <= f.spec_added < finish]
        lead = [(f.spec_added - f.intent_added).total_seconds() / 86400.0
                for f in specs if f.spec_added and f.intent_added]  # fmt: skip
        rework = sum(
            1 for f in history.features if f.tasks_added
            for c in f.spec_commits if start <= c < finish and c > f.tasks_added
        )  # fmt: skip
        vals = [str(len(specs)), _fmt_median(lead), str(rework)]
    labels = ("specs merged", "median d intent->spec", "rework commits")
    return Row("Design", list(zip(labels, vals, strict=True)), "specs/ git log")


def pr_row(merged_prs: JsonList, open_prs: JsonList) -> Row:
    """Build the PR row (merged, median hours, open now). Example: ``pr_row([], [])``."""
    prs = _checked(merged_prs, _valid_merged_pr)
    opened = _checked(open_prs, lambda p: _is_int(p.get("number")))
    merged_val = NA if prs is None else str(len(prs))
    open_val = NA if opened is None else str(len(opened))
    vals = [("merged", merged_val), ("median h open->merge", _safe_pr_median(prs)),
            ("open now", open_val)]  # fmt: skip
    return Row("PR", vals, "gh pr list")


def ci_row(runs: JsonList) -> Row:
    """Build the CI row (runs on main, pass rate). Example: ``ci_row([])``."""
    valid = _checked(runs, _valid_run)
    if valid is None:
        vals = (NA, NA)
    else:
        completed = [r for r in valid if r.get("status", "completed") == "completed"]
        passed = sum(1 for r in completed if r.get("conclusion") == "success")
        rate = f"{round(100 * passed / len(completed))}%" if completed else IDLE
        vals = (str(len(valid)), rate)
    return Row("CI", [("runs on main", vals[0]), ("pass rate", vals[1])], "gh run list (ci.yml)")


def _latest_drill(drills: JsonList) -> str:
    valid = _checked(drills, _valid_run)
    if valid is None:
        return NA
    try:
        ordered = sorted(valid, key=lambda r: _parse_iso(r["createdAt"]), reverse=True)
    except (KeyError, TypeError, ValueError):
        return NA
    conclusions = (
        str(r["conclusion"])
        for r in ordered
        if r.get("status", "completed") == "completed" and r.get("conclusion")
    )
    return next(conclusions, IDLE)


def deploy_row(releases: JsonList, staging: JsonList, drills: JsonList) -> Row:
    """Build Deploy row from workflow runs. Example: ``deploy_row([], [], [])``."""
    valid_rel = _checked(releases, _valid_run)
    valid_stg = _checked(staging, _valid_run)
    if valid_rel is None:
        rel_ok, rel_fail = NA, NA
    else:
        rel_ok = str(sum(1 for r in valid_rel if r.get("conclusion") == "success"))
        failed = {"failure", "timed_out", "startup_failure"}
        rel_fail = str(sum(1 for r in valid_rel if r.get("conclusion") in failed))
    staging_val = NA if valid_stg is None else str(len(valid_stg))
    vals = [("releases ok", rel_ok), ("releases failed", rel_fail),
            ("staging deploys", staging_val), ("last drill", _latest_drill(drills))]  # fmt: skip
    return Row("Deploy", vals, "gh run list (release, deploy-staging, rollback-drill)")


def incident_row(issues: JsonList, rollbacks: JsonList) -> Row:
    """Build Incident row from issues and rollbacks. Example: ``incident_row([], [])``."""
    valid_issues = _checked(issues, _valid_issue)
    valid_rb = _checked(rollbacks, _valid_run)
    if valid_issues is None:
        mon_val, drill_val = NA, NA
    else:
        titles = [str(i["title"]) for i in valid_issues]
        mon_val = str(sum(1 for t in titles if t.startswith("Monitor:")))
        drill_val = str(sum(1 for t in titles if t.startswith("Drill:")))
    p_rb = "rollback production"
    prod = (str(r.get("displayTitle", "")).startswith(p_rb) for r in (valid_rb or ()))
    rb_val = NA if valid_rb is None else str(sum(prod))
    vals = [("monitor alerts", mon_val), ("drill alerts", drill_val),
            ("production rollbacks", rb_val)]  # fmt: skip
    return Row("Incident", vals, "gh issue list, gh run list (rollback.yml)")


def _fetch_list(cmd: Sequence[str], runner: Runner) -> list[Mapping[str, Any]] | None:
    try:
        parsed = run_json(cmd, runner)
    except (subprocess.CalledProcessError, ValueError, OSError):
        return None
    ok = isinstance(parsed, list) and all(isinstance(x, Mapping) for x in parsed)
    return parsed if ok else None


def _in_window(items: JsonList, field: str, start: datetime, finish: datetime) -> JsonList:
    if items is None:
        return None
    try:
        return [x for x in items if start <= _parse_iso(x[field]) < finish]
    except (KeyError, TypeError, ValueError):
        return None


def _fetch_runs(
    workflow: str,
    runner: Runner,
    window: tuple[datetime, datetime] | None = None,
    branch: str = "",
) -> JsonList:
    cmd = ["gh", "run", "list", "--workflow", workflow] + (["--branch", branch] if branch else [])
    if window is not None:
        week = f"{window[0].date()}..{(window[1] - timedelta(days=1)).date()}"
        cmd += ["--created", week]
    fields = "conclusion,status,displayTitle,createdAt"
    runs = _checked(
        _fetch_list([*cmd, "--limit", str(LIMIT), "--json", fields], runner), _valid_run
    )
    return runs if window is None else _in_window(runs, "createdAt", *window)


def build_report(end: date, repo: Path = Path(), runner: Runner = run) -> IndicatorsReport:
    """Gather git/gh sources into `IndicatorsReport`. Example: ``build_report(date.today())``."""
    window = week_window(end)
    week = f"{window[0].date()}..{(window[1] - timedelta(days=1)).date()}"
    try:
        history: SpecsHistory | None = read_history(repo, runner)
    except (subprocess.CalledProcessError, ValueError, OSError):
        history = None
    merged_raw = _fetch_list(
        ["gh", "pr", "list", "--state", "merged", "--search", f"merged:{week}",
         "--limit", str(LIMIT), "--json", "createdAt,mergedAt,files"],
        runner,
    )  # fmt: skip
    merged_prs = _in_window(_checked(merged_raw, _valid_merged_pr), "mergedAt", *window)
    open_cmd = ["gh", "pr", "list", "--state", "open", "--limit", str(LIMIT), "--json", "number"]
    open_prs = _fetch_list(open_cmd, runner)
    issues_raw = _fetch_list(
        ["gh", "issue", "list", "--state", "all", "--search", f"created:{week}",
         "--limit", str(LIMIT), "--json", "number,title,state,createdAt"],
        runner,
    )  # fmt: skip
    issues = _in_window(_checked(issues_raw, _valid_issue), "createdAt", *window)
    rel = _fetch_runs("release.yml", runner, window)
    stg = _fetch_runs("deploy-staging.yml", runner, window)
    rows = [
        plan_row(history, merged_prs, end),
        design_row(history, end),
        pr_row(merged_prs, open_prs),
        ci_row(_fetch_runs("ci.yml", runner, window, branch="main")),
        deploy_row(rel, stg, _fetch_runs("rollback-drill.yml", runner)),
        incident_row(issues, _fetch_runs("rollback.yml", runner, window)),
    ]
    return IndicatorsReport(end, rows)


def render(report: IndicatorsReport) -> str:
    """Render `report` as markdown. Example: ``render(IndicatorsReport(date.today(), []))``."""
    start, finish = week_window(report.window_end)
    header = f"# Indicators: {start.date()} .. {(finish - timedelta(days=1)).date()} (UTC)"
    lines = [header, "", "| Row | Values | Source |", "|---|---|---|"]
    for row in report.rows:
        joined = "; ".join(f"{label}: {value}" for label, value in row.values)
        lines.append(f"| {row.name} | {joined} | {row.source} |")
    return "\n".join(lines) + "\n"


def _write_env_file(var: str, text: str) -> None:
    target = os.environ.get(var)
    if target:
        with Path(target).open("a", encoding="utf-8") as handle:
            handle.write(text)


def _publish_report(title: str, markdown: str, runner: Runner) -> str:
    existing = run_json(
        ["gh", "issue", "list", "--state", "open", "--label", LABEL, "--json", "number,title,url"],
        runner,
    )
    items = existing if isinstance(existing, list) else []
    found = next(
        (
            i
            for i in items
            if isinstance(i, Mapping)
            and i.get("title") == title
            and _is_int(i.get("number"))
            and isinstance(i.get("url"), str)
        ),
        None,
    )
    if found is not None:
        num = int(found["number"])
        runner(["gh", "issue", "edit", str(num), "--body", markdown])
        close_issues_with_label(LABEL, num, runner)
        return str(found["url"])
    cmd = ["gh", "issue", "create", "--title", title, "--body", markdown, "--label", LABEL]
    url = runner(cmd).strip()
    match = ISSUE_NUM_RE.search(url)
    if match is None:
        print(f"::warning::could not parse issue number from {url!r}; skipping close")
    else:
        close_issues_with_label(LABEL, int(match.group(1)), runner)
    return url


def main(argv: Sequence[str] | None = None, runner: Runner = run, repo: Path | None = None) -> int:
    """Run `indicators.py` CLI. Example: ``main(['--dry-run'], runner=lambda _: '[]')``."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    today = datetime.now(UTC).date()
    last_friday = today - timedelta(days=(today.weekday() - 4) % 7 or 7)
    parser.add_argument("--end", type=parse_end, default=last_friday)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    markdown = render(build_report(args.end, Path.cwd() if repo is None else repo, runner))
    print(markdown, end="")
    _write_env_file("GITHUB_STEP_SUMMARY", markdown)

    outputs = f"window_end={args.end.isoformat()}\n"
    if not args.dry_run:
        title = f"Indicators: week ending {args.end.isoformat()}"
        outputs += f"issue_url={_publish_report(title, markdown, runner)}\n"
    _write_env_file("GITHUB_OUTPUT", outputs)
    return 0


if __name__ == "__main__":
    sys.exit(main())
