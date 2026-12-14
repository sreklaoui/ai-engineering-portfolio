# Launch the portfolio locally.
#   make up      -> web on http://localhost:8000/portfolio/ + API 01 on http://localhost:8765
#   make dev     -> same, without Docker (needs uv and python3)
# `make` alone lists the targets.

SHELL := /bin/bash
.DEFAULT_GOAL := help

COMPOSE  ?= docker compose
P01      := 01-document-intelligence
SITE_DIR ?= ../sreklaoui.github.io
WEB_PORT ?= 8000
API_PORT ?= 8765
MODEL    ?= google/gemini-2.5-flash

.PHONY: help env up down restart logs ps status open dev api web test lint eval eval-llm clean

help: ## List the targets
	@grep -hE '^[a-zA-Z0-9_-]+:.*?## ' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}'

env: ## Create .env from .env.example (keeps an existing one)
	@test -f .env || { cp .env.example .env && echo "Created .env — set OPENROUTER_API_KEY for live runs"; }
	@test -d $(SITE_DIR) || echo "Warning: website repo not found at $(SITE_DIR) (set SITE_DIR)"

# ---- Docker: the whole stack ----------------------------------------------

up: env ## Build and start web + API in the background
	$(COMPOSE) up --build -d
	@echo "web: http://localhost:$(WEB_PORT)/portfolio/"
	@echo "api: http://localhost:$(API_PORT)/api/status"

down: ## Stop the stack
	$(COMPOSE) down

restart: down up ## Rebuild and restart the stack

logs: ## Follow the stack's logs
	$(COMPOSE) logs -f

ps: ## Show the stack's containers
	$(COMPOSE) ps

status: ## Ask the local API if it is alive
	@curl -fsS http://localhost:$(API_PORT)/api/status && echo || echo "API not answering on :$(API_PORT)"

open: ## Open the demo page in the browser
	@url=http://localhost:$(WEB_PORT)/portfolio/document-intelligence/; \
		(command -v wslview >/dev/null && wslview $$url) || xdg-open $$url 2>/dev/null || echo $$url

# ---- Without Docker (uv + python3) ----------------------------------------

dev: env ## Run web + API locally without Docker (Ctrl+C stops both)
	@trap 'kill 0' INT TERM EXIT; \
		$(MAKE) --no-print-directory web & \
		$(MAKE) --no-print-directory api & \
		wait

api: ## Run API 01 with reload (port API_PORT, default 8765)
	cd $(P01) && set -a && { [ -f ../.env ] && . ../.env; true; } && set +a && \
		ALLOWED_ORIGINS=http://localhost:$(WEB_PORT),http://127.0.0.1:$(WEB_PORT) \
		PUBLIC_URL=http://localhost:$(WEB_PORT)/portfolio/document-intelligence/ \
		uv run uvicorn contract_extraction.asgi:app --reload --port $(API_PORT)

web: ## Serve the website repo (port WEB_PORT, default 8000)
	python3 -m http.server $(WEB_PORT) -d $(SITE_DIR)

# ---- Project 01 checks ----------------------------------------------------

test: ## Run project 01's tests
	cd $(P01) && uv run pytest -q

lint: ## Ruff + import contracts for project 01
	cd $(P01) && uv run ruff check src tests && uv run lint-imports

eval: ## Keyword baseline over the gold set
	cd $(P01) && uv run python -m contract_extraction

eval-llm: ## LLM run over the gold set (MODEL=..., needs OPENROUTER_API_KEY in .env)
	cd $(P01) && uv run python -m contract_extraction --extractor llm --model $(MODEL)

clean: ## Stop the stack and remove its images
	$(COMPOSE) down --rmi local
