PID_FILE := .server.pid
LOG_FILE := server.log

# Read PORT from .env, fall back to 8000
PORT := $(shell grep -s '^PORT=' .env | cut -d= -f2 | tr -d ' ')
ifeq ($(PORT),)
  PORT := 8000
endif

IMAGE    := many-opinions

.PHONY: help install lint format start stop restart status logs health run clean docker-build docker-run docker-stop

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

install: ## Install dependencies via uv
	uv sync
	@echo "Done. Copy .env.example to .env and set your API keys."

lint: ## Run Ruff linter
	uv run ruff check .

format: ## Run Ruff formatter
	uv run ruff format .

start: ## Start server in background
	@if [ -f $(PID_FILE) ] && kill -0 $$(cat $(PID_FILE)) 2>/dev/null; then \
		echo "Server already running (PID $$(cat $(PID_FILE)))"; \
	else \
		uv run server.py >> $(LOG_FILE) 2>&1 & \
		echo $$! > $(PID_FILE); \
		sleep 1; \
		if kill -0 $$(cat $(PID_FILE)) 2>/dev/null; then \
			echo "Server started (PID $$(cat $(PID_FILE))) on port $(PORT)"; \
		else \
			echo "Server failed to start. Check $(LOG_FILE)"; \
			rm -f $(PID_FILE); \
			exit 1; \
		fi; \
	fi

stop: ## Stop server
	@if [ -f $(PID_FILE) ]; then \
		kill $$(cat $(PID_FILE)) 2>/dev/null && echo "Server stopped" || echo "Server not running"; \
		rm -f $(PID_FILE); \
	else \
		echo "No PID file found"; \
	fi

restart: stop start ## Restart server

status: ## Show server status
	@if [ -f $(PID_FILE) ] && kill -0 $$(cat $(PID_FILE)) 2>/dev/null; then \
		echo "Running (PID $$(cat $(PID_FILE)), port $(PORT))"; \
	else \
		echo "Stopped"; \
		rm -f $(PID_FILE) 2>/dev/null; \
	fi

logs: ## Tail server logs
	@tail -f $(LOG_FILE)

health: ## Check server health via MCP initialize
	@curl -sf -X POST http://localhost:$(PORT)/mcp \
		-H "Content-Type: application/json" \
		-H "Accept: application/json" \
		-d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"health","version":"1.0"}}}' \
		| python3 -m json.tool && echo "" || echo "Server not responding"

run: ## Run server in foreground
	uv run server.py

clean: stop ## Stop server and remove logs/pid
	rm -f $(LOG_FILE) $(PID_FILE)

docker-build: ## Build Docker image
	docker build -t $(IMAGE) .

docker-run: ## Run in Docker (pass API keys via .env)
	docker run -d --name $(IMAGE) --env-file .env -p $(PORT):$(PORT) $(IMAGE)
	@echo "Container '$(IMAGE)' started on port $(PORT)"

docker-stop: ## Stop Docker container
	docker rm -f $(IMAGE) 2>/dev/null && echo "Container stopped" || echo "Container not running"
