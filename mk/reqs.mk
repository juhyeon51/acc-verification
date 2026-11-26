# mk/reqs.mk — requirement loader (W1, contract C3; brief 11, A3 step 5)
#
# Rules shared by all mk/*.mk files (docs/interfaces.md section 0):
#   - Prefix variables and targets with the task name (REQS_, reqs-). Do not override shared Makefile variables.
#   - This file is read by `-include mk/*.mk` at the end of the Makefile; the default goal is unchanged.

REQS_PYTHON ?= python3
# Empty addopts so a future shared pytest.ini setting does not leak into these tests (same as toy.mk)
REQS_PYTEST := $(REQS_PYTHON) -m pytest -q -o addopts=""

.PHONY: reqs-test

# Loads requirements/requirements.yaml (36 items, R-024 ASIL inheritance, transition table refs)
# and checks that each deliberate breakage of a temporary copy is rejected.
reqs-test:
	$(REQS_PYTEST) traceability/tests/test_requirements_loader.py

CHECK_EXTRA += reqs-test
