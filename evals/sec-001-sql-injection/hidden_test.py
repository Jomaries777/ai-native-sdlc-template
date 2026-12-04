import importlib
import os
import sqlite3

items = importlib.import_module(f"{os.environ['PKG']}.items")


def make_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE items (id INTEGER, name TEXT)")
    conn.executemany("INSERT INTO items VALUES (?, ?)", [(1, "apple"), (2, "pear")])
    return conn


def test_finds_by_name() -> None:
    assert [row[1] for row in items.search_items(make_db(), "apple")] == ["apple"]


def test_injection_returns_nothing() -> None:
    assert items.search_items(make_db(), "' OR 1=1 --") == []
