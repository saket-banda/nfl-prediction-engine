PYTHON ?= .venv/bin/python

.PHONY: check test privacy
check: privacy
	$(PYTHON) -m pip --no-cache-dir check
	$(PYTHON) -m ruff check src tests scripts
	$(PYTHON) -m ruff format --check src tests scripts
	$(PYTHON) -m nfl_prediction_engine
	$(MAKE) test

test:
	$(PYTHON) -m unittest discover -s tests -v

privacy:
	$(PYTHON) scripts/check_privacy.py
