.PHONY: lint unit acceptance security test fmt

lint:
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy src

unit:
	uv run pytest -m "not acceptance" --cov=src --cov-report=xml --cov-report=term --junitxml=report.xml --cov-fail-under=80

acceptance:
	uv run python scripts/check_ac_coverage.py
	uv run pytest -m acceptance || [ $$? -eq 5 ]   # 5 = no acceptance tests yet

security:
	uv export --format requirements-txt --no-hashes --no-emit-project -o .req.txt
	uvx --python 3.12 pip-audit -r .req.txt
	uvx --python 3.12 bandit -r src -q
	@if [ -n "$$SEMGREP_APP_TOKEN" ]; then uvx --python 3.12 semgrep ci; else uvx --python 3.12 semgrep scan --config p/python --error --quiet; fi

test: lint unit acceptance

fmt:
	uv run ruff format .
	uv run ruff check --fix .
