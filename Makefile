# Munshi. Everything here runs from a fresh clone with no API key.
PY ?= .venv/bin/python
export PYTHONPATH := backend:.
export PYTHONWARNINGS := ignore
CASE ?=

.PHONY: setup test golden data eval verify run api web clean

setup:            ## create .venv and install dependencies
	python3 -m venv .venv
	$(PY) -m pip install -q --upgrade pip
	$(PY) -m pip install -q -r requirements.txt

test:             ## unit, property, golden and end-to-end tests
	$(PY) -m pytest -q

golden:           ## the 5 hand-worked cases, both calculators
	$(PY) -m pytest -q tests/test_golden.py

data:             ## regenerate the committed eval set (deterministic; overwrites cases/)
	$(PY) -m datagen --n 20 --seed 2026 --out cases

eval:             ## run every case, verify it, score it against its answer key
	$(PY) -m evals --cases cases --out runs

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

clean:            ## remove run outputs (not the committed cases)
	$(PY) -c "import shutil; [shutil.rmtree(p, ignore_errors=True) for p in ('runs', 'var', '.pytest_cache')]"
