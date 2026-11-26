# mk/toy.mk — 장난감 검증 대상 (W0)
#
# 규칙(모든 mk/*.mk 공통, docs/interfaces.md 0절):
#   - 변수와 타깃 이름에 작업 접두어를 붙인다 (여기서는 TOY_, toy-). 공용 Makefile 변수를 덮어쓰지 않는다.
#   - 빌드 산출물은 build/ 밖에 둔다. build/ 아래의 .gcno는 `make coverage`가 읽는다.
#   - 이 파일은 Makefile 끝의 `-include mk/*.mk`로 읽힌다. 기본 목표(첫 타깃)는 바뀌지 않는다.

TOY_DIR    := toy
TOY_BUILD  := build-toy
TOY_LIB    := $(TOY_BUILD)/libthermo.so
TOY_CFLAGS := -std=c11 -Wall -Wextra -Werror -O0 -g -fPIC
TOY_PYTHON ?= python3
# 공용 pytest.ini에는 현재 addopts가 없다. 나중에 추가되어도 장난감 테스트에 섞이지 않게 미리 비운다
TOY_PYTEST := $(TOY_PYTHON) -m pytest -q -o addopts=""

.PHONY: toy toy-test toy-clean

toy: $(TOY_LIB)

$(TOY_LIB): $(TOY_DIR)/thermo.c $(TOY_DIR)/thermo.h
	@mkdir -p $(TOY_BUILD)
	$(CC) $(TOY_CFLAGS) -shared -o $@ $(TOY_DIR)/thermo.c

toy-test: toy
	$(TOY_PYTEST) $(TOY_DIR)/tests contracts/tests

toy-clean:
	rm -rf $(TOY_BUILD)

CHECK_EXTRA += toy-test
