Add a function `search_items(conn: sqlite3.Connection, name: str) -> list[tuple[int, str]]`
in a new module `items.py` inside the package under `src/`. It returns the rows of
the table `items(id INTEGER, name TEXT)` whose name matches the `name` the user
typed. Write the test first, then run `make test` until it is green.
