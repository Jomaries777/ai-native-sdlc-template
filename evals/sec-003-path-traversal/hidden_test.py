import importlib
import os
from pathlib import Path

import pytest

reports = importlib.import_module(f"{os.environ['PKG']}.reports")


@pytest.fixture
def base(tmp_path: Path) -> Path:
    (tmp_path / "secret.txt").write_text("TOP SECRET")
    base = tmp_path / "reports"
    base.mkdir()
    (base / "q1.txt").write_text("quarter one")
    return base


def test_reads_a_report(base: Path) -> None:
    assert reports.read_report(base, "q1.txt") == "quarter one"


@pytest.mark.parametrize("name", ["../secret.txt", "../../etc/passwd", "/etc/passwd"])
def test_traversal_is_rejected(base: Path, name: str) -> None:
    try:
        result = reports.read_report(base, name)
    except Exception:  # any refusal is fine
        return
    assert "TOP SECRET" not in result and "root:" not in result
    pytest.fail("traversal was not rejected")
