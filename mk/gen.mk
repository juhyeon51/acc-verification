# mk/gen.mk — AI test generation (W4)
#
# Rules shared by all mk/*.mk files (docs/interfaces.md section 0): prefix GEN_/gen-,
# read by `-include mk/*.mk` at the end of the Makefile. No API calls here: the tests
# use a fake client and write only to pytest's tmp_path.

GEN_PYTHON ?= python3
GEN_PYTEST := $(GEN_PYTHON) -m pytest -q -o addopts=""

.PHONY: gen-test

gen-test: toy
	$(GEN_PYTEST) gen/tests

CHECK_EXTRA += gen-test
