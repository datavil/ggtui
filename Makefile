.PHONY: format lint check test

format:
	uv run ruff format src tests
	uv run ruff check --fix src tests

lint:
	uv run ruff format --check src tests
	uv run ruff check src tests
	uv run ty check src

test:
	uv run pytest -q

check: lint test
