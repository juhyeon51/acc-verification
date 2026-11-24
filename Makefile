# Run with the project virtualenv activated (gcovr and pytest live in .venv).
CC      := gcc
CFLAGS  := -Wall -Wextra -std=c11 -fPIC --coverage
LDFLAGS := -shared --coverage

SRC_DIR   := src
BUILD_DIR := build
LIB       := $(BUILD_DIR)/libhello.so
OBJS      := $(BUILD_DIR)/hello.o

.PHONY: build coverage lint clean

build: $(LIB)

$(LIB): $(OBJS)
	$(CC) $(LDFLAGS) -o $@ $^

$(BUILD_DIR)/%.o: $(SRC_DIR)/%.c $(SRC_DIR)/hello.h
	@mkdir -p $(BUILD_DIR)
	$(CC) $(CFLAGS) -c -o $@ $<

# Run the tests first (pytest tests/baseline) so that .gcda files exist.
coverage:
	gcovr --root . --filter $(SRC_DIR)/ $(BUILD_DIR)/

lint:
	cppcheck --enable=warning,style,performance,portability --error-exitcode=1 --std=c11 $(SRC_DIR)/

clean:
	rm -rf $(BUILD_DIR)
	find . -path ./.venv -prune -o \( -name '*.gcda' -o -name '*.gcno' -o -name '*.gcov' \) -type f -print -exec rm -f {} +
