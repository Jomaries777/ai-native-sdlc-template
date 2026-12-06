# Fake `gh` contract (tests only)

`tests/acceptance/fakes/gh` is an executable Python script. Fixtures put
its folder first on `PATH`.

| Env | Meaning |
|---|---|
| `FAKE_GH_SCENARIO` | JSON file: a list of `{"match": [argv prefix…], "stdout": "…", "exit": 0}` rules, first match wins |
| `FAKE_GH_LOG` | JSON-lines file; every call appends `{"argv": [...]}` |

- No rule matches: exit 1 with `fake gh: no rule for <argv>` on stderr, so
  a test fails loudly.
- `run watch <id> --exit-status`: exits with the rule's `exit`, so tests
  can make a drill step fail.
- Never touches the network.

Helpers in `tests/acceptance/conftest.py`:
- `fake_gh(rules) -> Path`: writes the scenario and returns the log path.
- `gh_calls(log) -> list[list[str]]`
- `git_repo(tmp_path, history)`: builds a repository with dated commits
  (`GIT_AUTHOR_DATE`/`GIT_COMMITTER_DATE`) of intents, `git mv` into
  `specs/NNN/`, and spec, plan and tasks files, for AC-013…015.
