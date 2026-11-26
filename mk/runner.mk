# mk/runner.mk — C1 scenario runner (W2)
#
# Rules shared by all mk/*.mk files (docs/interfaces.md section 0):
#   - Prefix variables and targets with the task name (RUNNER_, runner-).
#   - Build outputs stay outside build/ (build/ is for `make coverage` only).
#   - Read by `-include mk/*.mk` at the end of the Makefile; the default goal is unchanged.

RUNNER_BUILD  := build-runner
RUNNER_LIB    := $(RUNNER_BUILD)/libacc.so
# Product code + layout tables (measurement tool, traceability/csrc/). No --coverage here.
RUNNER_SRCS   := src/acc.c traceability/csrc/acc_layout.c
RUNNER_CFLAGS := -std=c11 -Wall -Wextra -Werror -O0 -g -fPIC
RUNNER_PYTHON ?= python3
RUNNER_PYTEST := $(RUNNER_PYTHON) -m pytest -q -o addopts=""

.PHONY: runner-build runner-test runner-clean

runner-build: $(RUNNER_LIB)

$(RUNNER_LIB): $(RUNNER_SRCS) src/acc.h
	@mkdir -p $(RUNNER_BUILD)
	$(CC) $(RUNNER_CFLAGS) -shared -o $@ $(RUNNER_SRCS)

# Explicit path only: never collects tests/ (tests/baseline is the student's).
runner-test: toy runner-build
	$(RUNNER_PYTEST) runner/tests

runner-clean:
	rm -rf $(RUNNER_BUILD)

CHECK_EXTRA += runner-test
