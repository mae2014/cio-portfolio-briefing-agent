PY ?= python
CONFIG ?= config/example.yaml
DATA ?= data/sample
OUT ?= output

.PHONY: install install-ui-test test e2e lint sast audit check check-data run validate frontend demo public-demo examples serve hooks

install:            ## engine, contract validator and developer tools
	$(PY) -m pip install -e '.[dev]'

install-ui-test:    ## optional: headless browser for the frontend parity tests
	$(PY) -m pip install -e '.[dev,ui-test]'
	$(PY) -m playwright install chromium

test:               ## unit, contract, end-to-end (and frontend parity when Playwright is installed)
	$(PY) -m pytest

e2e:                ## only the integration chain: engine -> run_output.json -> contract -> frontend
	$(PY) -m pytest tests/test_end_to_end.py tests/test_frontend_parity.py contract/tests -v

lint:
	$(PY) -m ruff check .

audit:
	$(PY) -m pip_audit -r requirements.txt -r requirements-llm.txt

sast:               ## static analysis (Bandit): medium or high findings fail; low ones are triaged in docs/security/SAST-TRIAGE.md
	$(PY) -m bandit -q -r src scripts -ll

check: test lint sast audit  ## all quality checks: pytest, ruff, bandit, pip-audit (network required)

check-data:         ## validate inputs only, no briefing
	cio-briefing --config $(CONFIG) --data-dir $(DATA) --check-only

run:                ## engine run + export + contract validation (exit 3 if data quality blocks verification)
	cio-briefing --config $(CONFIG) --data-dir $(DATA) --output $(OUT)/briefing.md --run-output $(OUT)/run_output.json
	$(PY) contract/validate_contract.py $(OUT)/run_output.json --report $(OUT)/validation_report.json

validate:           ## re-validate an existing export
	$(PY) contract/validate_contract.py $(OUT)/run_output.json --report $(OUT)/validation_report.json

frontend: run       ## rebuild frontend/index.html around a fresh engine run
	$(PY) scripts/build_frontend.py --run-output $(OUT)/run_output.json

demo: frontend      ## rebuild, then open frontend/index.html in a browser
	@echo "Open frontend/index.html in your browser, then import $(OUT)/run_output.json from the Data quality page."

public-demo: run    ## build the public demo in dist/demo (static, fictitious review, no request; deploys nothing)
	$(PY) scripts/build_demo.py

serve: frontend     ## open the local workspace at http://127.0.0.1:8765 (your files stay on this computer)
	$(PY) -m cio_agent.server

examples:           ## regenerate contract/examples from real engine runs
	$(PY) contract/examples/regenerate.py

hooks:  ## Refuse any push unless make check passes
	git config core.hooksPath scripts/hooks
