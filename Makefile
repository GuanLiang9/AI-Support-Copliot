# ===========================================================================
# AI IT Support Copilot — developer convenience targets
# ===========================================================================
.DEFAULT_GOAL := help
COMPOSE := docker compose

.PHONY: help
help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

.PHONY: env
env: ## Create .env from the example if missing
	@test -f .env || cp .env.example .env

.PHONY: up
up: env ## Build and start the full stack (db + backend + frontend)
	$(COMPOSE) up --build

.PHONY: up-d
up-d: env ## Start the stack in the background
	$(COMPOSE) up --build -d

.PHONY: down
down: ## Stop the stack
	$(COMPOSE) down

.PHONY: clean
clean: ## Stop the stack and remove volumes (DESTROYS DATA)
	$(COMPOSE) down -v

.PHONY: logs
logs: ## Tail backend logs
	$(COMPOSE) logs -f backend

.PHONY: test
test: ## Run the backend test suite
	cd backend && pytest -q

.PHONY: install
install: ## Install backend deps locally (for IDE / non-docker dev)
	cd backend && pip install -r requirements.txt

.PHONY: fmt
fmt: ## Format/lint check (ruff if installed)
	cd backend && (ruff check app || true)
