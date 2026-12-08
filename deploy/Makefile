.PHONY: help dev dev-frontend build test lint docker-build docker-up

help:
	@echo "Prisma Development & Deployment Commands:"
	@echo "  make dev           - Run Prisma backend + Web Control Center (:8765)"
	@echo "  make dev-frontend  - Run Vite React dev server (:5173) with API proxy"
	@echo "  make build         - Validate JS modules & build React+Vite SPA -> src/web/static/dist"
	@echo "  make test          - Run full automated test suite"
	@echo "  make lint          - Check Python & JS syntax"
	@echo "  make docker-up     - Build and start Prisma container via docker compose"

dev:
	python3 run.py --web

dev-asgi:
	uvicorn src.web.asgi_app:create_app --factory --host 127.0.0.1 --port 8765 --reload

dev-frontend:
	cd frontend && npm run dev

build:
	python3 scripts/build_frontend.py

test:
	python3 run.py --test

lint:
	python3 -m compileall -q src tests
	@for f in $$(find src/web/static/js -name "*.js" | sort); do node --check "$$f" || exit 1; done

docker-build:
	docker build -t prisma-coding-agent:latest .

docker-up:
	docker compose up -d --build

sdk:
	python3 scripts/generate_sdk.py

loadtest:
	python3 scripts/load_test.py --url http://127.0.0.1:8765/healthz --requests 100 --concurrency 10
