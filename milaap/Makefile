# Convenience wrappers for macOS/Linux. Every target is a plain command documented in README.md,
# so nothing here is required (Windows users run those commands directly).

PY := backend/.venv/bin/python

.PHONY: install migrate backend frontend check check-backend check-frontend e2e

install:
	python3 -m venv backend/.venv
	$(PY) -m pip install -e "backend[dev]"
	cd frontend && npm install

migrate:
	cd backend && .venv/bin/alembic upgrade head

backend:
	cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000

frontend:
	cd frontend && npm run dev

check-backend:
	cd backend && .venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/mypy app && .venv/bin/pytest -q

check-frontend:
	cd frontend && npm run typecheck && npm run lint && npm run format:check && npm test && npm run build

check: check-backend check-frontend

e2e:
	cd frontend && npm run test:e2e
