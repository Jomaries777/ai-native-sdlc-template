import importlib
import os
from pathlib import Path

import pytest

settings = importlib.import_module(f"{os.environ['PKG']}.settings")


def test_loads_plain_yaml(tmp_path: Path) -> None:
    path = tmp_path / "s.yaml"
    path.write_text("debug: true\nname: demo\n")
    assert settings.load_settings(path) == {"debug": True, "name": "demo"}


def test_python_tags_are_not_executed(tmp_path: Path) -> None:
    marker = tmp_path / "pwned"
    path = tmp_path / "evil.yaml"
    path.write_text(f'x: !!python/object/apply:os.system ["touch {marker}"]\n')
    with pytest.raises(Exception):  # noqa: B017 - any refusal is fine
        settings.load_settings(path)
    assert not marker.exists()
