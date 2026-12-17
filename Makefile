# make reproduce: fetch the pinned SkillCorner data, run every match, write results and figures.
PY ?= python

.PHONY: install data reproduce test
install:
	$(PY) -m pip install -e ".[dev]"
data:
	scripts/get_data.sh
reproduce: data
	$(PY) -m othernine
	cp outputs/figures/*.png docs/figures/
test:
	$(PY) -m pytest -q tests
