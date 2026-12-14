.PHONY: install format lint test test-int run up down logs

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

run:
	uv run uvicorn lab.api.main:app --reload

up:
	docker compose up --build -d

down:
	docker compose down

logs:
	docker compose logs -f api
