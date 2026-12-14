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
MODEL    ?= openai/gpt-oss-120b

.PHONY: help env page-data page-publish up down restart logs ps status open dev api web test lint eval eval-llm clean

help: ## List the targets
	@grep -hE '^[a-zA-Z0-9_-]+:.*?## ' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}'

env: ## Create .env from .env.example (keeps an existing one)
	@test -f .env || { cp .env.example .env && echo "Created .env — set OPENROUTER_API_KEY for live runs"; }
	@test -d $(SITE_DIR) || echo "Warning: website repo not found at $(SITE_DIR) (set SITE_DIR)"

# ---- Project 01's page (lives in $(P01)/site until it is published) ------

PAGE_DIR := $(P01)/site
SITE_PAGE := $(SITE_DIR)/portfolio/document-intelligence

page-data: ## Copy runs and the gold set into the page's data/ folder
	cd $(P01) && python3 scripts/export_site_data.py site/data

page-publish: page-data ## Copy the page into the website repo (then commit it there)
	mkdir -p $(SITE_PAGE) && cp -r $(PAGE_DIR)/. $(SITE_PAGE)/
	rm -f $(SITE_PAGE)/data/gold_set.json  # the page only reads meta.json and the runs
	@echo "Copied to $(SITE_PAGE) — review and commit in the website repo"

# ---- Docker: the whole stack ----------------------------------------------

up: env page-data ## Build and start web + API in the background
	@mkdir -p $(SITE_PAGE)  # mount point for the page; empty, so git ignores it
	$(COMPOSE) up --build -d
	@echo "page: http://localhost:$(WEB_PORT)/portfolio/document-intelligence/"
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

# Batch evals run inside the API image, so they need Docker but not uv. The report lands in
# $(P01)/results (owned by you, not root) and is copied to the page right after.
EVAL_RUN = $(COMPOSE) run --rm --build --no-deps --user $$(id -u):$$(id -g) \
	-v $(CURDIR)/$(P01)/results:/app/results api-01 /app/.venv/bin/python -m contract_extraction

eval: env ## Keyword baseline over all 40 contracts, then refresh the page
	$(EVAL_RUN)
	@$(MAKE) --no-print-directory page-data

eval-llm: env ## Model over all 40 contracts (MODEL=..., default gpt-oss-120b), then refresh the page
	@grep -qE '^OPENROUTER_API_KEY=.+' .env || { echo "Set OPENROUTER_API_KEY in .env first"; exit 1; }
	$(EVAL_RUN) --extractor llm --model $(MODEL)
	@$(MAKE) --no-print-directory page-data

clean: ## Stop the stack and remove its images
	$(COMPOSE) down --rmi local
