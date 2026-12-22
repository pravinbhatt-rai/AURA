.PHONY: install run test migrate lint format clean help

PYTHON = python3
PIP = $(PYTHON) -m pip
UVICORN = uvicorn
ALEMBIC = alembic
PYTEST = pytest
BLACK = black
ISORT = isort
FLAKE8 = flake8
MYPY = mypy

# Default target
help:
	@echo "Aura API - Available commands:"
	@echo ""
	@echo "  install       Install all production dependencies"
	@echo "  install-dev   Install all development dependencies"
	@echo "  run           Run the development server"
	@echo "  run-prod      Run the production server"
	@echo "  test          Run all tests"
	@echo "  test-unit     Run unit tests only"
	@echo "  test-int      Run integration tests only"
	@echo "  test-cov      Run tests with coverage report"
	@echo "  migrate       Run database migrations"
	@echo "  migrate-down  Rollback last migration"
	@echo "  migrate-gen   Generate new migration (usage: make migrate-gen MSG='your message')"
	@echo "  lint          Run all linters"
	@echo "  format        Format code with black and isort"
	@echo "  type-check    Run mypy type checks"
	@echo "  clean         Clean build artifacts"
	@echo "  worker        Start Celery worker"
	@echo "  beat          Start Celery beat scheduler"
	@echo ""

install:
	$(PIP) install -r requirements.txt

install-dev:
	$(PIP) install -r requirements-dev.txt

run:
	$(UVICORN) main:app --host 0.0.0.0 --port 8000 --reload --log-level debug

run-prod:
	$(UVICORN) main:app --host 0.0.0.0 --port 8000 --workers 4 --log-level info

test:
	$(PYTEST) tests/ -v

test-unit:
	$(PYTEST) tests/unit/ -v -m unit

test-int:
	$(PYTEST) tests/integration/ -v -m integration

test-cov:
	$(PYTEST) tests/ -v --cov=src --cov-report=term-missing --cov-report=html:coverage_html

migrate:
	$(ALEMBIC) upgrade head

migrate-down:
	$(ALEMBIC) downgrade -1

migrate-gen:
	@if [ -z "$(MSG)" ]; then \
		echo "Error: MSG is required. Usage: make migrate-gen MSG='your message'"; \
		exit 1; \
	fi
	$(ALEMBIC) revision --autogenerate -m "$(MSG)"

migrate-history:
	$(ALEMBIC) history --verbose

migrate-current:
	$(ALEMBIC) current

lint:
	$(FLAKE8) src/ tests/ main.py
	$(MYPY) src/ main.py

format:
	$(BLACK) src/ tests/ main.py
	$(ISORT) src/ tests/ main.py

type-check:
	$(MYPY) src/ main.py --strict

clean:
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -delete
	find . -type d -name ".mypy_cache" -exec rm -rf {} +
	find . -type d -name ".pytest_cache" -exec rm -rf {} +
	find . -type d -name "coverage_html" -exec rm -rf {} +
	find . -name ".coverage" -delete

worker:
	celery -A src.workers.celery_app worker --loglevel=info --concurrency=4

beat:
	celery -A src.workers.celery_app beat --loglevel=info

worker-beat:
	celery -A src.workers.celery_app worker --beat --loglevel=info --concurrency=4

check: format lint test
	@echo "All checks passed!"

setup-env:
	@if [ ! -f .env ]; then \
		cp .env.example .env; \
		echo ".env file created. Please update values before running."; \
	else \
		echo ".env file already exists."; \
	fi
