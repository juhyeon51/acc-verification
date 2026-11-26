# 인터페이스 계약 (W0) — v1

병렬 작업(W1~W6)이 서로 맞물리기 위한 형식 약속이다. 형식을 바꾸면 여러 작업이 동시에 깨지므로, 바꿀 때는 이 문서와 `contracts/`의 버전을 함께 올리고 결정 기록에 이유를 남긴다.

| 계약 | 형식 이름 | 기계 판독 정의 | 쓰는 작업 |
|---|---|---|---|
| C1 시나리오 | `scenario/1` | `contracts/schemas/scenario-1.schema.json` | W2, W4, W5 |
| C1 부록 대상 기술자 | `target/1` | `contracts/schemas/target-1.schema.json` | W2 |
| C2 `@implements` 태그 | — | `contracts/ids.py` | W1, W3 |
| C3 요구사항 로더 출력 | — | `contracts/requirement.py` | W1, W4 |
| C4 결과 기록 | `result/1` | `contracts/schemas/result-1.schema.json` | W1, W3, W6 |

---

## 0. 공통 규칙

1. **계약 코드는 `contracts/`에만 둔다.** 상수, 정규식, 자료형, JSON 스키마만 있고 동작(파서·로더·러너)은 없다. 각 작업은 `from contracts import ...`로 가져다 쓴다.
2. **형식 버전.** 모든 JSON 파일은 `"format": "<이름>/<버전>"`으로 시작한다. 하위 호환이 깨지는 변경(필드 삭제·의미 변경)은 버전을 올린다. 선택 필드 추가는 버전을 유지한다.
3. **make 타깃.** 작업별 타깃은 `mk/<작업>.mk`에 만든다. Makefile은 **파일 끝**에서 `-include mk/*.mk`로 읽는다. 끝에 두는 이유: make는 처음 나온 타깃을 기본 목표로 삼으므로, 앞에 두면 `make`만 쳤을 때 mk 파일의 타깃이 실행된다. mk 파일의 변수·타깃에는 작업 접두어를 붙인다(`TOY_`, `toy-`).
4. **빌드 산출물 위치.** `build/`는 제품 코드의 `make coverage` 전용이다. 다른 빌드는 `build-<이름>/`에 둔다(`build-trace/`, `build-toy/`). `build/` 아래에 .gcno가 생기면 커버리지 결과가 바뀐다.
5. **장난감 대상.** ACC 코드가 나오기 전까지 모든 도구는 `toy/`(온도 조절기)로 개발·시험한다. `toy/`는 ACC와 같은 구조(순수 step 함수, 상태·입력·출력 구조체, 전역 변수 없음)를 갖는다.

---

## C1. 시나리오 형식 `scenario/1`

ACC에는 상태가 있으므로 테스트 케이스 하나는 **초기 상태 + 주기별 입력 + 주기별 기대 조건**으로 이루어진 시나리오다. 형식은 JSON이다. 사람이 쓰기에는 YAML이 편하지만, AI 출력의 구조 검증(JSON 스키마)과 표준 라이브러리만으로 읽을 수 있다는 점을 우선했다.

### C1-1. 최상위

```json
{
  "format": "scenario/1",
  "id": "TC-TOY-0002",
  "title": "사람이 읽는 한 줄 설명",
  "target": "toy_thermo",
  "verifies": ["REQ-TOY-003", "REQ-TOY-005"],
  "origin": "human",
  "meta": {},
  "initial_state": {},
  "defaults": {"temp": 20.0, "set_point": 20.0, "sensor_valid": true, "btn_on": false, "btn_off": false},
  "steps": [ ... ]
}
```

| 필드 | 필수 | 의미 |
|---|---|---|
| `id` | 예 | 전역에서 유일한 테스트 ID. **C4 결과의 `test_id`이자 모든 조인의 키.** 파일로 저장할 때 파일 이름 = `<id>.json`. 사람이 쓴 것은 `TC-<대상>-NNNN`, AI 생성은 W4가 `AI-<생성실행>-NNNN` 형태로 정한다 |
| `target` | 예 | 대상 기술자(부록 A)의 `name` |
| `verifies` | 예 | 이 시나리오가 검증하는 요구사항 ID. 검증 관문 ①②의 기준 |
| `origin` | 예 | `human` 또는 `ai`. RQ1 비교의 그룹 |
| `meta` | | 자유 형식. 러너는 해석하지 않는다(W4의 생성 기록 ID 등) |
| `initial_state` | | `init()` 결과 위에 덮어쓸 **상태** 필드. C1-6 참조 |
| `defaults` | | 입력 필드의 시작 값 |
| `steps` | 예 | 단계 목록. 각 단계는 1주기 이상 |

### C1-2. 단계(step)

```json
{"note": "설명", "in": {"temp": 19.4}, "pulse": {"btn_on": true}, "repeat": 12,
 "expect": [...], "expect_last": [...], "expect_eventually": [...]}
```

**입력 의미론 (가장 중요한 약속)**

- `in`은 **유지(sticky)** 된다. 한 번 바꾼 값은 다른 단계가 바꿀 때까지 그대로다. (`defaults` → 이전 단계들의 `in` → 이번 `in` 순으로 덮어쓴다.)
- `pulse`는 **이 단계의 첫 주기에만** 적용되고, 둘째 주기부터는 유지 값으로 돌아간다. 버튼처럼 "누른 순간"만 참인 입력에 쓴다. 버튼을 `in`으로 쓰면 계속 누르고 있는 것이 된다.
- `repeat`(기본 1): 같은 입력으로 몇 주기 실행할지.
- **첫 주기 전에 모든 입력 필드가 값을 가져야 한다**(`defaults` 또는 첫 단계의 `in`). 빠진 필드를 0/false로 채우지 않고 오류로 처리한다. 예를 들어 `sensor_valid`가 조용히 false가 되면 고장 시나리오가 의도치 않게 만들어진다. AI가 생성한 시나리오에서 특히 중요하다.

**기대 조건의 시간 범위** — 같은 조건이라도 언제 판정하느냐가 요구사항의 뜻을 바꾼다.

| 필드 | 판정 | 시간 논리로 보면 | 쓰는 곳 |
|---|---|---|---|
| `expect` | 이 단계의 **모든** 주기에서 참 | 구간 안에서 항상(G) | "~이면 같은 주기에 ~해야 한다", "~를 유지한다" |
| `expect_last` | 이 단계의 **마지막** 주기에서 참 | 구간 끝에서 | "N주기 후에는 ~에 도달해 있다" |
| `expect_eventually` | 이 단계의 주기 중 **한 번 이상** 참 | 구간 안에서 언젠가(F, 한정) | "N주기 안에 ~해야 한다" |

브리프 7절의 지적("유지한다"는 판정이 어렵다)에 대한 형식 쪽 답이 `repeat` + `expect`다. 유지 구간의 길이를 시나리오가 명시하므로 한 번의 실행으로 판정할 수 있다.

### C1-3. 기대 조건(check)

각 조건은 **출력 비교** 하나 또는 **식** 하나다(둘을 섞으면 스키마 오류).

```json
{"out": "mode", "eq": "HEATING", "req": "REQ-TOY-003"}
{"out": "power", "in": [0.0, 0.1]}
{"out": "power", "converge": {"to": 1.0, "rate": 0.1}}
{"expr": "abs(out.power - prev.power) <= 0.1 + 1e-6", "req": "REQ-TOY-005"}
```

공통 선택 필드: `id`(조건 이름), `req`(이 조건이 근거로 하는 요구사항 — 시나리오가 여러 요구사항을 검증할 때 실패를 요구사항 단위로 집계하는 데 쓴다), `note`.

**출력 비교** `{"out": <출력 필드>, <연산자>: <값>, "tol": <허용 오차>}` — 연산자는 정확히 하나.

| 연산자 | 값 | 의미 |
|---|---|---|
| `eq`, `ne` | 수, 불리언, 열거형 이름 | 같음/다름 |
| `lt`, `le`, `gt`, `ge` | 수 | 크기 비교 |
| `in` | `[lo, hi]` | 닫힌 구간 lo ≤ x ≤ hi |
| `converge` | `{"to": 수 또는 [lo, hi], "rate": 양수}` | 아래 정의 |

- 열거형 출력은 **이름**으로 비교한다(`"eq": "HEATING"`). 정수 값은 대상 기술자만 안다.
- `tol`: 실수(double, float) 필드는 기본 **1e-6**(절대 오차), 정수·불리언·열거형은 0이다. 오차는 **판정을 너그럽게 하는 방향**으로만 적용한다(`le`면 x ≤ v + tol, `in`이면 [lo − tol, hi + tol]). 1e-6을 고른 이유: ACC의 값은 m/s, m/s² 단위로 크기가 1~40 정도라, 1e-6은 물리적으로 의미 없는 차이이면서 부동소수점 누적 오차(1e-15 수준)보다는 충분히 크다. 요구사항의 의미 있는 경계(예: 0.01 m/s²)보다 훨씬 작아야 한다는 것도 조건이다.
- **수렴(converge)** — 브리프 4절의 정의를 그대로 형식화한 것이다. 목표 구간 T = [lo, hi](수 하나면 [v, v]), 직전 주기 출력 p, 현재 출력 x일 때 다음 중 하나면 참:
  1. x ∈ T (tol 적용), 또는
  2. p ∉ T이고, x가 p에서 T 쪽으로 정확히 `rate`만큼 움직였으며(|x − (p ± rate)| ≤ tol), 아직 T를 넘어가지 않았다.

  직전 주기가 없는 시나리오 첫 주기에서 `converge`를 쓰면 **오류**(불합격이 아니라 시나리오 결함)다.

**식** `{"expr": "<파이썬 식 부분집합>"}`

- 쓸 수 있는 이름: `out.<필드>`(이번 주기 출력), `prev.<필드>`(직전 주기 출력), `inp.<필드>`(이번 주기 입력), `cycle`(0부터 센 전체 주기 번호), 함수 `abs`, `min`, `max`. (`in`은 파이썬 예약어라 `inp`로 쓴다.)
- 쓸 수 있는 문법: 수·문자열·불리언 상수, 산술(`+ - * /`), 비교(연쇄 비교 포함), `and or not`, 조건식 `a if c else b`. 함수 정의, 속성 체인, 첨자, 람다, 임포트는 없다. **AI가 만든 식을 실행하므로 `eval`을 쓰지 않고 AST 허용 목록으로 해석한다(W2).**
- 식에는 `tol`이 없다. 실수 비교에는 직접 여유를 넣는다(`<= 0.1 + 1e-6`). 0.1을 열 번 더하면 정확히 1.0이 아니다.
- 열거형 출력은 식 안에서도 이름 문자열이다: `out.mode == "IDLE"`.
- 함의는 `not A or B`로 쓴다: `"not (out.mode == 'OFF') or out.power == 0"`.

**판정 대상은 출력과 입력뿐이다.** 내부 상태(`ThermoState.invalid_count` 같은)는 조건에 쓸 수 없다. 기대 조건은 요구사항에서 나와야 하고, 요구사항은 상태 구조체를 모른다. 그래야 같은 시나리오가 어떤 구현에도 유효하고, 오라클 A·B·C가 같은 언어로 비교된다.

### C1-4. 판정 결과의 세 종류

| 결과 | 뜻 | 예 |
|---|---|---|
| `pass` | 모든 조건 참 | |
| `fail` | 조건 하나 이상 거짓 → **구현 결함 후보** (또는 기대값 오류) | `mode == IDLE` 기대, 실제 OFF |
| `error` | 시나리오 자체가 잘못되어 판정 불가 → **테스트 결함** | 없는 출력 필드, 모르는 열거형 이름, 입력 누락, 식 문법 오류, 첫 주기의 `prev` |

`fail`과 `error`를 나누는 것이 RQ2(AI 테스트 오류 유형별 빈도)의 첫 번째 분류 축이다.

### C1-5. 주기 번호

`cycle`은 시나리오 전체에서 0부터 센다. 단계 번호 `step`도 0부터 센다. 실패 보고에는 둘 다 적는다.

### C1-6. `initial_state` 사용 제한

상태 구조체는 구현 세부다. **AI 생성 시나리오(`origin: ai`)는 `initial_state`를 쓸 수 없다** — 테스트 생성 AI는 요구사항만 보므로 상태 필드 이름을 알 수 없고, 알게 됐다면 독립성 규칙 위반이다. 원하는 상태는 입력으로 몰고 가야 한다(예: 버튼을 눌러 ACTIVE로). 사람이 쓴 기준 테스트는 도달하기 어려운 상태(예: 고장 직전 계수)를 위해 쓸 수 있지만, 쓸 때는 `note`에 이유를 적는다.

### C1 부록 A. 대상 기술자 `target/1`

러너가 필드 이름만으로 C 구조체를 다루려면, 구조체 배치를 어딘가에 적어야 한다. C 헤더를 직접 파싱하는 대신 작은 JSON에 적고, 헤더와의 일치는 C가 알려 주는 필드 배치와 대조해 검사한다(A.3).

예: `toy/thermo.target.json`

- A.1 `structs.input/state/output`: **C 선언 순서 그대로** 필드 이름과 형. 형은 `double float bool int8~64 uint8~64`. C의 `enum` 필드는 `int32`로 선언하고 `"enum": "<열거형 이름>"`을 붙인다. (C에서 enum의 크기는 구현 정의이므로 구조체 필드는 `int`로 두는 것을 권장한다. toy가 그렇게 했다.)
- A.2 `functions`: `init`은 `void f(State *)`, `step`은 `Output f(const State *prev, const Input *in, State *next)`.
- A.3 **배치 검사** — 기술자와 C 헤더가 어긋나면 ctypes는 **오류 없이 엉뚱한 값을 읽는다.** 그래서 러너는 시나리오를 실행하기 전에 항상 배치를 대조하고, 하나라도 어긋나면 모든 시나리오를 `error`로 처리한다.
  - `layout`(**권장, 사실상 필수**): 구조체마다 `size_t f(size_t i, const char **name, size_t *offset, size_t *size)`. 반환값은 필드 개수다. C 쪽은 `offsetof`, `sizeof`, `#f`로 만든 필드 표를 돌려준다(toy/thermo.c의 `FIELD` 매크로). 러너는 **필드 이름 기준으로** offset과 크기를 대조하고, 한쪽에만 있는 필드도 보고한다.
  - `sizeof`(보조): 구조체 전체 크기. **이것만으로는 약하다.** 정렬 패딩이 형 오류를 가린다. toy의 `ThermoState`는 `int, double, int`라 끝에 4바이트 패딩이 있어서, 기술자의 `invalid_count`를 `int32`에서 `int64`로 잘못 적어도 크기가 24로 같다. 실제로 학생의 망가뜨리기 3에서 이 오류가 통과했다. 테스트가 우연히 통과한 이유는 ctypes가 구조체를 0으로 초기화하고 x86이 리틀 엔디언이기 때문이다. 패딩에 쓰레기 값이 있으면 엉뚱한 큰 수를 읽는다.
  - `layout`이 잡는 것(toy/tests에서 시험): 형 크기 변경(패딩에 가려진 경우 포함), 같은 형 필드끼리 순서 교환, 필드 누락·추가.
  - 남는 한계: C의 필드 표 자체를 손으로 쓰므로, **구조체에 필드를 추가하고 표에 넣지 않으면** 양쪽에서 같이 빠진 필드는 못 잡는다. 구조체를 고칠 때 필드 표를 함께 고치는 것을 검토 항목으로 둔다. 부호(`int32` ↔ `uint32`)처럼 크기가 같은 형 혼동도 못 잡는다.
  - ACC에서는 `layout`·`sizeof` 함수를 `src/`가 아니라 `traceability/csrc/`에 둔다(브리프 3절: `src/`에는 제품 코드만). toy는 단순화를 위해 같은 파일에 둔다.
- A.4 `library`: 저장소 루트 기준 경로.

---

## C2. `@implements` 태그 문법

개발자가 직접 다는 **정답 링크**다(브리프 5절). AI 테스트를 AI 결과로 검증하는 순환을 끊는 독립된 기준점이므로, 문법은 엄격하게 하고 애매한 경우는 오류로 처리한다.

```c
/* @implements REQ-TOY-005 */
static double rate_limit(double prev, double target, double step_max)

/*
 * 모드 전이. 우선순위: OFF 버튼(002) > 센서 고장(006) > 나머지.
 * @implements REQ-TOY-001, REQ-TOY-002, REQ-TOY-003
 * @implements REQ-TOY-004, REQ-TOY-006, REQ-TOY-007
 */
static ThermoMode next_mode(...)
```

- **C2-1 ID 문법**: `REQ-<대문자로 시작하는 영숫자>-<숫자 세 자리>` (`contracts.REQ_ID_PATTERN`).
- **C2-2 태그 문법**: 블록 주석 `/* ... */` 안에 `@implements` + 공백 + 쉼표로 구분한 ID 목록. 한 주석에 태그 여러 줄 가능(합집합). `//` 주석의 태그는 인정하지 않는다(W1이 경고).
- **C2-3 배치**: 태그가 든 주석은 **함수 정의 바로 위**에 있어야 한다. 주석의 끝(`*/`) 다음 줄이 함수 정의의 첫 줄이어야 하고, 사이에 빈 줄이나 다른 코드가 없어야 한다. `.c` 파일의 정의만 센다. 헤더의 선언(프로토타입)에 단 태그는 무시하고 경고한다.
- **C2-4 오류로 처리하는 것** (조용히 무시하면 추적성이 몰래 끊긴다):
  - 문법에 맞지 않는 `@implements`(오타, 소문자, 콜론, ID 누락). **주석의 설명 문장에 `@implements`라는 낱말을 쓰는 것도 오류다** — 설명할 때는 `@` 없이 쓴다. (실제로 toy를 만들 때 머리 주석의 설명 문장이 이 규칙에 걸렸다.)
  - 함수 정의가 뒤따르지 않는 태그(고아 태그)
  - 요구사항 목록에 없는 ID (W1이 C3 로더 결과와 대조)
- **C2-5 의미 — 무엇에 태그를 다는가**: "이 함수의 로직이 틀리면 REQ-X가 위반될 수 있다"인 함수, 즉 **요구사항의 판단 로직이 들어 있는 함수**에 단다. 그 함수가 호출하는 범용 도우미에까지 전이적으로 달지 않는다. 단, 도우미 자체에 요구사항의 핵심 판단이 있으면 단다(toy의 `rate_limit`은 REQ-TOY-005의 핵심이므로 태그가 있다). 이 정의가 검증 관문 ②(표적 변이)의 범위를 결정한다: 태그가 넓으면 변이 점수가 낮아지고, 좁으면 결함이 관문을 빠져나간다. 한 함수에 여러 요구사항의 로직이 섞이면 표적 변이의 정밀도가 떨어진다(다른 요구사항 줄의 변이가 이 요구사항의 미탐지로 집계됨). ACC 코드에서는 요구사항의 판단 로직을 작은 함수로 분리하는 것을 원칙으로 한다(결정 004 후보). 분리하지 못한 경우는 태그된 함수에 모두 적고 분석에서 표시한다.
- **C2-6 함수 식별자**: 도구 사이에서 함수를 가리킬 때는 `"<저장소 기준 경로>::<함수 이름>"`을 쓴다(`toy/thermo.c::next_mode`). static 함수는 파일마다 이름이 겹칠 수 있기 때문이다. `contracts.function_ref()`.
- **C2-7 알려진 한계**: 태그는 함수 단위다. 헤더의 매크로 상수(`THERMO_HYST`)에는 태그가 없으므로, 상수 변이는 **사용 위치**(태그가 달린 함수 안)에 심어야 요구사항에 귀속된다(W3이 결정).

---

## C3. 요구사항 로더 출력

`contracts/requirement.py`의 `Requirement`와 `RequirementSet`. YAML을 읽어 이 객체를 만드는 로더는 W1이 **한 곳에만** 구현한다: `traceability/requirements_loader.py`의 `load_requirements(path) -> RequirementSet` (0절 1항에 따라 `contracts/`에는 두지 않는다). 다른 모든 코드는 YAML 필드 이름을 직접 다루지 않는다. 요구사항 형식이 v0.3, v1.0에서 바뀌어도 로더만 고친다.

| 필드 | 형 | YAML v0.2 대응 | 쓰는 곳 |
|---|---|---|---|
| `id` | str | `id` | 모든 조인 |
| `title` | str | `title` | 리포트 |
| `text` | str | `text` | **W4: 테스트 생성 AI에 주는 유일한 내용** |
| `kind` | `safety`/`functional`/`None` (**선택**) | `type` | 분석·리포트 전용. 핵심 로직은 의존 금지 |
| `asil` | `QM A B C D` | `asil` | 분석(ASIL별 변이 점수) |
| `status` | `proposed reviewed accepted verified` | `status` | 실험은 `accepted` 이상만 사용 |
| `safety_goals` | tuple[str] | `safety_goal` | 추적 매트릭스 |
| `verification` | tuple[str], `test analysis review` 중 하나 이상 (**필수**) | `verification` (v0.3) | **검증 관문 ②: `test`가 있는 요구사항만 대상** |
| `extra` | 읽기 전용 dict | 나머지 필드 | **리포트 표시 전용.** 핵심 로직이 의존하면 안 된다 |
| `RequirementSet.version` | str | `meta.version` 등 | C4 `run.requirements.version` |

`kind`는 파이썬 내장 이름 `type`을 피한 이름이다. `type`, `inputs`, `outputs`는 v0.3에서 바뀔 수 있으므로(R-013, R-023) `inputs`/`outputs`는 `extra`로만 두고, `kind`는 선택 필드로 했다. 로더가 값을 못 찾으면 `None`을 넣는다. `Requirement`는 키워드 인자로만 만든다(필드 순서에 의존하지 않도록). `verification`은 관문 ②가 의존하므로 `extra`가 아니라 정식 필드이며, 비어 있거나 모르는 값이면 객체를 만들 수 없다.

로더가 적재할 때 검사하는 것(하나라도 어긋나면 `RequirementsError`, 문제를 모두 모아 보고): ID 형식과 중복, 필수 필드, `verification` 값, `safety_goal`이 `meta.safety_goal_asil`에 있는지, `asil` = 연결된 안전 목표의 최고 ASIL(없으면 QM, R-024), `definitions.state_transitions`의 `req`가 모두 있는 ID인지. `RequirementSet.source`는 저장소 기준 상대 경로이고, 저장소 밖 파일은 `root`를 넘겨야 읽는다.

---

## C4. 결과 기록 `result/1`

**실행 한 번 = JSON 파일 하나.** 종류(`kind`)는 `test`, `coverage`, `mutation` 셋이고, 각 도구가 자기 파일만 쓴다(같은 파일을 여러 도구가 고치지 않는다). 분석(W6)은 여러 파일을 **`test_id`, 요구사항 ID, 함수 식별자**로 조인한다.

```json
{
  "format": "result/1",
  "kind": "test",
  "run": {
    "id": "20261125T101500Z-a1b2c3",
    "created": "2026-11-25T10:15:00Z",
    "tool": "runner/0.1",
    "target": "toy_thermo",
    "git": {"commit": "<sha>", "dirty": false},
    "requirements": {"source": "toy/requirements.yaml", "version": "0.1"},
    "parent_run": null,
    "extra": {}
  },
  "records": [ ... ]
}
```

- `run.id` = `<UTC 시각 YYYYMMDDTHHMMSSZ>-<무작위 16진 6자리>`. 저장 위치 기본값은 `results/<kind>/<run.id>.json`이다(무엇을 커밋할지는 W6 사전 등록에서 정한다).
- `run.git.dirty`: 커밋되지 않은 변경이 있는 상태에서 돌린 결과인지. **실험 결과로 쓸 수 있는 것은 `dirty: false`뿐**이다(브리프 6절 `git status` 규칙을 기계적으로 남기는 장치).
- `parent_run`: 다른 실행에 기반한 경우(예: 변이 실행이 어떤 커버리지 실행으로 테스트를 골랐는지).

**레코드 종류**

| kind | 키 | 주요 필드 |
|---|---|---|
| `test` | `test_id` | `verifies`, `origin`, `outcome`(`pass fail error skip`), `duration_s`, `cycles`, `failures[]`(`step`, `cycle`, `where`, `check` 원본, `req`, `actual`, `message`), `error` |
| `coverage` | `test_id` | `functions`: 함수 식별자 → 실행 횟수(**0인 함수도 적는다** — "실행 안 됨"과 "측정 안 됨"을 구분하기 위해), 선택 `lines`, `branches` |
| `mutation` | `mutant_id` | `function`(심은 함수), `targets`(그 함수의 `@implements` ID), `operator`, `location`, `original`, `replacement`, `status`(`killed survived timeout build_error equivalent error`), `tests_run`, `killed_by` |

요구사항별 변이 점수, 관문 검출률 같은 **집계 값은 저장하지 않는다.** 원자료에서 매번 계산한다(정의가 바뀌어도 재계산만 하면 되고, 집계 오류가 원자료를 오염시키지 않는다). 집계 정의는 W6 사전 등록 문서에 둔다.

결정 001(방법 B)의 테스트별 커버리지는 지금 pytest 노드 ID 기준일 수 있다. 시나리오 테스트에서는 `test_id` = 시나리오 `id`로 기록하도록 W1이 맞춘다.

---

## 변경 이력

| 날짜 | 버전 | 내용 |
|---|---|---|
| 11-25 | v1 초안 | C1~C4, 대상 기술자 |
| 11-25 | v1 초안 보완 (병합 전) | 학생 검토의 망가뜨리기 결과 반영. ① A.3: 크기 비교만으로는 패딩 때문에 형 오류를 놓침 → 필드별 `layout` 검사 추가 ② C3: `kind`를 선택 필드로 ③ 기본 허용 오차 1e-9 → 1e-6 ④ 스키마의 필수 필드 삭제·잘못된 값 시험 추가. 아직 main에 병합되지 않았으므로 형식 버전은 1로 유지 |
| 11-26 | v1 (C3 보강) | `Requirement.verification` 필드(필수)와 `VERIFICATIONS` 추가, 로더 위치·검사 항목 명시, `kind` 주석의 R-013 → R-023 정정. 파이썬 자료형 변경이라 JSON 형식 버전은 그대로 |

## 변경 절차

1. 형식을 바꿀 필요가 생기면 해당 작업 채팅에서 바로 고치지 않고, **이 문서에 변경 제안을 적어 main에 먼저 병합**한다.
2. 하위 호환이 깨지면 `format` 버전과 `contracts/__init__.py`의 상수를 올린다.
3. 다른 작업 폴더는 `git merge main`으로 따라간다.

## 검토 질문 (학생이 판단할 것)

- Q-W0-1: 시나리오 형식으로 JSON을 택했다(AI 출력 구조 검증, 표준 라이브러리). 기준 테스트를 손으로 많이 쓸 때 불편하면 YAML 입력을 허용하고 내부에서 같은 구조로 바꾸는 방법이 있다. 지금 정할 필요는 없다.
- Q-W0-2: `expect_eventually`의 구간은 단계(`repeat`) 하나로 한정했다. ACC의 "N초 안에" 요구사항이 단계 경계를 넘는 경우가 있는지 요구사항 v1.0에서 확인한다.
- Q-W0-3: C2-5(무엇에 태그를 다는가)의 기준이 검증 관문 ②의 결과를 좌우한다. ACC 코드를 쓸 때 이 기준을 결정 기록에 올릴지 판단한다.
