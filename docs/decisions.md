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

# 결정 002: ISO 15622 정합 설계 결정 (D-01 ~ D-23)

> docs/decisions.md 끝에 붙여 넣을 내용이다.
> 날짜: 2026-11-24 / 상태: 확정 (요구사항 v0.2에 반영) / 결정자: 학생 (선택지와 추천은 코치 AI 초안)
> 배경: ISO 15622:2018 스터디 자료를 기준으로 요구사항 v0.1을 점검한 결과, ISO만으로 정해지지 않는 요소 23개를 식별했다.

| ID | 쟁점 | 선택 | 추천과 같은가 | 근거 | 영향받는 요구사항 |
|---|---|---|---|---|---|
| D-01 | ACC 유형 | LSRA 2형 | 예 | FSRA는 hold 상태와 정지 조항으로 규모가 커짐. LSRA-1은 클러치 입력 필요 | 전체 |
| D-02 | 단위 | 모든 값을 m/s 단위계로 | 예 | ISO 수치를 그대로 경계값으로 사용, 단위 변환 결함 제거 | 전체 |
| D-03 | 정지·저속 물체 | 반응하지 않음, 매뉴얼 고지 | 예 | ISO 6.2.2 허용. SOTIF 잔여 위험으로 HARA 9절에 기록 | (범위 밖) |
| D-04 | 설정 속도 | 입력값, 8.33~41.67 m/s | 예 | ISO는 v_set_min ≥ 4.4만 규정. HMI는 연구 초점 밖 | 014 |
| D-05 | v_low와 저속 동작 | v_low 8.33, v_low 미만에서는 ACTIVE 유지 + 가속 금지, v_off 5.56 미만이면 STANDBY | 예 | ISO 6.1 LSRA 본문 그대로. 추종 감속 중 제어 상실(HZ-05) 감소. v_off > 5 m/s로 6.4와 충돌 없음 | 005, 006, 010, 011, 021 |
| D-06 | 속도/추종 모드 판정 | **② 실제로 선택된(더 낮은) 제어기를 모드로 표시** | **아니오** | ISO 6.3.2 "선행 차량이 적응 제어에 사용되는 경우" 문구에 정확히 대응. 대가: 제어 법칙을 요구사항에 명세해야 하고 오라클이 수치 계산을 해야 함 | 012, 018, 019, 021, 032 |
| D-07 | 목표 차량 간격 | d_des = max(c_min, τ·v), c_min = 5 m | 예 | ISO 시간 간격 정의(τ = c/v)와 일치. ISO의 d₀(2 m)와 기호 충돌 해소 | 019 |
| D-08 | 시간 간격 | {1.0, 1.5, 2.0} s, ON 시 1.5로 초기화, 간격 버튼으로 순환 | 예 | ISO 6.2.3.1(τ_min ≥ 0.8, 1.5~2.2 중 하나), 6.3.1.8(기본값 ≥ 1.5) | 017 |
| D-09 | 한계의 속도 의존성 | 5 m/s 이하·20 m/s 이상 일정, 사이는 직선 보간 | 예 | ISO 6.4 그래프 확인 결과 직선 | 022~025, 027, 034 |
| D-10 | 평균 한계의 구현 | 매 주기 순간값 제한 | 예 | 순간값 ≤ 한계이면 구간 평균 ≤ 한계 (한계가 일정할 때 엄밀, D-22 참고). 가정 A-04 필요 | 022~025 |
| D-11 | 양의 저크 | 네거티브 저크와 같은 한계를 대칭 적용 (편의) | 예 | ISO 규정 없음. 활성화 직후 급가속 방지 | 025 |
| D-12 | 브레이크 판정 | bool 입력, 밟으면 무조건 해제 | 예 | ISO 6.3.1.2 최소 요구보다 엄격 | 007 |
| D-13 | 가속 페달 오버라이드 | 입력 추가, ACTIVE 유지 + 목표 가속도 즉시 0 | 예 | ISO 6.3.1.4 | 009, 028 |
| D-14 | 고장 범위 | 센서 + 엔진 고장 + 제동 고장. 제어기 고장 제외 | 예 | ISO 6.6 표 1~3행. 고장별 대응이 다름 | 013, 027, 029 |
| D-15 | 센서·엔진 고장 시 제동 | 마지막 값에서 저크 한계로 점진 해제 | 예 | ISO 6.6 표 3행 "갑작스러운 해제 금지". 유지 방식은 HZ-04 위험 | 027 |
| D-16 | 재가동 조건 | ON 시 자가 테스트(센서 유효, 고장 없음, 입력 타당) 실패면 FAULT | 예 | ISO 6.6 재가동 금지 + 운전자에게 이유 고지 | 001, 002 |
| D-17 | 근거리 목표 (6.4) | **① 필수 조항만**: range_valid 입력, 거리 모르면 가속 금지 | 예 (설명 후 결정) | 권고 조항(목표 소실 시 제동 유지)은 근거리/차선 이탈 구별 불가 + 우리 동작 속도에서 드묾 | 019, 020 |
| D-18 | 표시 출력 | fault_indicator, deactivation_notice, vehicle_detected 분리 | 예 | ISO 6.3.2 조항과 1:1 추적 | 030~032 |
| D-19 | 충돌 임박 경고·최대 감속 | ISO 범위 밖 확장으로 표시하고 유지 | 예 | HZ-01 완화. 출처를 extension으로 명시 | 033, 034 |
| D-20 | 제동등 | 범위 밖 (제동 시스템 책임) | 예 | 감속 임계값의 근거 부족 | (범위 밖) |
| D-21 | ASIL 근거 | ISO 26262-3 절차, v0.1 등급을 출발점으로 위험 사건 단위 재평가 | 예 | ISO 15622는 ASIL을 정하지 않음 | HARA v0.2 |
| D-22 | 속도 의존 한계의 평균 해석 | 매 주기 그 순간 속도로 한계 계산 | 예 | ISO가 기준 속도를 정하지 않음. 한계가 속도에 따라 변하는 구간에서는 D-10 논증이 근사임을 안전 케이스에 명시 | 023~025 |
| D-23 | FAULT 상태 | 유지. ISO "ACC 꺼짐" 상태의 세분화로 대응 | 예 | ISO 정의(활성으로 직접 접근 불가)를 만족. 고지 유지와 점진 해제를 한 상태로 표현 | 013, 015, 030 |

## 형식 변경

- 요구사항의 `hazard` 필드를 `safety_goal`로 바꿨다 (ISO 26262의 안전 목표 → 요구사항 추적).
- `iso15622`(근거 조항)와 `source`(ISO15622 / design / extension) 필드를 추가했다.

## 열린 항목

- HARA 검토 쟁점 Q-01 ~ Q-03, ISO 26262 원문 확인 V-01 ~ V-14 (docs/hazard-analysis.md)
- 제어 이득 K_v, K_d, K_r과 c_min, TTC 기준, 고지 지속 시간은 [예시] 값이며, 간단한 차량 모델 시뮬레이션으로 확인 후 v1.0 전에 확정한다.

## 결정 003: 변이 도구 선택 (예정)

- 상태: **미결** — 병렬 작업 W3(변이 도구와 검증 관문 ②, 브랜치 feat/mutation)에서 결정
- 쟁점: 직접 구현 vs 기존 C 변이 도구
- 판단 기준: 태그가 달린 함수 범위에만 변이를 심을 수 있는가(결정 004), 변이 연산자 종류,
  결과를 C4 형식으로 남길 수 있는가, 설치·실행 비용

## 결정 004: 추적 단위 — 요구사항 판단 로직을 작은 함수로 분리하고 `@implements`는 함수 단위로 단다

- 날짜: 2026-11-26
- 상태: **확정** (A안, 학생 동의)
- 계기: W0(인터페이스 계약) 검토. 계약 C2(`@implements` 태그 문법)를 정하면서 태그의 단위가 쟁점이 됨
- 관련: docs/interfaces.md C2, 결정 001(테스트별 커버리지), 검증 관문 ①②, 요구사항 설계 제약 DC-03

### 문제

`@implements REQ-X` 태그는 검증 관문의 정답 링크다. 관문 ①은 "REQ-X 테스트가 REQ-X 코드를 실행했는가", 관문 ②는 "REQ-X 코드에 심은 변이를 REQ-X 테스트가 잡는가"를 본다. 그러려면 **REQ-X 코드의 범위**가 기계적으로 정해져야 한다. `acc_step` 하나에 모든 로직이 들어 있으면 범위를 나눌 수 없다.

### 선택지

| 안 | 내용 | 장점 | 단점 |
|---|---|---|---|
| **A (채택)** | 요구사항의 판단 로직을 작은 함수로 분리하고, 함수 바로 위에 태그를 단다 | 커버리지(gcov 함수 단위)와 변이 범위가 함수 경계와 일치. 태그 파서가 단순 | 함수 수가 늘어남. 설계가 추적 구조에 맞춰 강제됨 |
| B | 함수 안의 코드 블록이나 줄 범위에 시작·끝 태그를 단다 | 기존 구조를 유지 | 태그 짝이 어긋나기 쉬움. 블록 단위 커버리지 매핑과 변이 범위 계산이 복잡 |
| C | 파일 단위 태그 | 가장 단순 | 범위가 너무 넓어 요구사항 단위 측정이 불가능 |

### 결정

A안. 규칙은 다음과 같다.

1. 요구사항 하나의 판단 로직(조건 판정, 계산)은 가능하면 **독립된 static 함수** 하나로 둔다.
2. `/* @implements REQ-ACC-NNN */` 태그는 함수 정의 바로 위에 단다. 형식은 interfaces.md C2를 따른다.
3. 함수 하나가 여러 요구사항을 구현할 수 있다(C2가 허용). 단, 안전 요구사항은 **가능하면 1:1**로 둔다. 1:N이면 그 함수의 변이체가 여러 요구사항에 동시에 귀속되어 관문 ②의 요구사항별 점수가 서로 섞인다.
4. `acc_step`은 이 함수들을 호출해 조합하는 역할만 한다. `acc_step` 자체에는 특정 요구사항 태그를 달지 않는다(조합 순서처럼 그 자체가 요구사항인 경우는 예외로 하고 태그를 단다. 예: 출력 처리 순서 REQ-ACC-022, 우선순위 REQ-ACC-016).

### 결과와 영향

- **요구사항 설계 제약 DC-03**을 이 결정에 맞춰 구체화한다 (v0.3에서 반영).
- **코드 초안 단계**: Claude Code에 "요구사항 판단 로직은 작은 함수로 분리하고 함수 단위로 태그를 단다"를 지시 조건으로 준다.
- **관문 ②의 해석**: 변이 범위 = 태그가 달린 함수의 본문. 1:N 함수의 변이는 연결된 모든 요구사항의 점수에 포함하고, 결과 기록(C4)에 1:N임을 표시한다.
- **인라인·최적화**: 커버리지와 변이 측정 빌드는 최적화 없이(-O0) 빌드해 함수 경계가 유지되게 한다.
- **한계**: 함수 분리는 추적 목적의 설계 선택이다. 보고서의 위협 요인(threats to validity)에 "측정을 위해 대상 코드의 구조를 정했다"는 점을 적는다. 실제 산업 코드는 이렇게 분리되어 있지 않을 수 있다.