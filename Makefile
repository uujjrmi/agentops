.PHONY: install dev serve test lint fmt typecheck clean migrate docker-up docker-down

install:
	pip install -e ".[dev]"

dev:
	docker compose up postgres redis -d
	uvicorn agentops.server.main:app --reload --host 0.0.0.0 --port 8000

serve:
	uvicorn agentops.server.main:app --host 0.0.0.0 --port 8000

test:
	pytest tests/ -v --cov=agentops --cov-report=term-missing

lint:
	ruff check agentops/ tests/

fmt:
	ruff format agentops/ tests/

typecheck:
	mypy agentops/

migrate:
	alembic upgrade head

docker-up:
	docker compose up -d

docker-down:
	docker compose down

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	rm -rf .pytest_cache htmlcov .coverage dist build *.egg-info
