# make install, then any of the others. PY picks the Python.
PY ?= python

.PHONY: install demo review test check figures
install:
	$(PY) -m pip install -e ".[dev]"
demo:
	$(PY) -m othernine demo --open
review:
	$(PY) -m othernine review 1996436 --open
test:
	$(PY) -m pytest -q
check:            # every published number, on the ten test matches (first time: about 900 MB)
	$(PY) -m othernine check -o docs/results.json
	$(PY) scripts/results.py
figures: check    # needs: pip install -e ".[figures]"
	$(PY) scripts/figures.py
