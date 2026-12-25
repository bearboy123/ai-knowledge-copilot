.PHONY: build test lint up down clean help
help:
	@echo "targets: build test lint up down clean"
build:
	pip install -e ".[dev]" && if [ -d web ]; then (cd web && npm ci && npm run build); fi
test:
	python -m pytest && if [ -d web ]; then (cd web && npm test); fi
lint:
	python -m ruff check . && if [ -d web ]; then (cd web && npm run lint); fi
up:
	docker compose up -d --build
down:
	docker compose down -v
clean:
	rm -rf .pytest_cache build dist *.egg-info data/index.json