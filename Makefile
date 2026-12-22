.PHONY: help setup dev dev-tools build test test-api test-web lint lint-api lint-web \
	format migrate migrate-create seed logs clean shell-api shell-db shell-redis \
	docker-build docker-push stop restart health check-deps install-hooks \
	ci cd

# Default target
.DEFAULT_GOAL := help

# Colors
CYAN  := \033[36m
GREEN := \033[32m
YELLOW := \033[33m
RED   := \033[31m
RESET := \033[0m

# Variables
COMPOSE         := docker compose
COMPOSE_DEV     := docker compose -f docker-compose.yml -f docker-compose.dev.yml
API_CONTAINER   := aura-api
WEB_CONTAINER   := aura-web
DB_CONTAINER    := aura-postgres
REDIS_CONTAINER := aura-redis
API_DIR         := apps/api
WEB_DIR         := apps/web

##@ General

help: ## Display this help message
	@awk 'BEGIN {FS = ":.*##"; printf "\n$(CYAN)Usage:$(RESET)\n  make $(CYAN)<target>$(RESET)\n"} \
	/^[a-zA-Z_0-9-]+:.*?##/ { printf "  $(CYAN)%-20s$(RESET) %s\n", $$1, $$2 } \
	/^##@/ { printf "\n$(GREEN)%s$(RESET)\n", substr($$0, 5) }' $(MAKEFILE_LIST)

check-deps: ## Check required tools are installed
	@echo "$(CYAN)Checking dependencies...$(RESET)"
	@command -v docker >/dev/null 2>&1 || { echo "$(RED)docker is required$(RESET)"; exit 1; }
	@command -v node >/dev/null 2>&1 || { echo "$(RED)node is required$(RESET)"; exit 1; }
	@command -v python3 >/dev/null 2>&1 || { echo "$(RED)python3 is required$(RESET)"; exit 1; }
	@echo "$(GREEN)All dependencies found$(RESET)"

##@ Setup

setup: check-deps ## First-time development environment setup
	@echo "$(CYAN)Setting up Aura development environment...$(RESET)"
	@[ -f .env ] || (cp .env.example .env && echo "$(YELLOW)Created .env from .env.example — please review and update values$(RESET)")
	@[ -f $(WEB_DIR)/.env.local ] || (cp $(WEB_DIR)/.env.local.example $(WEB_DIR)/.env.local && echo "Created $(WEB_DIR)/.env.local")
	@$(MAKE) install-hooks
	@cd $(WEB_DIR) && npm install
	@$(MAKE) docker-build
	@$(MAKE) migrate
	@echo "$(GREEN)Setup complete! Run 'make dev' to start.$(RESET)"

install-hooks: ## Install pre-commit hooks
	@command -v pre-commit >/dev/null 2>&1 && pre-commit install || echo "$(YELLOW)pre-commit not found, skipping hook install$(RESET)"

##@ Development

dev: ## Start all services in development mode
	@echo "$(CYAN)Starting Aura in development mode...$(RESET)"
	@$(COMPOSE_DEV) up -d postgres redis
	@echo "Waiting for database to be healthy..."
	@$(COMPOSE_DEV) run --rm api python -c "import asyncio, asyncpg; asyncio.run(asyncpg.connect('$(shell grep DATABASE_URL .env | cut -d= -f2-)'))" 2>/dev/null || sleep 3
	@$(COMPOSE_DEV) up -d
	@echo ""
	@echo "$(GREEN)Aura is running:$(RESET)"
	@echo "  Frontend:  $(CYAN)http://localhost:3000$(RESET)"
	@echo "  API:       $(CYAN)http://localhost:8000$(RESET)"
	@echo "  API Docs:  $(CYAN)http://localhost:8000/docs$(RESET)"

dev-tools: ## Start dev services + optional tools (pgAdmin, Redis Commander)
	@$(COMPOSE_DEV) --profile tools up -d
	@echo "$(GREEN)Tools available at:$(RESET)"
	@echo "  pgAdmin:         $(CYAN)http://localhost:5050$(RESET)"
	@echo "  Redis Commander: $(CYAN)http://localhost:8081$(RESET)"

stop: ## Stop all services
	@$(COMPOSE_DEV) down

restart: ## Restart all services
	@$(COMPOSE_DEV) restart

logs: ## Tail all service logs
	@$(COMPOSE_DEV) logs -f

logs-api: ## Tail API logs
	@$(COMPOSE_DEV) logs -f api

logs-web: ## Tail web logs
	@$(COMPOSE_DEV) logs -f web

##@ Database

migrate: ## Run Alembic database migrations
	@echo "$(CYAN)Running database migrations...$(RESET)"
	@$(COMPOSE_DEV) exec api alembic upgrade head || \
	(cd $(API_DIR) && alembic upgrade head)
	@echo "$(GREEN)Migrations complete$(RESET)"

migrate-create: ## Create new migration (usage: make migrate-create MSG="add user table")
	@[ -n "$(MSG)" ] || (echo "$(RED)MSG is required: make migrate-create MSG='description'$(RESET)" && exit 1)
	@cd $(API_DIR) && alembic revision --autogenerate -m "$(MSG)"

migrate-down: ## Rollback last migration
	@$(COMPOSE_DEV) exec api alembic downgrade -1 || \
	(cd $(API_DIR) && alembic downgrade -1)

migrate-history: ## Show migration history
	@cd $(API_DIR) && alembic history --verbose

seed: ## Seed development data
	@echo "$(CYAN)Seeding development data...$(RESET)"
	@./infrastructure/scripts/seed.sh

##@ Testing

test: ## Run all tests (backend + frontend)
	@$(MAKE) test-api
	@$(MAKE) test-web

ci: ## Run pre-merge CI checks locally
	@$(MAKE) lint
	@$(MAKE) test

test-api: ## Run backend tests
	@echo "$(CYAN)Running backend tests...$(RESET)"
	@$(COMPOSE) -f docker-compose.test.yml run --rm api-test pytest -v --tb=short
	@$(COMPOSE) -f docker-compose.test.yml down

test-api-local: ## Run backend tests locally (requires local postgres)
	@cd $(API_DIR) && pytest -v --tb=short --cov=src --cov-report=term-missing

test-web: ## Run frontend tests
	@echo "$(CYAN)Running frontend tests...$(RESET)"
	@cd $(WEB_DIR) && npm test -- --run

test-watch: ## Run frontend tests in watch mode
	@cd $(WEB_DIR) && npm test

##@ Code Quality

lint: ## Run all linters
	@$(MAKE) lint-api
	@$(MAKE) lint-web

lint-api: ## Lint Python backend
	@echo "$(CYAN)Linting backend...$(RESET)"
	@cd $(API_DIR) && black --check . && isort --check-only . && flake8 . && mypy src/

lint-web: ## Lint TypeScript frontend
	@echo "$(CYAN)Linting frontend...$(RESET)"
	@cd $(WEB_DIR) && npm run lint && npx tsc --noEmit

format: ## Auto-format all code
	@$(MAKE) format-api
	@$(MAKE) format-web

format-api: ## Format Python code
	@echo "$(CYAN)Formatting backend...$(RESET)"
	@cd $(API_DIR) && black . && isort .

format-web: ## Format TypeScript code
	@echo "$(CYAN)Formatting frontend...$(RESET)"
	@cd $(WEB_DIR) && npm run format

##@ Docker

docker-build: ## Build all Docker images
	@echo "$(CYAN)Building Docker images...$(RESET)"
	@$(COMPOSE) build --no-cache

docker-build-api: ## Build API Docker image only
	@$(COMPOSE) build api

docker-build-web: ## Build web Docker image only
	@$(COMPOSE) build web

cd: ## Build Docker images locally (CD dry run)
	@$(MAKE) docker-build-api
	@$(MAKE) docker-build-web

##@ Utilities

health: ## Check health of all services
	@./infrastructure/scripts/healthcheck.sh

shell-api: ## Open shell in API container
	@$(COMPOSE_DEV) exec api /bin/bash

shell-db: ## Open psql shell in postgres container
	@$(COMPOSE_DEV) exec postgres psql -U $$(grep POSTGRES_USER .env | cut -d= -f2) $$(grep POSTGRES_DB .env | cut -d= -f2)

shell-redis: ## Open redis-cli in redis container
	@$(COMPOSE_DEV) exec redis redis-cli

clean: ## Stop containers and remove volumes (DESTRUCTIVE)
	@echo "$(RED)This will delete all data in Docker volumes!$(RESET)"
	@read -p "Are you sure? [y/N] " confirm && [ "$$confirm" = "y" ] || exit 0
	@$(COMPOSE_DEV) down -v --remove-orphans
	@echo "$(GREEN)Clean complete$(RESET)"

clean-cache: ## Remove Python and Node caches
	@find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null; true
	@find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null; true
	@find . -type d -name .mypy_cache -exec rm -rf {} + 2>/dev/null; true
	@find . -name "*.pyc" -delete 2>/dev/null; true
	@echo "$(GREEN)Cache cleared$(RESET)"

backup-db: ## Backup the database
	@./infrastructure/scripts/backup-db.sh

ps: ## Show running containers
	@$(COMPOSE_DEV) ps
