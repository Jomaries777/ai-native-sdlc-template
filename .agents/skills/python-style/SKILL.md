---
name: python-style
description: Use when writing or editing Python code in this repo.
---
- Functions under 40 lines; split otherwise.
- Raise specific exceptions; never bare `except:`.
- Public functions get a docstring with one example.
- Use pathlib, not os.path. Use logging, not print (CLI output excepted).
- Type hints everywhere; `make lint` runs mypy in strict mode on `src/`.
