.PHONY: install dev-backend dev-frontend build test lint docker-up

install:
	cd backend && uv sync
	cd frontend && npm install

dev-backend:
	cd backend && uv run uvicorn times_over.main:app --reload --host 127.0.0.1 --port 8080

dev-frontend:
	cd frontend && npm run dev

build:
	cd frontend && npm run build

test:
	cd backend && uv run pytest -v
	cd frontend && npm test

lint:
	cd backend && uv run ruff check src tests

docker-up:
	docker compose -f docker-compose.yml -f docker-compose.local.yml up --build
