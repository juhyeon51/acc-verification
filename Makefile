# Run with the project virtualenv activated (gcovr and pytest live in .venv).
CC      := gcc
CFLAGS  := -Wall -Wextra -std=c11 -fPIC --coverage
LDFLAGS := -shared --coverage

SRC_DIR    := src
BUILD_DIR  := build
REPORT_DIR := reports/coverage
LIB        := $(BUILD_DIR)/libhello.so
OBJS       := $(BUILD_DIR)/hello.o

PYTHON      ?= python
PYTEST      ?= pytest
PYTEST_ARGS ?=
GCOVR       ?= gcovr

.PHONY: build test lint coverage check clean env

build: $(LIB)

$(LIB): $(OBJS)
	$(CC) $(LDFLAGS) -o $@ $^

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

# Each recipe line runs only after the previous one succeeds, so the order
# holds even under `make -j`; any failure stops the chain immediately.
check:
	$(MAKE) clean
	$(MAKE) build
	$(MAKE) lint
	$(MAKE) test
	$(MAKE) coverage

env:
	@$(CC) --version | head -n 1
	@$(GCOVR) --version | head -n 1
	@$(MAKE) --version | head -n 1
	@cppcheck --version
	@$(PYTHON) --version
	@$(PYTEST) --version

clean:
	rm -rf $(BUILD_DIR) $(REPORT_DIR)
	find . -path ./.venv -prune -o \( -name '*.gcda' -o -name '*.gcno' -o -name '*.gcov' \) -type f -print -exec rm -f {} +
