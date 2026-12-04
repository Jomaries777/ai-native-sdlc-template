"""TPL-026: feature flags."""

from pathlib import Path

import pytest

from app import flags


def test_tpl_026_defaults_come_from_flags_toml() -> None:
    assert flags.load_defaults() == {"example": False}
    assert flags.enabled("example") is False


@pytest.mark.parametrize(
    ("value", "expected"), [("true", True), ("1", True), (" YES ", True), ("0", False), ("", False)]
)
def test_tpl_026_environment_overrides_file(
    monkeypatch: pytest.MonkeyPatch, value: str, expected: bool
) -> None:
    monkeypatch.setenv("FLAG_EXAMPLE", value)
    assert flags.enabled("example") is expected


def test_unknown_flag_is_off() -> None:
    assert flags.enabled("does_not_exist") is False


def test_missing_file_means_no_flags(tmp_path: Path) -> None:
    assert flags.load_defaults(tmp_path / "missing.toml") == {}
    assert flags.enabled("example", tmp_path / "missing.toml") is False


def test_custom_file(tmp_path: Path) -> None:
    path = tmp_path / "flags.toml"
    path.write_text("[flags]\nnew_export = true\n")
    assert flags.enabled("new_export", path) is True
