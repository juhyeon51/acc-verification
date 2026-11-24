# 결정 기록

## 결정 000 (보류): MC/DC 측정 여부

- 기록일: 2026-11-24
- 상태: **보류**
- 내용: 현재 gcc 13.3은 `-fcondition-coverage` 미지원. 요구사항 v1.0 동결 시점까지 gcc-14 도입 여부를 결정한다.

### 확인 사항
- `gcc -fcondition-coverage` → `unrecognized command-line option` (gcc 13.3.0)
- gcovr 8.8 의 `--txt-metric condition` 은 지원되지만, gcc 13 데이터로는 조건 수가 0으로 나온다.
- gcovr `--decisions` 는 gcc 13에서도 동작하지만 소스 텍스트 기반 휴리스틱이라 MC/DC를 대신할 수 없다 (상세: [environment.md](environment.md)).

### gcc-14 설치 가능 여부 (`apt-cache policy gcc-14`, 설치하지 않음)

```
gcc-14:
  Installed: (none)
  Candidate: 14.2.0-4ubuntu2~24.04.1
  Version table:
     14.2.0-4ubuntu2~24.04.1 500
        500 http://archive.ubuntu.com/ubuntu noble-updates/universe amd64 Packages
        500 http://security.ubuntu.com/ubuntu noble-security/universe amd64 Packages
     14-20240412-0ubuntu1 500
        500 http://archive.ubuntu.com/ubuntu noble/universe amd64 Packages
```

→ Ubuntu 공식 저장소(universe)의 `gcc-14` 14.2.0 패키지로 설치할 수 있다.

### 도입 시 예상 변경
- `CC=gcc-14`, `CFLAGS += -fcondition-coverage`
- gcovr `--txt-metric condition` 추가
- 컴파일러가 바뀌므로 기존 커버리지 결과와 비교할 때 컴파일러 버전을 함께 기록해야 한다.

## 결정 001: 테스트별 커버리지 수집 방식

- 기록일: 2026-11-24
- 상태: **채택: 방법 B (한 프로세스 안에서 `__gcov_reset`/`__gcov_dump`)**. 방법 A는 검증용 기준 구현으로 남긴다.
- 대상: hello 예제(`clamp_int`, 테스트 3개). gcc 13.3.0, gcovr 8.8, pytest 9.2.0

### 배경
pytest는 모든 테스트를 한 프로세스에서 실행하고, gcov는 프로세스가 끝날 때 `.gcda`를 한 번만 쓴다. 그래서 기존 `make test` → `make coverage` 경로로는 테스트별 커버리지를 구분할 수 없다.

### 두 방법
| | 방법 A (`make trace`) | 방법 B (`make trace-b`) |
|---|---|---|
| 원리 | 테스트마다 `.gcda` 삭제 → 별도 pytest 프로세스 → gcovr | 한 pytest 프로세스 안에서 테스트 전에 reset, 테스트 후에 `.gcda` 삭제 → dump → gcovr |
| 구현 | `traceability/per_test_coverage.py` | `traceability/csrc/gcov_control.{c,h}`, `traceability/gcov_plugin.py`, `traceability/per_test_coverage_b.py` |
| 출력 | `traceability/out/per_test_coverage.json` | `traceability/out/per_test_coverage_b.json` |

### 검증 결과 (두 방법 모두 통과, 스크립트가 자동 검사)
- 테스트별 결과가 서로 다르다. 범위 안 테스트는 라인 3·5·8·11과 분기 5#1·8#1만 실행하고, 하한/상한 쪽 라인(6, 9)과 분기(5#0, 8#0)는 실행하지 않는다.
- 테스트별 합집합이 `make test && make coverage`의 결과(라인 6개 + 분기 4개 = 10개 항목)와 일치한다.
- leave-one-out 검사도 통과했다. `make test PYTEST_ARGS="--deselect <T>"` 후 `make coverage`에서 빠진 항목과 테스트별 JSON에서 T에만 있는 항목이 3개 테스트 모두 같았다.
  - 상한 초과 테스트: `src/hello.c:8#br0, src/hello.c:9`
  - 하한 미만 테스트: `src/hello.c:5#br0, src/hello.c:6`
  - 범위 안 테스트: `src/hello.c:8#br1, src/hello.c:11`
- A와 B의 결과가 일치한다(3개, 100개, 300개 모두).

### 실행 시간 (WSL2, 테스트별 수집 단계만 측정)
| 테스트 수 | 방법 A | 방법 B | 비고 |
|---|---|---|---|
| 3 (3회) | 1.31 / 1.24 / 1.26 s | 0.47 / 0.46 / 0.46 s | A에는 수집 단계 약 0.3 s 포함 |
| 100 | 30.7 s (pytest 23.9 + gcovr 6.4) | 7.0 s (gcovr 6.7) | |
| 300 | 93.0 s (pytest 73.2 + gcovr 19.6) | 20.8 s (gcovr 20.2) | |

- 테스트 하나당 비용: A 약 0.31 s(프로세스 시작·pytest 초기화 0.24 + gcovr 0.065), B 약 0.07 s(거의 전부 gcovr).
- 100개·300개 측정에는 `clamp_int`를 parametrize로 늘린 임시 테스트 파일을 썼다. 위치는 **저장소 밖**인 세션 scratchpad `/tmp/claude-1000/<project>/<session>/scratchpad/scale/test_scale_{100,300}.py`이고, 측정 후 **삭제했다**. tests/ 에는 추가하지 않았다.

### 선택 이유
1. ACC 테스트가 300개면 A는 약 1.5분, B는 약 20초다. 차이는 테스트 수에 비례해 커진다. A는 테스트마다 Python, pytest, ctypes 로드를 다시 하므로 줄일 수 없는 고정 비용이 있다.
2. B의 남은 비용은 거의 전부 테스트마다 gcovr를 실행하는 시간이다. dump한 `.gcda`를 테스트별 디렉터리에 보관해 두었다가 마지막에 한 번에 처리하거나 `gcov --json-format`을 직접 쓰면 더 줄일 수 있다(아직 구현하지 않음).
3. B는 pytest를 평소처럼 한 번 실행하므로 session/module fixture와 테스트 순서가 일반 실행과 같다.

### 방법 B에서 확인한 사항과 주의점
- **공유 라이브러리에서 호출 가능하다.** 다만 직접 호출은 안 된다. `--coverage`는 libgcov.a를 .so에 정적으로 링크한다. 이때 `__gcov_reset`/`__gcov_dump`(`nm`으로 보면 libgcov.a에 `T`로 있음)는 참조하는 코드가 없으면 .so에 들어가지 않는다. 그래서 기존 `build/libhello.so`의 `nm -D`에는 없었다.
  `cov_reset()`/`cov_dump()` 래퍼(`ACC_GCOV_CONTROL` 매크로가 있을 때만 컴파일)가 이 둘을 참조하게 하자 링크되었고, ctypes로 호출할 수 있게 되었다.
- `__gcov_dump`는 기존 `.gcda`에 **병합**하므로 dump하기 전에 `.gcda`를 지워야 한다. dump한 뒤에는 "dumped" 플래그 때문에 다음 dump가 무시되는데, reset이 이 플래그를 해제한다. 그래서 순서는 reset → 테스트(setup/call/teardown) → `.gcda` 삭제 → dump여야 한다.
- 코드 위치는 setup~teardown 전체를 그 테스트 몫으로 본다. 수집 시점(import)에 실행된 C 코드는 어느 테스트에도 들어가지 않는다.
- trace 빌드는 `build/` 밖의 `build-trace/`에 둔다. 처음에는 `build/trace/`에 두었는데, gcovr가 `build/`를 재귀적으로 스캔하면서 `.gcda` 없는 `gcov_control.gcno`까지 읽었다. 그 결과 `make coverage` 보고서에 `src/gcov_control.c 0%`가 추가되고 라인 커버리지가 50%로 바뀌었다. 기존 타깃의 결과를 바꾸지 않기 위해 위치를 옮겼다. `make clean`은 `.gcno`만 지우고 `build-trace/`의 .o/.so는 남기므로, `trace-b`는 항상 `make -B build-trace`로 새로 빌드한다.
- 래퍼가 들어가는 곳은 trace 빌드뿐이다. 기존 `make build`의 `OBJS`에는 `gcov_control.o`가 없다.
- 이 문단에서 말한 `src/gcov_control.c 0%`는 래퍼가 아직 `src/`에 있던 때의 기록이다. 지금은 래퍼를 `traceability/csrc/`로 옮겼다(아래 "측정 도구 C 코드의 위치" 참고).
- `runner/hello_binding.py`는 환경변수 `HELLO_LIB`가 있을 때 해당 .so를 로드한다. 기본 동작은 바뀌지 않는다.

### 방법 B의 제약
- **테스트는 순차 실행해야 한다(pytest-xdist 사용 불가).** reset/dump는 프로세스 안의 카운터 전체를 대상으로 하고, 결과는 하나의 고정된 `.gcda` 경로(`build-trace/*.gcda`)에 쓰인다.
  - 한 프로세스에서 테스트가 겹쳐 실행되면 서로의 카운터가 섞인다.
  - `-n`으로 worker 프로세스를 여러 개 띄우면, 각 worker가 같은 `.gcda` 파일을 삭제하고 dump하고 gcovr로 읽으면서 경쟁한다. 그러면 결과가 섞이거나 사라진다.
  - 병렬화가 필요해지면 worker마다 `GCOV_PREFIX`로 `.gcda` 출력 경로를 나누는 방법을 따로 검증해야 한다(미검증).
- **Hypothesis 속성 테스트는 내부 입력 전체가 테스트 하나의 커버리지로 합산된다.** `@given` 테스트는 pytest 항목 하나다. reset/dump는 항목 단위로 일어나므로, Hypothesis가 생성한 모든 예제(그리고 shrink 과정의 입력)가 실행한 라인·분기가 하나로 합쳐진다.
  - 그래서 "어떤 입력이 어떤 분기를 실행했는가"는 알 수 없다.
  - 추적성에서 속성 테스트는 "이 속성이 닿은 코드 범위"로 해석해야 한다.
  - 예제 단위 정보가 필요하면 별도 설계가 필요하다(미검증).

### 측정 도구 C 코드의 위치
- `gcov_control.{c,h}`를 `src/`에서 `traceability/csrc/`로 옮겼다. 규칙은 "src/에는 검증 대상 제품 코드만 둔다"이고, CLAUDE.md 프로젝트 개요에 추가했다.
- 이유:
  1. `src/`는 요구사항 추적, 커버리지(`--filter src/`), 정적분석(`make lint`), 그리고 나중의 변이 테스트가 대상으로 삼는 범위다. 측정 도구 코드가 섞이면 지표가 오염된다. `build/trace/` 사례에서 실제로 라인 커버리지가 100%에서 50%로 바뀌었다.
  2. 제품 코드와 측정 장치를 디렉터리로 분리하면, ACC 코드에 `@implements` 태그가 붙는 범위가 명확해진다.
- 위치를 옮긴 뒤 별도 exclude 없이 `--filter src/`만으로 래퍼가 테스트별 JSON에서 빠진다(확인 완료). 그래서 plugin의 `--exclude src/gcov_control.c`는 삭제했다.
- 옮긴 뒤 `make check`, `make trace`, `make trace-b`를 다시 실행했다. 테스트별 JSON이 이전과 완전히 같았고, 모든 검사(union, leave-one-out, A=B)를 통과했다.
- 측정 도구 C 코드도 lint 대상이다. 측정 도구의 버그는 실험 결과 전체를 오염시키기 때문이다. `make lint-tools`가 `traceability/csrc/`를 `ACC_GCOV_CONTROL` 매크로 없음/있음 두 경우로 cppcheck 검사하고, `make check`에서 `lint` 다음에 실행된다.

### 방법 A의 문제점
- 테스트 하나에 약 0.24 s의 프로세스·pytest 초기화 비용이 들어 테스트 수에 비례해 늘어난다.
- 테스트마다 프로세스가 새로 뜨므로 session/module fixture를 공유하지 못한다. 일반 실행과 실행 조건이 달라진다.
- 같은 `build/*.gcda`를 쓰므로 병렬화(`-n`)할 수 없다.
- **`make test PYTEST_ARGS=<ID>`는 재사용할 수 없었다.** 레시피가 `pytest tests/baseline -v $(PYTEST_ARGS)`라서 ID를 넘겨도 `tests/baseline` 전체가 함께 수집된다(`--collect-only`로 3개 수집 확인). `test` 타깃은 바꾸지 않기로 했으므로, `.gcda` 삭제 단계를 Python에서 똑같이 하고 pytest를 직접 호출했다. `-k`는 부분 문자열 매칭이라 parametrize 테스트를 정확히 하나만 고를 수 없어서 쓰지 않았다. `--deselect`는 `make test`로도 동작하므로 leave-one-out 검사에서는 기존 경로를 그대로 쓴다.
- pytest 9는 `--rootdir` 밖의 파일 node ID를 `::name`(경로 없음)으로 출력한다. 그래서 저장소 밖 테스트를 실행할 때는 테스트 디렉터리를 rootdir로 지정한다(`rootdir_for`).
