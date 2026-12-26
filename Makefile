PYTHON ?= .venv/bin/python
.DEFAULT_GOAL := check

.PHONY: install doctor check test privacy dashboard-check
install:
	$(PYTHON) -m pip install -c requirements/dev-constraints.txt -e '.[dev,audit,model]'

doctor:
	$(PYTHON) scripts/check_environment.py

check: privacy
	$(PYTHON) -m pip --no-cache-dir check
	$(PYTHON) -m ruff check src tests scripts
	$(PYTHON) -m ruff format --check src tests scripts
	$(PYTHON) -m nfl_prediction_engine
	$(MAKE) test

test:
	$(PYTHON) -m pytest -q

dashboard-check:
	dashboard/.venv/bin/python -m pytest -q tests/test_dashboard_app.py tests/test_dashboard_data.py tests/test_market_benchmark.py

privacy:
	$(PYTHON) scripts/check_privacy.py

.PHONY: audit-fetch audit play-review history history-fetch
audit-fetch:
	$(PYTHON) -m nfl_prediction_engine.audit_inputs

audit:
	$(PYTHON) -m nfl_prediction_engine.audit

play-review:
	$(PYTHON) -m nfl_prediction_engine.play_review

history-fetch:
	$(PYTHON) -m nfl_prediction_engine.history --fetch

history:
	$(PYTHON) -m nfl_prediction_engine.history

.PHONY: slate-fetch slate-review verify-pushes
slate-fetch:
	$(PYTHON) -m nfl_prediction_engine.slate_review --fetch

slate-review:
	$(PYTHON) -m nfl_prediction_engine.push_evidence
	$(PYTHON) -m nfl_prediction_engine.slate_review

verify-pushes:
	$(PYTHON) -m nfl_prediction_engine.push_evidence --download

.PHONY: pilot-fetch pilot
pilot-fetch:
	$(PYTHON) -m nfl_prediction_engine.raw_pilot --fetch

pilot:
	$(PYTHON) -m nfl_prediction_engine.raw_pilot

.PHONY: ingest verify-ingest
ingest:
	$(PYTHON) -m nfl_prediction_engine.retrospective

verify-ingest:
	$(PYTHON) -m nfl_prediction_engine.retrospective --verify-only

.PHONY: validation-audit
validation-audit:
	$(PYTHON) -m nfl_prediction_engine.validation_audit

.PHONY: fold-audit
fold-audit:
	$(PYTHON) -m nfl_prediction_engine.fold_audit

.PHONY: timing-audit
timing-audit:
	$(PYTHON) -m nfl_prediction_engine.timing

.PHONY: coverage-fetch coverage-audit
coverage-fetch:
	$(PYTHON) -m nfl_prediction_engine.coverage_inputs

coverage-audit:
	$(PYTHON) -m nfl_prediction_engine.coverage_audit

.PHONY: parser-fetch parser-review
parser-fetch:
	$(PYTHON) -c 'from nfl_prediction_engine.parser_review import fetch; fetch()'

parser-review:
	$(PYTHON) -m nfl_prediction_engine.parser_review

.PHONY: p01-audit
p01-audit:
	$(PYTHON) -m nfl_prediction_engine.p01

.PHONY: p01-redundancy
p01-redundancy:
	$(PYTHON) -m nfl_prediction_engine.p01_redundancy
