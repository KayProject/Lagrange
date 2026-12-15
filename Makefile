.PHONY: setup up down data ingest web serve smoke dev baseline run probes report eval mark

PY = uv run python
DATASET ?= legal

setup:
	uv sync
	mkdir -p .hydradb/store .hydradb/cache
	@test -s .hydradb/auth-token || openssl rand -hex 32 > .hydradb/auth-token
	@test -f .env || cp .env.example .env

up:
	docker compose up -d
	@until curl -sf http://127.0.0.1:18443/healthz > /dev/null; do sleep 1; done
	@echo "HydraDB ready on bolt://127.0.0.1:17687"

down:
	docker compose down

data:
	$(PY) scripts/download_data.py

# Load a corpus into SelfGraph as dated, versioned facts. No model calls.
ingest:
	$(PY) -m lagrange.ingest --dataset $(DATASET)

web:
	cd web && npm ci && npm run build

# API and web app on http://localhost:8600
serve:
	uv run uvicorn lagrange.api:app --port 8600

# 50 stratified legal questions, both systems: a plumbing check, not a tuning set.
smoke:
	$(PY) -m lagrange.baselines --dataset legal --set smoke
	$(PY) -m lagrange.run --dataset legal --set smoke
	$(PY) -m lagrange.report --dataset legal --set smoke

# 120 stratified software questions: the only set used for tuning.
dev:
	$(PY) -m lagrange.baselines --dataset software --set dev
	$(PY) -m lagrange.run --dataset software --set dev
	$(PY) -m lagrange.report --dataset software --set dev

baseline:
	$(PY) -m lagrange.baselines --dataset legal --set full

run:
	$(PY) -m lagrange.run --dataset legal --set full

probes:
	$(PY) -m lagrange.baselines --dataset legal --set probes
	$(PY) -m lagrange.run --dataset legal --set probes

report:
	$(PY) -m lagrange.report --dataset legal --set full

# Every published number: both systems on all 547 questions and the 97 probes, marked by the judge panel.
eval:
	$(PY) -m lagrange.baselines --dataset legal --set full --answer-only
	$(PY) -m lagrange.run --dataset legal --set full --answer-only
	$(PY) -m lagrange.baselines --dataset legal --set probes --answer-only
	$(PY) -m lagrange.run --dataset legal --set probes --answer-only
	$(PY) eval/mark.py
	$(PY) -m lagrange.report --dataset legal --set full

mark:
	$(PY) eval/mark.py
