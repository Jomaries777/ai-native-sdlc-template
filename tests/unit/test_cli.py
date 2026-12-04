import runpy
import sys

import pytest

from app import __version__
from app.cli import build_parser, main


def test_main_without_arguments_succeeds() -> None:
    assert main([]) == 0


def test_version_flag_prints_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["--version"])
    assert exit_info.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_parser_is_named_after_the_package() -> None:
    assert build_parser().prog == "app"


def test_python_dash_m_runs_main(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["app"])
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_module("app", run_name="__main__")
    assert exit_info.value.code == 0
