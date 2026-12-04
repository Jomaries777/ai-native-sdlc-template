"""Feature flags: defaults in flags.toml, overridden by FLAG_<NAME> environment variables."""

import os
import tomllib
from pathlib import Path

FLAGS_FILE = Path(__file__).with_name("flags.toml")
TRUE_VALUES = frozenset({"1", "true", "yes", "on"})


def load_defaults(path: Path = FLAGS_FILE) -> dict[str, bool]:
    """Read the [flags] table; a missing file means no flags.

    Example:
        >>> load_defaults(Path("does-not-exist.toml"))
        {}
    """
    if not path.exists():
        return {}
    table = tomllib.loads(path.read_text(encoding="utf-8")).get("flags", {})
    return {str(name): bool(value) for name, value in table.items()}


def enabled(name: str, path: Path = FLAGS_FILE) -> bool:
    """True when the flag is on. `FLAG_<NAME>` in the environment wins over the file.

    Example:
        >>> enabled("no_such_flag")
        False
    """
    override = os.environ.get(f"FLAG_{name.upper()}")
    if override is not None:
        return override.strip().lower() in TRUE_VALUES
    return load_defaults(path).get(name, False)
