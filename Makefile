# Munshi. Everything here runs from a fresh clone with no API key.
PY ?= .venv/bin/python
export PYTHONPATH := backend:.
export PYTHONWARNINGS := ignore
CASE ?=

.PHONY: setup test test-unit test-integration test-e2e golden data eval eval-stages verify run api web replay kit clean

setup:            ## create .venv and install dependencies
	python3 -m venv .venv
	$(PY) -m pip install -q --upgrade pip
	$(PY) -m pip install -q -r requirements.txt

test:             ## all three tiers in order; stops at the first tier that fails
	$(MAKE) test-unit && $(MAKE) test-integration && $(MAKE) test-e2e

test-unit:        ## tier 1: each tool and agent alone (fast, no files, no models)
	$(PY) -m pytest -q tests/unit

test-integration: ## tier 2: stages fed perfect inputs, golden cases, the two calculators against each other
	$(PY) -m pytest -q tests/integration

test-e2e:         ## tier 3: whole pipeline, verifier tamper tests, API
	$(PY) -m pytest -q tests/e2e

golden:           ## the 5 hand-worked cases, both calculators
	$(PY) -m pytest -q tests/integration/test_golden.py

data:             ## regenerate the committed eval set: 30 normal months + 20 hard ones (deterministic; overwrites cases/)
	$(PY) -m datagen --n 30 --seed 2026 --out cases
	$(PY) -m datagen --n 20 --seed 2027 --hard --prefix hard --out cases

eval:             ## run every case, verify it, score it against its answer key
	$(PY) -m evals --cases cases --out runs

eval-stages:      ## score each agent alone with perfect inputs from the answer keys
	$(PY) -m evals.stages --cases cases

run:              ## run one case: make run CASE=case-001-kirana
	@test -n "$(CASE)" || (echo "usage: make run CASE=case-001-kirana" && exit 2)
	$(PY) -m munshi run cases/$(CASE)/inputs --out runs/$(CASE) --oracle cases/$(CASE)/answer_key

verify:           ## verify filings: make verify CASE=case-001-kirana (default: every case in runs/)
	@if [ -n "$(CASE)" ]; then \
		$(PY) -m verifier runs/$(CASE)/outputs --inputs cases/$(CASE)/inputs; \
	else \
		test -d runs || $(MAKE) eval; \
		fail=0; for d in runs/*/outputs; do c=$$(basename $$(dirname $$d)); \
			if $(PY) -m verifier $$d --inputs cases/$$c/inputs > /dev/null; then echo "VERIFIED      $$c"; \
			else echo "NOT VERIFIED  $$c"; fail=1; fi; done; exit $$fail; \
	fi

api:              ## start the API on :8000
	cd backend && ../$(PY) -m uvicorn munshi.api:app --reload --port 8000

web:              ## start the web app on :3000
	cd frontend && npm install && npm run dev

replay:           ## re-record the sample months the web app replays (frontend/public/replay)
	$(PY) frontend/scripts/record_replay.py --archetype electronics --seed 101 --name sample-month
	$(PY) frontend/scripts/record_replay.py --archetype it_services --seed 42 --name it-services

kit:              ## build the downloadable demo month for the upload form (frontend/public/demo-kit)
	$(PY) frontend/scripts/build_kit.py

clean:            ## remove run outputs (not the committed cases)
	$(PY) -c "import shutil; [shutil.rmtree(p, ignore_errors=True) for p in ('runs', 'var', '.pytest_cache')]"
