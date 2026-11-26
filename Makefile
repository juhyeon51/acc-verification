# Run with the project virtualenv activated (gcovr and pytest live in .venv).
CC      := gcc
# -O0: build/ is the coverage build; keep function boundaries for per-function
# tracing and mutation (decision 004). gcc's default is -O0 too; stated explicitly.
CFLAGS  := -Wall -Wextra -std=c11 -fPIC -O0 --coverage
LDFLAGS := -shared --coverage

SRC_DIR    := src
BUILD_DIR  := build
REPORT_DIR := reports/coverage
LIB        := $(BUILD_DIR)/libhello.so
OBJS       := $(BUILD_DIR)/hello.o
# ACC product code (src/acc.c). Warnings are errors here to keep the warning count at 0.
ACC_LIB    := $(BUILD_DIR)/libacc.so
ACC_OBJS   := $(BUILD_DIR)/acc.o

PYTHON      ?= python
PYTEST      ?= pytest
PYTEST_ARGS ?=
GCOVR       ?= gcovr

.PHONY: build test lint coverage check clean env build-trace trace trace-b clean-trace lint-tools

# Per-test coverage spike (decision 001). Kept outside build/ on purpose:
# `make coverage` scans build/ recursively and would pick up these .gcno files.
TRACE_DIR  := build-trace
TRACE_LIB  := $(TRACE_DIR)/libhello.so
TRACE_OBJS := $(TRACE_DIR)/hello.o $(TRACE_DIR)/gcov_control.o
# Measurement-tool C code lives outside src/ (src/ = product code only).
TRACE_CSRC := traceability/csrc

build: $(LIB) $(ACC_LIB)

$(LIB): $(OBJS)
	$(CC) $(LDFLAGS) -o $@ $^

$(ACC_LIB): $(ACC_OBJS)
	$(CC) $(LDFLAGS) -o $@ $^

$(BUILD_DIR)/acc.o: $(SRC_DIR)/acc.c $(SRC_DIR)/acc.h
	@mkdir -p $(BUILD_DIR)
	$(CC) $(CFLAGS) -Werror -c -o $@ $<

$(BUILD_DIR)/%.o: $(SRC_DIR)/%.c $(SRC_DIR)/hello.h
	@mkdir -p $(BUILD_DIR)
	$(CC) $(CFLAGS) -c -o $@ $<

# Delete old .gcda first so coverage reflects only this test run (no accumulation).
test: build
	find $(BUILD_DIR) -name '*.gcda' -type f -delete
	$(PYTEST) tests/baseline -v $(PYTEST_ARGS)

# Report only: reads the .gcda files left by the last `make test`.
# Prints line + branch tables, then a summary (lines/functions/branches) last.
coverage:
	@if ! find $(BUILD_DIR) -name '*.gcda' -type f 2>/dev/null | grep -q .; then \
		echo "error: no .gcda files in $(BUILD_DIR)/; run 'make test' first" >&2; \
		exit 1; \
	fi
	@mkdir -p $(REPORT_DIR)
	$(GCOVR) --root . --filter $(SRC_DIR)/ \
		--txt --txt-metric line --txt-metric branch \
		--html-details $(REPORT_DIR)/index.html \
		--json $(REPORT_DIR)/coverage.json --json-pretty \
		--txt-summary \
		$(BUILD_DIR)/

lint:
	cppcheck --enable=warning,style,performance,portability --error-exitcode=1 --std=c11 $(SRC_DIR)/

# Measurement-tool C code (decision 001): a bug here would taint every
# experiment result, so lint it both without and with ACC_GCOV_CONTROL.
lint-tools:
	cppcheck --enable=warning,style,performance,portability --error-exitcode=1 --std=c11 -UACC_GCOV_CONTROL $(TRACE_CSRC)/
	cppcheck --enable=warning,style,performance,portability --error-exitcode=1 --std=c11 -DACC_GCOV_CONTROL $(TRACE_CSRC)/

# Each recipe line runs only after the previous one succeeds, so the order
# holds even under `make -j`; any failure stops the chain immediately.
check:
	$(MAKE) clean
	$(MAKE) build
	$(MAKE) lint
	$(MAKE) lint-tools
	$(MAKE) test
	$(MAKE) coverage
	@for t in $(CHECK_EXTRA); do $(MAKE) $$t || exit 1; done

env:
	@$(CC) --version | head -n 1
	@$(GCOVR) --version | head -n 1
	@$(MAKE) --version | head -n 1
	@cppcheck --version
	@$(PYTHON) --version
	@$(PYTEST) --version

# --- Per-test coverage (traceability spike, decision 001) -------------------
# Coverage build that also exposes cov_reset()/cov_dump() (method B).
build-trace: $(TRACE_LIB)

$(TRACE_LIB): $(TRACE_OBJS)
	$(CC) $(LDFLAGS) -o $@ $^

$(TRACE_DIR)/hello.o: $(SRC_DIR)/hello.c $(SRC_DIR)/hello.h
	@mkdir -p $(TRACE_DIR)
	$(CC) $(CFLAGS) -DACC_GCOV_CONTROL -c -o $@ $<

$(TRACE_DIR)/gcov_control.o: $(TRACE_CSRC)/gcov_control.c $(TRACE_CSRC)/gcov_control.h
	@mkdir -p $(TRACE_DIR)
	$(CC) $(CFLAGS) -DACC_GCOV_CONTROL -c -o $@ $<

# Method A: one pytest process per test.
trace: build
	$(PYTHON) traceability/per_test_coverage.py

# Method B: one pytest process, gcov reset/dump around each test.
# The script rebuilds build-trace/ itself (make -B), since `make clean`
# deletes .gcno files everywhere but leaves the .o/.so there.
trace-b:
	$(PYTHON) traceability/per_test_coverage_b.py

clean-trace:
	rm -rf $(TRACE_DIR)

clean:
	rm -rf $(BUILD_DIR) $(REPORT_DIR)
	find . -path ./.venv -prune -o \( -name '*.gcda' -o -name '*.gcno' -o -name '*.gcov' \) -type f -print -exec rm -f {} +

# 작업별 make 타깃 (docs/interfaces.md 0절). 반드시 파일 끝에 둔다.
CHECK_EXTRA :=
-include mk/*.mk
