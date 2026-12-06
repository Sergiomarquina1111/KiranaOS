ifeq ($(OS),Windows_NT)
  PY := backend\.venv\Scripts\python.exe
  PIP := backend\.venv\Scripts\python.exe -m pip
else
  PY := backend/.venv/bin/python
  PIP := backend/.venv/bin/python -m pip
endif

.PHONY: help setup dev demo test test-cov test-flutter test-all lint eval eval-all eval-voice eval-agent eval-forecast eval-score eval-policy eval-score-validity seed check-hygiene

help:
	@echo "Kirana OS v2 targets:"
	@echo "  make setup               Create venv and install backend dependencies"
	@echo "  make dev                 Run FastAPI backend locally (port 8000)"
	@echo "  make demo                Seed 30d healthy shop, AUTH_MODE=dev, LLM_MODE=replay, bind 0.0.0.0:8000"
	@echo "  make test                Run backend pytest suite"
	@echo "  make test-cov            Run backend pytest suite with coverage report"
	@echo "  make test-flutter        Run flutter analyze and flutter test"
	@echo "  make test-all            Run lint, backend coverage tests, and Flutter tests"
	@echo "  make lint                Run Python ruff checks and hygiene check"
	@echo "  make eval                Run Phase 2 voice eval"
	@echo "  make eval-all            Run all backend eval suites -> backend/evals/results/"
	@echo "  make eval-voice          Run Phase 2 Hinglish voice eval & ablation"
	@echo "  make eval-agent          Run Phase 3 Dukaan Copilot & redteam evals"
	@echo "  make eval-forecast       Run Phase 4 120d demand forecast backtest"
	@echo "  make eval-score          Run Phase 4 Dukaan Score & sensitivity eval"
	@echo "  make eval-policy         Run Phase 6 120d inventory policy simulation (20 seeds)"
	@echo "  make eval-score-validity Run Phase 6 200-shop synthetic score validity check"
	@echo "  make seed                Seed 30-day synthetic Kirana shop data"

setup:
	python -m venv backend/.venv
	$(PIP) install -r backend/requirements.txt -r backend/requirements-dev.txt

dev:
	cd backend && ../$(PY) -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

demo:
	cd backend && ../$(PY) -m scripts.run_demo

test:
	cd backend && ../$(PY) -m pytest -v

test-cov:
	cd backend && ../$(PY) -m pytest -v --cov=app --cov-report=term-missing

test-flutter:
	flutter analyze && flutter test

test-all: lint test-cov test-flutter

lint: check-hygiene
	cd backend && ../$(PY) -m ruff check app tests seed evals mcp_server scripts

eval: eval-voice

eval-voice:
	cd backend && ../$(PY) -m evals.eval_voice

eval-agent:
	cd backend && ../$(PY) -m evals.eval_agent

eval-forecast:
	cd backend && ../$(PY) -m evals.eval_forecast

eval-score:
	cd backend && ../$(PY) -m evals.eval_score

eval-policy:
	cd backend && ../$(PY) -m evals.eval_policy

eval-score-validity:
	cd backend && ../$(PY) -m evals.eval_score_validity

eval-all: eval-voice eval-agent eval-forecast eval-score eval-policy eval-score-validity

seed:
	cd backend && ../$(PY) -m seed.seed_shop

check-hygiene:
	@git ls-files | grep -E "(\.venv|^\.env$$|/\.env$$|serviceAccountKey)" && exit 1 || echo "Hygiene check passed."
	@grep -rn "mock_data" lib && exit 1 || echo "Clean lib/ check passed."
