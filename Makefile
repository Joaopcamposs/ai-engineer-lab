.PHONY: install format lint test test-int demo-1

install:
	uv sync

format:
	uv run ruff format . && uv run ruff check --fix .

lint:
	uv run ruff format --check . && uv run ruff check .

test:
	uv run pytest

test-int:
	uv run pytest -m integration

demo-1:
	uv run python -m lab.demos.fase01
