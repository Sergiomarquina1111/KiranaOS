ifeq ($(OS),Windows_NT)
  PY := backend\.venv\Scripts\python.exe
  PIP := backend\.venv\Scripts\python.exe -m pip
else
  PY := backend/.venv/bin/python
  PIP := backend/.venv/bin/python -m pip
endif

.PHONY: help setup dev demo test lint eval eval-voice eval-agent eval-forecast eval-score seed check-hygiene

help:
	@echo "Kirana OS v2 targets:"
	@echo "  make setup          Create venv and install backend dependencies"
	@echo "  make dev            Run FastAPI backend locally (port 8000)"
	@echo "  make demo           Seed 30d healthy shop, AUTH_MODE=dev, LLM_MODE=replay, bind 0.0.0.0:8000"
	@echo "  make test           Run backend pytest suite"
	@echo "  make lint           Run Python ruff/syntax checks and hygiene check"
	@echo "  make eval           Run AI/ML eval suites -> backend/evals/results/"
	@echo "  make eval-voice     Run Phase 2 Hinglish voice eval & ablation"
	@echo "  make eval-agent     Run Phase 3 Dukaan Copilot & redteam evals"
	@echo "  make eval-forecast  Run Phase 4 120d demand forecast backtest"
	@echo "  make eval-score     Run Phase 4 Dukaan Score & sensitivity eval"
	@echo "  make seed           Seed 30-day synthetic Kirana shop data"

setup:
	python -m venv backend/.venv
	$(PIP) install -r backend/requirements.txt -r backend/requirements-dev.txt

dev:
	cd backend && ../$(PY) -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

demo:
	cd backend && ../$(PY) -m scripts.run_demo

test:
	cd backend && ../$(PY) -m pytest -v

lint: check-hygiene
	cd backend && ../$(PY) -m ruff check app tests seed

eval: eval-voice

eval-voice:
	cd backend && ../$(PY) -m evals.eval_voice

eval-agent:
	cd backend && ../$(PY) -m evals.eval_agent

eval-forecast:
	cd backend && ../$(PY) -m evals.eval_forecast

eval-score:
	cd backend && ../$(PY) -m evals.eval_score

seed:
	cd backend && ../$(PY) -m seed.seed_shop

check-hygiene:
	@git ls-files | grep -E "\.venv|\.env$$|serviceAccountKey" && exit 1 || echo "Hygiene check passed."
