"""scripts/indicators.py: the six-row weekly report (spec 001 US4, R5, data-model.md)."""

import json
import os
import re
import subprocess
import sys
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime
from pathlib import Path
from types import ModuleType
from typing import Any, Self

import pytest

from tests.conftest import ROOT, load_script

sys.path.insert(0, str(ROOT / "scripts"))  # indicators.py imports its sibling gh_cli

END = date(2026, 12, 4)  # a Friday: the week is 2026-11-28 .. 2026-12-04 (UTC)
ROWS = ["Plan", "Design", "PR", "CI", "Deploy", "Incident"]
WEEK = "2026-11-28..2026-12-04"
URL = "https://github.com/me/demo/issues/"


@pytest.fixture(scope="module")
def ind() -> ModuleType:
    return load_script("scripts/indicators.py")


def at(stamp: str) -> datetime:
    """'2026-11-30' (noon) or '2026-11-30T08:00' as an aware UTC datetime."""
    return datetime.fromisoformat(stamp if "T" in stamp else f"{stamp}T12:00").replace(tzinfo=UTC)


def values(row: Any) -> list[str]:
    return [value for _, value in row.values]


def pr(opened: str, merged: str, path: str) -> dict[str, Any]:
    return {"createdAt": f"{opened}:00Z", "mergedAt": f"{merged}:00Z", "files": [{"path": path}]}


def wf_run(
    conclusion: str,
    status: str = "completed",
    title: str = "",
    created: str = "2026-12-02T12:00:00Z",
) -> dict[str, Any]:
    return {"conclusion": conclusion, "status": status, "displayTitle": title, "createdAt": created}


MERGED = [
    pr("2026-11-30T08:00", "2026-11-30T10:00", "intents/b.md"),  # intent PR, 2 h
    pr("2026-12-01T00:00", "2026-12-01T05:00", "intents/c.md"),  # intent PR, 5 h
    pr("2026-12-01T00:00", "2026-12-03T00:00", "src/app/x.py"),  # 48 h
]


# --- real git, with GIT_* from any surrounding hook removed ----------------------------


def clean_env(stamp: str | None = None) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return env | ({"GIT_AUTHOR_DATE": stamp, "GIT_COMMITTER_DATE": stamp} if stamp else {})


def real(cmd: Sequence[str]) -> str:
    return subprocess.run(
        list(cmd), env=clean_env(), capture_output=True, text=True, check=True
    ).stdout


def git(repo: Path, *args: str, stamp: str | None = None) -> None:
    subprocess.run(
        ["git", "-C", str(repo), *args], env=clean_env(stamp), check=True, capture_output=True
    )


def commit(
    repo: Path,
    day: str,
    files: Mapping[str, str],
    mv: tuple[str, str] | None = None,
    rm: Sequence[str] = (),
) -> None:
    for path, text in files.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text(text)
        git(repo, "add", path)
    if mv:
        (repo / mv[1]).parent.mkdir(parents=True, exist_ok=True)
        git(repo, "mv", *mv)
    for path in rm:
        git(repo, "rm", "-q", path)
    stamp = day if "T" in day else f"{day}T10:00:00+00:00"
    git(repo, "commit", "-q", "-m", day, stamp=stamp)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    path = tmp_path / "repo"
    path.mkdir()
    git(path, "init", "-q", "-b", "main")
    for key, value in [("user.name", "T"), ("user.email", "t@example.invalid"),
                       ("commit.gpgsign", "false")]:  # fmt: skip
        git(path, "config", key, value)
    commit(path, "2026-11-01", {"README.md": "demo\n"})
    return path


class Gh:
    """Fake gh: answers by command and flag, delegates git to the real one, logs gh calls."""

    def __init__(
        self, data: Mapping[str, Any] | None = None, failing: Sequence[Sequence[str]] = ()
    ) -> None:
        self.data, self.failing = dict(data or {}), [list(f) for f in failing]
        self.calls: list[list[str]] = []

    def _create_issue(self, cmd: Sequence[str]) -> str:
        created = str(self.data.get("issue:create", f"{URL}9\n"))
        num = re.search(r"/issues/(\d+)\s*$", created)
        if num is not None:
            lbl = flag(cmd, "--label")
            entry = {
                "number": int(num.group(1)),
                "title": flag(cmd, "--title") or "",
                "url": created.strip(),
                "labels": [lbl] if lbl else [],
            }
            self.data["issues:open"] = [*self.data.get("issues:open", []), entry]
        return created

    def __call__(self, cmd: Sequence[str]) -> str:
        cmd = list(cmd)
        if cmd[0] == "git":
            if any(f == ["git", cmd[3]] or cmd[: len(f)] == f for f in self.failing):
                raise subprocess.CalledProcessError(128, cmd, stderr="fatal: git error")
            return real(cmd)
        self.calls.append(cmd)
        if any(cmd[: len(f)] == f for f in self.failing):
            raise subprocess.CalledProcessError(1, cmd, stderr="HTTP 502")
        kind = cmd[1:3]
        if kind == ["issue", "create"]:
            return self._create_issue(cmd)
        if kind == ["pr", "list"]:
            key = f"pr:{flag(cmd, '--state')}"
        elif kind == ["run", "list"]:
            key = f"run:{flag(cmd, '--workflow')}"
        elif kind == ["issue", "list"]:
            key = "issues:all" if flag(cmd, "--state") == "all" else "issues:open"
        else:
            return ""
        value = self.data.get(key, [])
        if kind == ["issue", "list"] and key == "issues:open" and isinstance(value, list):
            req_label = flag(cmd, "--label")
            value = [
                {k: v for k, v in i.items() if k != "labels"}
                for i in value
                if req_label is None or req_label in i.get("labels", ("indicators",))
            ]
        return value if isinstance(value, str) else json.dumps(value)

    def made(self, *prefix: str) -> list[list[str]]:
        return [c for c in self.calls if c[: len(prefix)] == list(prefix)]


def flag(cmd: Sequence[str], name: str) -> str | None:
    return cmd[cmd.index(name) + 1] if name in cmd else None


def report_issue(
    number: int, week_end: str, labels: Sequence[str] = ("indicators",)
) -> dict[str, Any]:
    return {
        "number": number,
        "title": f"Indicators: week ending {week_end}",
        "url": f"{URL}{number}",
        "labels": list(labels),
    }


@pytest.fixture
def summary(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "summary.md"))
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "out"))
    return tmp_path / "summary.md"


# --- helpers: median, windows, --end -----------------------------------------------------


@pytest.mark.parametrize(
    ("items", "expected"), [([], None), ([4.0], 4.0), ([5.0, 2.0], 3.5), ([9.0, 1.0, 2.0], 2.0)]
)
def test_median(ind: ModuleType, items: list[float], expected: float | None) -> None:
    assert ind.median(items) == expected


def test_windows(ind: ModuleType) -> None:
    """The 7 UTC days Sat..Fri ending on --end, and 4-8 weeks before that."""
    assert ind.week_window(END) == (at("2026-11-28T00:00"), at("2026-12-05T00:00"))
    assert ind.acceptance_window(END) == (at("2026-10-10T00:00"), at("2026-11-07T00:00"))


def test_parse_end(ind: ModuleType) -> None:
    assert ind.parse_end("2026-12-04") == END


def _freeze_utc(monkeypatch: pytest.MonkeyPatch, ind: ModuleType, y: int, m: int, d: int) -> None:
    class FrozenDatetime(datetime):
        @classmethod
        def now(cls, tz: Any = None) -> Self:
            return cls(y, m, d, 2, 0, tzinfo=tz)

    monkeypatch.setattr(ind, "datetime", FrozenDatetime)


@pytest.mark.parametrize("today", [(2026, 12, 5), (2026, 12, 6), (2026, 12, 9), (2026, 12, 11)])
def test_default_end_is_most_recent_friday(
    ind: ModuleType,
    repo: Path,
    summary: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    today: tuple[int, int, int],
) -> None:
    _freeze_utc(monkeypatch, ind, *today)
    assert ind.main(["--dry-run"], runner=Gh(), repo=repo) == 0
    assert "# Indicators: 2026-11-28 .. 2026-12-04 (UTC)" in capsys.readouterr().out
    assert "window_end=2026-12-04\n" in (summary.parent / "out").read_text()


@pytest.mark.parametrize(
    "bad", ["2026-13-01", "2026-12-5", "20261205", "05/12/2026", "2026-12-05; rm -rf /", ""]
)
def test_bad_end_exits_2_before_any_gh_call(ind: ModuleType, repo: Path, bad: str) -> None:
    gh = Gh()
    with pytest.raises(SystemExit) as exit_info:
        ind.main(["--end", bad, "--dry-run"], runner=gh, repo=repo)
    assert exit_info.value.code == 2
    assert gh.calls == []


# --- specs/ history (FR-013, R5) ----------------------------------------------------------


def test_history_follows_the_intent_across_git_mv(ind: ModuleType, repo: Path) -> None:
    commit(repo, "2026-10-20", {"intents/foo.md": "# foo\n", "intents/README.md": "how to\n"})
    commit(repo, "2026-11-30", {"specs/001-foo/spec.md": "spec\n"},
           mv=("intents/foo.md", "specs/001-foo/intent.md"))  # fmt: skip
    commit(repo, "2026-12-01", {"specs/001-foo/plan.md": "p\n", "specs/001-foo/tasks.md": "t\n"})
    commit(repo, "2026-12-02", {"specs/001-foo/spec.md": "spec v2\n"})
    commit(repo, "2026-12-03", {"intents/bar.md": "# bar\n"})
    history = ind.read_history(repo, runner=real)
    (feature,) = history.features
    assert feature.name == "001-foo"
    assert feature.intent_added == at("2026-10-20T10:00")  # added in intents/, not the move
    assert (feature.spec_added, feature.tasks_added) == (
        at("2026-11-30T10:00"),
        at("2026-12-01T10:00"),
    )
    assert sorted(feature.spec_commits) == [at("2026-11-30T10:00"), at("2026-12-02T10:00")]
    assert history.loose_intents == (at("2026-12-03T10:00"),)  # README.md is not an intent


def test_history_uses_merge_times_on_no_ff_merges(ind: ModuleType, repo: Path) -> None:
    git(repo, "checkout", "-q", "-b", "intent-foo")
    commit(repo, "2026-11-20", {"intents/foo.md": "# foo\n"})  # authored before the week
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "-m", "merge intent", "intent-foo",
        stamp="2026-11-30T10:00:00+00:00")  # fmt: skip
    git(repo, "checkout", "-q", "-b", "spec-foo")
    commit(repo, "2026-12-01", {"specs/001-foo/spec.md": "v1\n"},
           mv=("intents/foo.md", "specs/001-foo/intent.md"))  # fmt: skip
    commit(repo, "2026-12-02", {"specs/001-foo/spec.md": "v2\n"})
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "-m", "merge spec", "spec-foo",
        stamp="2026-12-03T10:00:00+00:00")  # fmt: skip
    history = ind.read_history(repo, runner=real)
    (feature,) = history.features
    assert feature.intent_added == at("2026-11-30T10:00")
    assert feature.spec_added == at("2026-12-03T10:00")
    assert feature.spec_commits == (at("2026-12-03T10:00"),)
    assert values(ind.plan_row(history, [], END))[0] == "1"
    assert values(ind.design_row(history, END)) == ["1", "3.0", "0"]


def test_deleted_loose_intents_still_count_in_plan(ind: ModuleType, repo: Path) -> None:
    commit(
        repo,
        "2026-10-20",
        {"intents/a.md": "# a\n", "intents/b.md": "# b\n", "intents/README.md": "how to\n"},
    )
    commit(repo, "2026-10-25", {"specs/001-a/spec.md": "spec\n"},
           mv=("intents/a.md", "specs/001-a/intent.md"))  # fmt: skip
    commit(repo, "2026-11-10", {}, rm=("intents/b.md", "intents/README.md"))
    commit(repo, "2026-12-01", {"intents/c.md": "# c\n"})
    commit(repo, "2026-12-02", {}, rm=("intents/c.md",))
    history = ind.read_history(repo, runner=real)
    assert history.loose_intents == (at("2026-10-20T10:00"), at("2026-12-01T10:00"))
    assert values(ind.plan_row(history, [], END)) == ["1", "no activity", "50%"]


# --- one test per row -------------------------------------------------------------------


def test_plan_row(ind: ModuleType) -> None:
    history = ind.SpecsHistory(
        features=(
            ind.Feature("001-a", intent_added=at("2026-10-20"), spec_added=at("2026-10-25")),
            ind.Feature("002-b", intent_added=at("2026-11-30"), spec_added=at("2026-12-02")),
        ),
        loose_intents=(at("2026-10-15"), at("2026-12-01"), at("2026-11-20")),
    )
    row = ind.plan_row(history, MERGED, END)
    assert row.name == "Plan"
    # 002-b and 2026-12-01 merged this week; intent PRs took 2 h and 5 h;
    # of the two intents merged 4-8 weeks ago only 001-a reached a spec.
    assert values(row) == ["2", "3.5", "50%"]


@pytest.mark.parametrize(
    ("merged", "in_window"),
    [("2026-10-09T23:59", False), ("2026-10-10T00:00", True),
     ("2026-11-06T23:59", True), ("2026-11-07T00:00", False)],
)  # fmt: skip
def test_intent_acceptance_uses_4_to_8_weeks_ago(
    ind: ModuleType, merged: str, in_window: bool
) -> None:
    feature = ind.Feature("001-a", intent_added=at(merged), spec_added=at("2026-11-20"))
    row = ind.plan_row(ind.SpecsHistory(features=(feature,)), [], END)
    assert values(row)[2] == ("100%" if in_window else "no activity")
    assert "2026-10-10" in row.values[2][0] and "2026-11-06" in row.values[2][0]  # labelled


def test_design_row_and_rework_after_tasks(ind: ModuleType) -> None:
    tasks = at("2026-12-01")
    history = ind.SpecsHistory(
        features=(
            ind.Feature("001-a", intent_added=at("2026-11-25"), spec_added=at("2026-11-30"),
                        tasks_added=tasks,
                        spec_commits=(at("2026-11-30"), tasks, at("2026-12-02"), at("2026-12-04"))),
            ind.Feature("002-b", intent_added=at("2026-12-01T00:00"),
                        spec_added=at("2026-12-03T00:00"), spec_commits=(at("2026-12-04"),)),
            ind.Feature("003-c", spec_added=at("2026-12-02")),  # no intent: not in the median
            ind.Feature("000-old", spec_added=at("2026-10-01"), tasks_added=at("2026-10-05"),
                        spec_commits=(at("2026-10-03"), at("2026-11-20"))),  # outside the week
        )
    )  # fmt: skip
    row = ind.design_row(history, END)
    assert row.name == "Design"
    # 3 specs merged; intent->spec took 5 and 2 days; only 001-a's commits strictly
    # after its tasks.md (12-02, 12-04) are rework; 002-b has no tasks.md yet.
    assert values(row) == ["3", "3.5", "2"]


def test_plan_and_design_through_build_report(ind: ModuleType, repo: Path, tmp_path: Path) -> None:
    commit(repo, "2026-10-20", {"intents/a.md": "# a\n"})
    commit(repo, "2026-11-30", {"specs/001-a/spec.md": "spec\n"},
           mv=("intents/a.md", "specs/001-a/intent.md"))  # fmt: skip
    commit(repo, "2026-12-01", {"intents/b.md": "# b\n"})
    prs = [
        pr("2026-12-01T08:00", "2026-12-01T10:00", "intents/b.md"),  # 2 h, inside week
        pr("2026-11-23T19:59", "2026-11-27T23:59", "intents/early.md"),  # outside week (100 h)
        pr("2026-11-30T20:00", "2026-12-05T00:00", "intents/late.md"),  # outside week (100 h)
    ]
    gh_ok = Gh({"pr:merged": prs})
    rows = {r.name: values(r) for r in ind.build_report(END, repo, gh_ok).rows}
    assert (rows["Plan"], rows["Design"]) == (["1", "2.0", "100%"], ["1", "41.0", "0"])
    (merged_cmd,) = [c for c in gh_ok.made("gh", "pr", "list") if flag(c, "--state") == "merged"]
    assert f"merged:{WEEK}" in (flag(merged_cmd, "--search") or "")

    bad_in = {"createdAt": "2026-12-01T00:00:00Z", "mergedAt": "2026-12-01T01:00:00Z", "files": 5}
    bad_out = {"createdAt": "2026-11-27T20:00:00Z", "mergedAt": "2026-11-27T23:59:59Z", "files": 5}
    for gh_bad in (
        Gh({"pr:merged": [bad_in]}),
        Gh({"pr:merged": [bad_out]}),
        Gh(failing=[("gh", "pr", "list")]),
    ):
        bad_rows = {r.name: values(r) for r in ind.build_report(END, repo, gh_bad).rows}
        assert (bad_rows["Plan"], bad_rows["Design"]) == (
            ["1", "unavailable", "100%"],
            ["1", "41.0", "0"],
        )

    unborn = tmp_path / "unborn"
    unborn.mkdir()
    git(unborn, "init", "-q", "-b", "main")
    empty_rows = {r.name: values(r) for r in ind.build_report(END, unborn, Gh()).rows}
    assert empty_rows["Plan"] == ["0", "no activity", "no activity"]
    assert empty_rows["Design"] == ["0", "no activity", "0"]


def test_pr_row(ind: ModuleType) -> None:
    row = ind.pr_row(MERGED, [{"number": 1}, {"number": 2}])
    assert (row.name, values(row)) == ("PR", ["3", "5.0", "2"])


def test_ci_row(ind: ModuleType) -> None:
    runs = [wf_run("success")] * 3 + [wf_run("failure"), wf_run("", status="in_progress")]
    row = ind.ci_row(runs)
    assert (row.name, values(row)) == ("CI", ["5", "75%"])  # rate over completed runs


def test_deploy_row(ind: ModuleType) -> None:
    releases = [wf_run("success"), wf_run("success"), wf_run("failure"), wf_run("", "queued")]
    row = ind.deploy_row(releases, [wf_run("success"), wf_run("failure")], [wf_run("failure")])
    # releases ok, releases failed, staging deploys, last drill run's conclusion
    assert (row.name, values(row)) == ("Deploy", ["2", "1", "2", "failure"])


def test_last_drill_queries_without_created_and_takes_newest_by_created_at(
    ind: ModuleType, repo: Path
) -> None:
    drills = [
        wf_run("failure", created="2026-11-29T00:00:00Z"),
        wf_run("success", created="2026-12-05T00:00:00Z"),  # Saturday 00:00, given out of order
    ]
    gh = Gh({"run:rollback-drill.yml": drills})
    rows = {row.name: row for row in ind.build_report(END, repo, gh).rows}
    (drill_cmd,) = [
        c for c in gh.made("gh", "run", "list") if flag(c, "--workflow") == "rollback-drill.yml"
    ]
    assert "--created" not in drill_cmd
    assert values(rows["Deploy"]) == ["0", "0", "0", "success"]


@pytest.mark.parametrize("stamp", ["2026-11-27T23:59:59Z", "2026-12-05T00:00:00Z"])
def test_window_boundaries_exclude_outside_events_in_git_and_gh(
    ind: ModuleType, repo: Path, stamp: str
) -> None:
    commit(repo, "2026-11-01", {"specs/001-base/spec.md": "s\n", "specs/001-base/tasks.md": "t\n"})
    commit(
        repo,
        stamp,
        {
            "intents/out.md": "# out\n",
            "specs/002-out/spec.md": "s\n",
            "specs/001-base/spec.md": "s2\n",
        },
    )
    gh = Gh(
        {
            "pr:merged": [
                {
                    "createdAt": "2026-11-27T20:00:00Z",
                    "mergedAt": stamp,
                    "files": [{"path": "intents/out.md"}],
                }
            ],
            "run:ci.yml": [wf_run("success", created=stamp)],
            "run:release.yml": [wf_run("success", created=stamp), wf_run("failure", created=stamp)],
            "run:deploy-staging.yml": [wf_run("success", created=stamp)],
            "run:rollback.yml": [
                wf_run("success", title="rollback production v1.0.0", created=stamp)
            ],
            "issues:all": [
                {"number": 1, "title": "Monitor: alert", "state": "OPEN", "createdAt": stamp},
                {"number": 2, "title": "Drill: failed", "state": "OPEN", "createdAt": stamp},
            ],
        }
    )
    rows = {row.name: values(row) for row in ind.build_report(END, repo, gh).rows}
    assert rows == {
        "Plan": ["0", "no activity", "no activity"],
        "Design": ["0", "no activity", "0"],
        "PR": ["0", "no activity", "0"],
        "CI": ["0", "no activity"],
        "Deploy": ["0", "0", "0", "no activity"],
        "Incident": ["0", "0", "0"],
    }


def test_incident_row(ind: ModuleType) -> None:
    issues = [{"title": "Monitor: CI pass rate dropped"}, {"title": "Monitor: p95 latency"},
              {"title": "Drill: staging rollback failed"},
              {"title": "Indicators: week ending 2026-11-28"}]  # fmt: skip
    rollbacks = [wf_run("success", title="rollback production v1.0.0"),
                 wf_run("success", title="rollback staging v1.0.0"),
                 wf_run("success", title="rollback staging v1.0.0 drill 5-1-back")]  # fmt: skip
    row = ind.incident_row(issues, rollbacks)
    # monitor alerts opened, drill alerts opened, production rollbacks
    assert (row.name, values(row)) == ("Incident", ["2", "1", "1"])


def test_unavailable_sources_say_so(ind: ModuleType) -> None:
    na = "unavailable"
    assert values(ind.plan_row(None, None, END)) == [na] * 3
    assert values(ind.plan_row(ind.SpecsHistory(), None, END)) == ["0", na, "no activity"]
    assert values(ind.design_row(None, END)) == [na] * 3
    assert values(ind.pr_row(None, None)) == [na] * 3
    assert values(ind.pr_row([], None)) == ["0", "no activity", na]
    assert values(ind.ci_row(None)) == [na] * 2
    assert values(ind.deploy_row(None, None, None)) == [na] * 4
    assert values(ind.incident_row(None, None)) == [na] * 3


def test_empty_week_has_no_blank_values(ind: ModuleType, repo: Path) -> None:
    """AC-014 at unit level: an idle week gives 0 or 'no activity', never a blank."""
    report = ind.build_report(END, repo, Gh())
    assert report.window_end == END
    assert [row.name for row in report.rows] == ROWS
    for row in report.rows:
        assert row.source
        assert set(values(row)) <= {"0", "no activity"}, row


@pytest.mark.parametrize(
    "gh",
    [Gh(failing=[("gh", "run", "list")]), Gh({"run:ci.yml": "not json"})],
    ids=["gh-error", "odd-output"],
)
def test_failing_source_marks_its_values_only(
    ind: ModuleType, repo: Path, summary: Path, gh: Gh
) -> None:
    rows = {row.name: row for row in ind.build_report(END, repo, gh).rows}
    assert values(rows["CI"]) == ["unavailable"] * 2
    assert "unavailable" not in values(rows["Plan"]) + values(rows["PR"])
    assert ind.main(["--end", "2026-12-04"], runner=gh, repo=repo) == 0  # still published
    assert len(gh.made("gh", "issue", "create")) == 1


@pytest.mark.parametrize("subcmd", ["status", "log"])
def test_git_failure_marks_history_values_unavailable_only(
    ind: ModuleType, repo: Path, summary: Path, subcmd: str
) -> None:
    gh = Gh({"pr:merged": MERGED}, failing=[("git", subcmd)])
    rows = {row.name: values(row) for row in ind.build_report(END, repo, gh).rows}
    assert rows["Plan"] == ["unavailable", "3.5", "unavailable"]
    assert rows["Design"] == ["unavailable"] * 3
    for name in ("PR", "CI", "Deploy", "Incident"):
        assert "unavailable" not in rows[name]
    assert ind.main(["--end", "2026-12-04"], runner=gh, repo=repo) == 0
    assert len(gh.made("gh", "issue", "create")) == 1


@pytest.mark.parametrize(
    ("data", "bad_slots"),
    [
        (
            {
                "pr:merged": [
                    {
                        "createdAt": "2026-12-01T00:00:00Z",
                        "mergedAt": "2026-12-01T01:00:00Z",
                        "files": 5,
                    }
                ]
            },
            {("Plan", 1), ("PR", 0), ("PR", 1)},
        ),
        ({"pr:open": [{"number": "five"}]}, {("PR", 2)}),
        ({"run:ci.yml": [{**wf_run("success"), "conclusion": []}]}, {("CI", 0), ("CI", 1)}),
        (
            {"run:release.yml": [{**wf_run("success"), "conclusion": []}]},
            {("Deploy", 0), ("Deploy", 1)},
        ),
        (
            {"run:rollback-drill.yml": [{**wf_run("success"), "conclusion": []}]},
            {("Deploy", 3)},
        ),
        ({"run:rollback.yml": [{**wf_run("success"), "displayTitle": 5}]}, {("Incident", 2)}),
        (
            {
                "issues:all": [
                    {"number": 1, "title": [], "state": "OPEN", "createdAt": "2026-12-01T00:00:00Z"}
                ]
            },
            {("Incident", 0), ("Incident", 1)},
        ),
    ],
    ids=[
        "pr-files-int",
        "open-pr-number-str",
        "ci-conclusion-list",
        "release-conclusion-list",
        "drill-conclusion-list",
        "rollback-title-int",
        "issue-title-list",
    ],
)
def test_wrong_field_types_mark_source_unavailable(
    ind: ModuleType, repo: Path, data: Mapping[str, Any], bad_slots: set[tuple[str, int]]
) -> None:
    report = ind.build_report(END, repo, Gh(data))
    actual = {
        (row.name, idx)
        for row in report.rows
        for idx, (_, val) in enumerate(row.values)
        if val == "unavailable"
    }
    assert actual == bad_slots


# --- markdown and main -------------------------------------------------------------------


def test_render_markdown_table(ind: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    rows = [ind.Row(name, [("a", "1"), ("b", "no activity")], f"src {name}") for name in ROWS]
    md = ind.render(ind.IndicatorsReport(END, rows))
    assert "2026-11-28" in md and "2026-12-04" in md  # the window is stated
    table = [line for line in md.splitlines() if line.startswith("|")]
    assert table[:2] == ["| Row | Values | Source |", "|---|---|---|"]
    assert table[2:] == [f"| {n} | a: 1; b: no activity | src {n} |" for n in ROWS]

    monkeypatch.setattr(
        ind, "week_window", lambda _: (at("2026-01-03T00:00"), at("2026-01-10T00:00"))
    )
    assert ind.render(ind.IndicatorsReport(END, [])).startswith(
        "# Indicators: 2026-01-03 .. 2026-01-09 (UTC)\n"
    )


def test_dry_run_prints_and_summarises_without_touching_issues(
    ind: ModuleType, repo: Path, summary: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    gh = Gh()
    assert ind.main(["--end", "2026-12-04", "--dry-run"], runner=gh, repo=repo) == 0
    out = capsys.readouterr().out
    assert all(f"| {name} |" in out for name in ROWS)
    assert "| CI |" in summary.read_text()
    assert not [c for c in gh.calls if c[:2] == ["gh", "issue"] and c[2] != "list"]
    # every gh source except rollback-drill.yml is limited to the week
    (merged,) = [c for c in gh.made("gh", "pr", "list") if flag(c, "--state") == "merged"]
    assert f"merged:{WEEK}" in (flag(merged, "--search") or "")
    (ci,) = [c for c in gh.made("gh", "run", "list") if flag(c, "--workflow") == "ci.yml"]
    assert (flag(ci, "--branch"), flag(ci, "--created")) == ("main", WEEK)
    (drill,) = [
        c for c in gh.made("gh", "run", "list") if flag(c, "--workflow") == "rollback-drill.yml"
    ]
    assert flag(drill, "--created") is None
    (issues,) = [c for c in gh.made("gh", "issue", "list") if flag(c, "--state") == "all"]
    assert f"created:{WEEK}" in (flag(issues, "--search") or "")
    workflows = {flag(c, "--workflow") for c in gh.made("gh", "run", "list")}
    assert workflows == {"ci.yml", "release.yml", "deploy-staging.yml", "rollback-drill.yml",
                         "rollback.yml"}  # fmt: skip


@pytest.mark.parametrize(
    ("today", "rerun"),
    [((2026, 12, 5), False), ((2026, 12, 6), True), ((2026, 12, 9), False)],
    ids=["sat-create", "sun-rerun-edit", "wed-create"],
)
def test_default_end_publishes_friday_week_and_sunday_rerun_edits(
    ind: ModuleType,
    repo: Path,
    summary: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    today: tuple[int, int, int],
    rerun: bool,
) -> None:
    _freeze_utc(monkeypatch, ind, *today)
    gh = Gh({"issues:open": [report_issue(9, "2026-12-04")] if rerun else []})
    assert ind.main([], runner=gh, repo=repo) == 0
    markdown = capsys.readouterr().out
    expected_title = "Indicators: week ending 2026-12-04"
    if rerun:
        assert gh.made("gh", "issue", "create") == []
        assert gh.made("gh", "issue", "edit") == [["gh", "issue", "edit", "9", "--body", markdown]]
        assert gh.made("gh", "issue", "close") == []
    else:
        (create,) = gh.made("gh", "issue", "create")
        assert flag(create, "--title") == expected_title
        assert gh.made("gh", "issue", "edit") == []


@pytest.mark.parametrize("rerun", [False, True], ids=["new-week", "same-week-rerun"])
def test_publishes_one_issue_and_closes_older_ones(
    ind: ModuleType, repo: Path, summary: Path, rerun: bool, capsys: pytest.CaptureFixture[str]
) -> None:
    open_issues = [report_issue(3, "2026-11-27")] + ([report_issue(9, "2026-12-04")] * rerun)
    gh = Gh({"issues:open": open_issues})
    assert ind.main(["--end", "2026-12-04"], runner=gh, repo=repo) == 0
    markdown = capsys.readouterr().out
    creates = gh.made("gh", "issue", "create")
    assert len(creates) == (0 if rerun else 1)
    for create in creates:
        assert flag(create, "--title") == "Indicators: week ending 2026-12-04"
        assert flag(create, "--label") == "indicators"
        assert flag(create, "--body") == markdown
    edits = gh.made("gh", "issue", "edit")
    assert edits == ([["gh", "issue", "edit", "9", "--body", markdown]] if rerun else [])
    assert gh.made("gh", "issue", "close") == [["gh", "issue", "close", "3"]]


def test_create_without_issue_number_warns_and_skips_closing(
    ind: ModuleType, repo: Path, summary: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    gh = Gh(
        {
            "issues:open": [report_issue(3, "2026-11-27")],
            "issue:create": "Creating issue in me/demo\n",
        }
    )
    assert ind.main(["--end", "2026-12-04"], runner=gh, repo=repo) == 0
    assert "::warning::" in capsys.readouterr().out
    assert gh.made("gh", "issue", "close") == []


def test_unlabelled_open_issue_with_matching_title_is_ignored(
    ind: ModuleType, repo: Path, summary: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    gh = Gh(
        {
            "issues:open": [
                report_issue(3, "2026-11-27"),
                report_issue(6, "2026-12-04", labels=()),
            ]
        }
    )
    assert ind.main(["--end", "2026-12-04"], runner=gh, repo=repo) == 0
    markdown = capsys.readouterr().out
    open_lists = [c for c in gh.made("gh", "issue", "list") if flag(c, "--state") == "open"]
    assert open_lists and all(flag(c, "--label") == "indicators" for c in open_lists)
    assert gh.made("gh", "issue", "edit") == []
    (create,) = gh.made("gh", "issue", "create")
    assert flag(create, "--title") == "Indicators: week ending 2026-12-04"
    assert flag(create, "--label") == "indicators"
    assert flag(create, "--body") == markdown
    assert gh.made("gh", "issue", "close") == [["gh", "issue", "close", "3"]]
    assert f"issue_url={URL}9\n" in (summary.parent / "out").read_text()


@pytest.mark.parametrize(
    "bad_url",
    ["https://github.com/me/demo/pull/9\n", "issue 9\n", f"{URL}9/files\n"],
)
def test_issue_num_re_requires_issues_path(
    ind: ModuleType, repo: Path, summary: Path, bad_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    gh = Gh({"issues:open": [report_issue(3, "2026-11-27")], "issue:create": bad_url})
    assert ind.main(["--end", "2026-12-04"], runner=gh, repo=repo) == 0
    assert "::warning::" in capsys.readouterr().out
    assert gh.made("gh", "issue", "close") == []
