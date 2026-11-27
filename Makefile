.PHONY: dev backend frontend

dev:
	$(MAKE) --no-print-directory --jobs=2 backend frontend

backend:
	cd backend && uv run uvicorn app.main:create_app --factory --reload --host 127.0.0.1 --port 8080

frontend:
	cd frontend && pnpm dev
