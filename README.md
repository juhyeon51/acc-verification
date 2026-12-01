*A pipeline that checks LLM-generated tests for a simplified automotive ACC controller in C, using requirement traceability (execution-path gate) and requirement-targeted fault injection (mutation score), with sealed protocols and full experiment records.*

# 요구사항 추적성과 결함 주입을 활용한 LLM 생성 테스트 검증 파이프라인 설계 및 평가 — 자동차 ACC 소프트웨어를 대상으로

아주대학교 소프트웨어학과 자기주도프로젝트(2026-2)
박주현 / 지도교수 최재영 / 멘토 차정현

---

## 1. 소개

이 저장소는 단순화한 ACC(Adaptive Cruise Control) 제어 로직을 C로 구현하고(`src/acc.c`, 순수 함수 `acc_step()`), 요구사항 문서(`requirements/requirements.yaml`, 요구사항 36개)만 보고 LLM이 만든 테스트 시나리오가 얼마나 믿을 만한지를 학생이 작성한 기준 테스트와 비교해 검증합니다. 테스트는 시나리오 러너로 실행하고, 두 관문으로 검사합니다. 관문 ①은 테스트가 자기가 검증한다고 밝힌 요구사항의 코드를 실제로 실행했는지 보고, 관문 ②는 그 요구사항을 구현한 함수에만 결함을 주입해 테스트가 결함을 잡는지 봅니다. 실험 조건은 생성 전에 문서로 봉인했고, 생성 원본과 결과를 모두 커밋해 두었습니다.

연구 질문 (지표 정의: [docs/protocol.md](docs/protocol.md) 5절, RQ2 설명: [docs/interfaces.md](docs/interfaces.md) 129행)

- **RQ1** 요구사항 단위로 볼 때, AI 생성 테스트는 학생이 작성한 기준 테스트와 비교해 결함을 얼마나 잘 드러내는가? 지표: 요구사항별 변이 점수(기준 vs AI), 관문 ① 통과율.
- **RQ2** AI 생성 테스트에는 어떤 오류가 얼마나 자주 생기는가? 지표: 형식 오류(E3), 구현에서 실패한 테스트의 분류(E1 기대값 오류 / E2 요구사항 오해 / D 구현 결함 / A 요구사항 모호), 통과했지만 기대값이 틀린 테스트, 관문 ① 실패 수, 결함을 하나도 못 잡은 테스트 수.

> RQ1·RQ2 의 질문 문장 자체는 저장소에 적혀 있지 않아 위 문서의 지표 정의로 옮겨 적었습니다. **학생 확인 필요.**

## 2. 파이프라인 개요

```
요구사항(YAML) ──► AI 테스트 생성 (gen/)          기준 테스트 (tests/baseline/acc/)
                         │                                 │
                         ▼                                 ▼
                 시나리오 러너 (runner/) : C1 시나리오 JSON → ctypes 로 acc_step() 주기별 실행
                         │
                         ▼
          관문 ① 실행 경로 검사 (traceability/gates.py, gates/neutral/)
             태그 함수의 줄 중 중립 시나리오가 실행하지 않은 줄을 하나 이상 실행하면 통과
                         │
                         ▼
          관문 ② 요구사항 표적 결함 주입 (mutation/, traceability/gates.py)
             @implements 태그 함수 본문에만 결함 주입 → 요구사항별 변이 점수
```

- 시나리오 형식(C1)과 각 부분의 계약: [docs/interfaces.md](docs/interfaces.md)
- 관문 ①·② 정의와 결함 주입 연산자: [docs/protocol.md](docs/protocol.md) 5절, 결정 기록: [docs/decisions.md](docs/decisions.md) 결정 003·004
- 포스터 그림 ([docs/poster/figures/](docs/poster/figures/)):
  - F1 ACC 상태 기계: [f1_state_machine.svg](docs/poster/figures/f1_state_machine.svg) ([PDF](docs/poster/figures/f1_state_machine.pdf), [drawio](docs/poster/figures/f1_state_machine.drawio))
  - F2 파이프라인: [f2_pipeline.svg](docs/poster/figures/f2_pipeline.svg) ([PDF](docs/poster/figures/f2_pipeline.pdf), [drawio](docs/poster/figures/f2_pipeline.drawio))

## 3. 실험 설계와 공정성

### 태그 3개

| 태그 | 커밋 | 시각 (+0900) | 의미 |
|---|---|---|---|
| `req-v1.0` | `42d4484` | 2026-11-26 16:14 | 요구사항 v1.0 동결. 이후 구현·기준 테스트·생성 프롬프트는 이 요구사항을 기준으로 함 |
| `protocol-pilot` | `c792042` | 2026-11-27 00:20 | 파일럿 실험 프로토콜 봉인 ([docs/protocol.md](docs/protocol.md), `gen/protocol.json`, `gen/prompts/c1_for_generation.md`). 봉인 뒤에는 구현(`src/`)과 기준 테스트를 고치지 않음 |
| `protocol-replication` | `55bf0aa` | 2026-11-30 03:44 | 같은 조건으로 AI 생성을 3회 더 하는 반복 실험 프로토콜 봉인 ([docs/protocol-replication.md](docs/protocol-replication.md)) |

순서: `req-v1.0` → 구현 초안 `812ffdc` → 기준 테스트 38개 `67df9e1` (11-27 00:13) → **`protocol-pilot`** (00:20) → 파일럿 AI 생성 커밋 `d2af87e` (00:43) → **`protocol-replication`** (11-30 03:44) → 반복 생성 R1 `2554e08`, R2 `40ddc04`, R3 `da047b5`.
(출처: 아래 명령의 출력, [docs/protocol.md](docs/protocol.md) 1절, [docs/protocol-replication.md](docs/protocol-replication.md) 8절)

### 기준 테스트가 AI 생성보다 먼저 확정됐음을 확인하는 방법

```bash
# 태그가 가리키는 커밋과 시각
for t in req-v1.0 protocol-pilot protocol-replication; do git log -1 --date=iso --format="$t  %h %ad %s" $t; done

# 기준 테스트 시나리오·기대값 파일을 바꾼 커밋 (67df9e1 하나뿐)
git log --date=iso --format='%h %ad %s' -- tests/baseline/acc/scenarios tests/baseline/acc/baseline_scenarios.py

# 기준 테스트 커밋이 봉인 커밋의 조상인지
git merge-base --is-ancestor 67df9e1 protocol-pilot && echo "67df9e1 은 protocol-pilot 이전"

# gen/runs 에 생성 결과를 추가한 커밋 (9b93bb9 는 빈 폴더 자리표시 .gitkeep)
git log --date=iso --format='%h %ad %s' --diff-filter=A -- gen/runs

# 각 생성 실행이 기록한 출발 커밋과 작업 트리 상태 (dirty 는 모두 false)
grep -A2 '"git"' gen/runs/*/run.json

# 봉인 뒤 tests/baseline 에서 바뀐 것
git diff protocol-pilot HEAD --stat -- tests/baseline
```

이 명령들로 확인되는 내용:

- 기준 테스트 시나리오와 기대값(`tests/baseline/acc/scenarios/`, `baseline_scenarios.py`)은 `67df9e1` 한 커밋에서만 바뀌었고, 이 커밋은 `protocol-pilot` 의 조상입니다.
- 파일럿 생성 실행(`gen/runs/20261126T152900Z-856565`)의 `run.json` 은 출발 커밋 `7e64c98`(봉인 뒤)과 `dirty: false` 를 기록했습니다. 반복 생성 R1~R3 의 출발 커밋은 각각 `55bf0aa`, `2554e08`, `40ddc04` 입니다.
- 봉인 뒤 `tests/baseline` 에 추가된 파일은 `tests/baseline/acc/test_acc_baseline.py` 하나(6줄, 커밋 `f87f6d9`)입니다. 기준 시나리오 JSON을 pytest 로 실행하는 연결 파일이며 입력·기대값이 없고, 관문(`make gates`)은 이 파일을 쓰지 않습니다. 봉인 커밋에서 빠져 있던 것을 추가했고, 그 사실을 [docs/protocol.md](docs/protocol.md) 7절 "봉인 후 기록"에 적었습니다.
- 봉인 뒤에 생긴 일은 고치지 않고 각 프로토콜 문서의 "봉인 후 기록" 절에 남겼습니다([docs/protocol.md](docs/protocol.md) 7절, [docs/protocol-replication.md](docs/protocol-replication.md) 8절).

### 생성 조건 (요약)

- 모델 `claude-sonnet-5-5`, effort `high`, 온도 지정 없음, 요구사항당 5개, 요구사항 12개(REQ-ACC-004, 005, 007, 010, 011, 013, 016, 023, 025, 027, 031, 034).
- AI 에게 준 것: `requirements.yaml` 원문 전체, 대상 요구사항 ID, `gen/prompts/` 의 프롬프트. 주지 않은 것: 코드, 기준 테스트, 결정 기록.
- 출처: [docs/protocol.md](docs/protocol.md) 4절, [docs/protocol-replication.md](docs/protocol-replication.md) 2절

## 4. 주요 결과 요약

### 파일럿 (R0) — 요구사항별 변이 점수와 관문 ① 통과율

기준 테스트 38개, AI 생성 테스트 60개. 변이 점수 = 그 요구사항 태그 함수에 주입한 결함 중 그 요구사항을 검증하는 테스트가 잡은 비율. n/a = 원본에서 통과한 테스트가 없거나 결함 주입이 0개.

| 요구사항 | 결함 주입 수 | 변이 점수 기준 | 변이 점수 AI | 관문 ① 기준 | 관문 ① AI |
|---|---:|---:|---:|---:|---:|
| REQ-ACC-004 | 3 | 0.3333 | 1.0 | 1.0 | 1.0 |
| REQ-ACC-005 | 13 | 1.0 | 0.9231 | 판정 불가 | 판정 불가 |
| REQ-ACC-007 | 2 | 0.0 | 1.0 | 0.6667 | 0.8 |
| REQ-ACC-010 | 4 | 1.0 | 1.0 | 0.3333 | 0.7143 |
| REQ-ACC-011 | 2 | 1.0 | 1.0 | 판정 불가 | 판정 불가 |
| REQ-ACC-013 | 7 | 0.7143 | 1.0 | 1.0 | 0.875 |
| REQ-ACC-016 | 11 | 0.5455 | 0.8182 | 판정 불가 | 판정 불가 |
| REQ-ACC-023 | 0 | n/a | n/a | 판정 불가 | 판정 불가 |
| REQ-ACC-025 | 4 | 0.75 | 0.5 | 판정 불가 | 판정 불가 |
| REQ-ACC-027 | 27 | 0.5926 | 0.7407 | 1.0 | 1.0 |
| REQ-ACC-031 | 13 | 0.7692 | 0.8462 | 1.0 | 1.0 |
| REQ-ACC-034 | 13 | 0.6923 | 1.0 | 1.0 | 1.0 |

출처: [results/summary.csv](results/summary.csv). "판정 불가"는 태그 함수의 줄을 중립 시나리오가 모두 실행해 남는 줄이 없는 경우입니다([docs/protocol.md](docs/protocol.md) 5절).

- 결함 주입: 98개, 그중 컴파일 실패 1개(M0037). 출처: [results/mutants.csv](results/mutants.csv), [docs/protocol-replication.md](docs/protocol-replication.md) 8절
- 봉인 전 기준 테스트 실행: 통과 38 / 실패 0. 출처: [docs/protocol.md](docs/protocol.md) 3절
- AI 테스트 형식 오류(E3) 0개, 원본 구현에서 실패 1개(AI-…-0022, 학생 분류 E1 기대값 오류). 출처: [results/triage.csv](results/triage.csv), [results/replication/metrics/summary.md](results/replication/metrics/summary.md) M6
- 관문 ① 실패 7건(기준 3, AI 4)은 학생 검토 결과 모두 오탐(요구사항이 "적용되지 않음"을 확인하는 테스트). 출처: [results/gate1_review.csv](results/gate1_review.csv), [docs/protocol.md](docs/protocol.md) 7절
- 통과한 AI 테스트 표본 8개의 기대값은 8/8 정답("통과했지만 틀림" 0). 출처: [results/sample_check.csv](results/sample_check.csv), [docs/protocol.md](docs/protocol.md) 7절

### 반복 실험 (R1~R3) — 가설 판정

같은 조건으로 AI 테스트를 3회 더 생성했습니다(R1 55개, R2 60개, R3 60개. R1 은 REQ-ACC-027 시나리오 5개가 형식 오류 E3). 판정 규칙: R1~R3 중 2회 이상 성립하면 "반복 유지".

| 가설 | 판정 |
|---|---|
| H1 004·007·016·027·031 에서 AI 변이 점수 > 기준 | 5개 모두 반복 유지 (027 은 R1 이 n/a) |
| H2 005 에서 기준 > AI | 반복 안 됨 (1/3) |
| H2 025 에서 기준 > AI | 반복 유지 (3/3) |
| H3 AI 의 주 사건 전 mode 검사 비율 > 0 | 반복 유지 (R1 1.0, R2 0.6908, R3 0.9795; 기준 0/96) |
| H4 파일럿에서 AI 시나리오 하나만 잡은 결함 8개 중 놓치는 회차가 있음 | 성립 (7개가 한 회차 이상 미검출) |
| H5 AI 기대값 오류 ≤ 2개/회차 | 반복 유지 (R1~R3 모두 0) |

- 기준 ∪ AI 로 결함 주입을 모두 잡은 요구사항 수(/11): R0 7, R1 7, R2 6, R3 6
- 출처: [results/replication/metrics/summary.md](results/replication/metrics/summary.md), 가설 정의 [docs/protocol-replication.md](docs/protocol-replication.md) 4·6절

### 해석할 때 주의할 점

파일럿 규모(요구사항 12개), 학습용 제어 수치 사용, 판정·분류를 학생 1인이 한 점, 관문 ①이 중립 시나리오 하나에 의존하는 점, 동등 결함을 제외하지 않은 점 등은 [docs/protocol.md](docs/protocol.md) 6절 "알려진 한계"에 있습니다.

### 결과 파일 위치

| 위치 | 내용 |
|---|---|
| [results/](results/) (바로 아래 파일) | 파일럿 본실험 결과: `summary.csv`, `gate1.csv`, `mutants.csv`, `gates_run.json`, `triage.csv`, `gate1_review.csv`, `sample_check.csv`, `mutation_scores.png` 등 |
| [results/replication/](results/replication/) | 반복 실험: 회차별 `run-1/`~`run-3/`, 지표 `metrics/` |
| [results/explore/](results/explore/) | 봉인 후 탐색 분석(U1~U28). RQ 판정에 쓰지 않음. 각 항목의 방법은 [docs/protocol.md](docs/protocol.md) 7절 |
| [gen/runs/](gen/runs/) | AI 생성 원본: 실행마다 `run.json`(설정·해시·모델), `prompts/`, `responses/`, `scenarios/` |

## 5. 디렉터리 안내

| 경로 | 내용 |
|---|---|
| [src/](src/) | 검증 대상 ACC 제품 코드 (`acc.c`, `acc.h`). `hello.*` 는 초기 연결 확인용 예제 |
| [requirements/](requirements/) | 요구사항 `requirements.yaml` (REQ-ACC-001~036) |
| [tests/baseline/](tests/baseline/) | 학생이 기대값을 정한 기준 테스트 (시나리오 JSON 38개 + pytest 연결 파일) |
| [tests/explore/](tests/explore/) | 봉인 후 탐색용 시나리오·스크립트 (RQ 판정에 쓰지 않음) |
| [runner/](runner/) | C1 시나리오 러너, ctypes 바인딩, pytest 연동 |
| [traceability/](traceability/) | `@implements` 태그 파서, 테스트별 커버리지, 관문 ①② (`gates.py`), 측정 도구 C 코드 (`csrc/`) |
| [mutation/](mutation/) | 결함 주입 생성(`mutants.py`)과 실행 작업자 |
| [gates/](gates/) | 관문 ①의 중립 시나리오 |
| [gen/](gen/) | AI 테스트 생성 스크립트(`generate_tests.py`), 프로토콜 설정(`protocol.json`), 프롬프트(`prompts/`), 생성 원본(`runs/`) |
| [contracts/](contracts/) | 형식 계약(JSON 스키마, ID 규칙, 요구사항 자료형) |
| [tools/](tools/) | 봉인 후 탐색(`explore/`)과 반복 실험 지표(`replication/`) 스크립트 |
| [toy/](toy/) | 도구 개발용 장난감 대상(온도 조절기) |
| [scripts/](scripts/) | API 연결 확인(`check_api.py`), 변이 점수 그림(`plot_scores.py`) |
| [docs/](docs/) | 결정 기록, 위험 분석, 인터페이스 계약, 실험 프로토콜, 환경, 검토 기록, 포스터 그림 |
| [results/](results/) | 실험 결과 (4절 표 참조) |
| [Makefile](Makefile), [mk/](mk/) | 빌드·테스트·관문 타깃 |
| [CLAUDE.md](CLAUDE.md), [.claude/](.claude/) | Claude Code 작업 규칙과 설정 (7절) |

## 6. 재현 방법

### 필요한 도구

gcc, GNU Make, Cppcheck, Python 3, gcovr, pytest. 확인한 버전(gcc 13.3.0, GNU Make 4.3, Cppcheck 2.13.0, Python 3.12.3, gcovr 8.8, pytest 9.2.0, WSL2 Ubuntu 24.04)은 [docs/environment.md](docs/environment.md) 에 있고, `make env` 로 내 환경의 버전을 볼 수 있습니다.

### 설치와 전체 점검

아래 순서대로 실행합니다. `make runner-build` 는 반드시 `make check` 보다 먼저 실행해야 합니다.

```bash
# 1. 가상 환경과 의존성
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 2. 러너용 라이브러리 build-runner/libacc.so 빌드 (기준 테스트가 사용)
make runner-build

# 3. 전체 점검 (관문 출력은 임시 폴더로)
make check GATES_OUT=/tmp/acc-gates

# 4. make check 가 gen-test 에서 멈추므로, 그 뒤의 자체 시험을 따로 실행 (아래 알려진 사항 2)
make reqs-test runner-test toy-test
```

`make check` 는 빌드, 정적 분석(`src/`, `traceability/csrc/`), 기준 테스트, 커버리지 보고, 그리고 관문·생성 스크립트·요구사항 로더·러너·장난감 대상의 자체 시험을 차례로 실행합니다. 관문 자체 시험(`gates-test`)은 임시 폴더만 쓰지만, 습관적으로 `GATES_OUT` 을 임시 폴더로 지정해 두는 것을 권합니다.

**알려진 사항 (2026-12-02 새 폴더 재현에서 확인)**

1. **`make runner-build` 를 먼저 실행해야 하는 이유.** 기준 테스트는 러너용 라이브러리 `build-runner/libacc.so` 를 씁니다([runner/targets/acc.target.json](runner/targets/acc.target.json)). `make check` 는 기준 테스트(`make test`) 전에 이것을 만들지 않으므로, 새로 clone 한 폴더에서 2단계를 건너뛰면 기준 테스트 38개가 "libacc.so not found"로 실패합니다. 2단계를 거치면 41개(기준 38 + 연결 확인 예제 3)가 통과합니다. 같은 이유로 `make coverage` 보고에서 `src/acc.c` 는 0% 로 나옵니다(기준 테스트가 커버리지 빌드 `build/libacc.so` 를 쓰지 않음. 요구사항별 실행 경로는 관문 ①이 따로 측정함).
2. **`gen-test` 의 실패 1건은 정상입니다.** `gen/tests/test_generate.py::test_unsealed_protocol_refuses_real_run` 은 실험 프로토콜(`gen/protocol.json`)이 봉인되기 전 상태, 즉 설정 덮어쓰기 없이 실행하면 생성 스크립트가 거부하던 상태를 가정합니다. 봉인(`c792042`)과 대상 요구사항 12개 기록(`7e64c98`) 뒤에는 스크립트가 거부하지 않고 끝까지 실행하므로, 이 시험이 실패하는 것이 정상입니다. 시험은 가짜 클라이언트를 써서 API 를 부르지 않으며, **실험 결과와 무관합니다.** 봉인된 생성 도구(`gen/`)를 바꾸지 않으려고 이 시험을 고치지 않았습니다. 이 시험 하나만 실패하고 `make check` 가 여기서 멈추므로, 4단계로 나머지 시험을 실행합니다(모두 통과).
3. **2번 시험을 돌리면 미추적 파일이 생깁니다.** `results/generation/<실행 ID>.csv`(예: `results/generation/20261201T175508Z-8e0030.csv`) 하나가 생깁니다. 가짜 응답으로 만든 기록이라 실험 결과가 아닙니다. `git status` 로 확인한 뒤 지우십시오(커밋하지 마십시오).

### 관문 다시 실행하기

`make gates` 의 출력 폴더 기본값은 `results` 입니다. 그대로 실행하면 커밋된 파일럿 결과를 덮어쓰므로 반드시 `GATES_OUT` 을 임시 폴더로 지정하십시오.

```bash
# 파일럿 결과 재실행 예 (출력: /tmp/acc-gates/summary.csv 등)
make gates BASE=tests/baseline/acc/scenarios \
           AI=gen/runs/20261126T152900Z-856565/scenarios \
           GATES_OUT=/tmp/acc-gates
```

### AI 테스트 생성 (선택)

- 기존 결과를 재현하는 데에는 필요 없습니다. 생성 원본은 모두 [gen/runs/](gen/runs/) 에 있습니다.
- 새로 생성하려면 Anthropic API 키가 필요하고 API 사용 비용이 듭니다. `cp .env.example .env` 후 `.env` 에 키를 넣습니다(`.env` 는 커밋하지 않음).
- 연결 확인: `python scripts/check_api.py` (짧은 요청 1회)
- 생성 절차와 주의점: [docs/protocol.md](docs/protocol.md) 4절, [docs/protocol-replication.md](docs/protocol-replication.md) 3절

## 7. AI 관여 표시

| 산출물 | 누가 만들었나 |
|---|---|
| 요구사항·위험 분석 초안, 기준 시나리오 설계(입력 순서·검사할 출력), 프로토콜 추가 문안, 근거 지도 | 코치 AI 초안 → 학생 검토 |
| 구현(`src/`), 러너, 관문, 분석 스크립트, 표본 판정 | Claude Code (표본 판정은 학생 검토) |
| 기준 테스트 기대값, AI 테스트 실패 분류(`triage.csv`), 관문 ① 실패 판정(`gate1_review.csv`) | 학생 |
| 그림 F1·F2 | FigureLabs 생성 → 학생 대조·수정 |
| [gen/runs/](gen/runs/) 의 생성 시나리오 | 실험 대상 모델이 생성 (각 `run.json` 의 `model` 값: `claude-sonnet-5-5`) |

- [CLAUDE.md](CLAUDE.md) 는 Claude Code 에게 준 작업 규칙입니다. 코딩 규칙과 함께 실험 독립성 규칙(생성 결과 `gen/runs/` 수정 금지, AI 테스트·오라클 기대값 직접 작성 금지, 테스트를 통과시키려고 요구사항 수정 금지, 생성 프롬프트에 `src/` 코드 포함 금지)을 담고 있어 그대로 공개합니다.
- 기준 테스트 설계에서 학생이 바꾼 부분과 기대값 작성 원칙은 [docs/protocol.md](docs/protocol.md) 2절에 있습니다.
- "근거 지도"의 저장소 안 위치는 **학생 확인 필요**.

## 8. 알려 둘 점

- 결과 JSON 일부(예: `results/gates_run.json`, `results/replication/run-*/gates_run.json`)에 `/home/...` 로 시작하는 절대 경로가 들어 있습니다. 실행 환경 기록이며, 봉인된 결과라 수정하지 않았습니다.
- 문서와 결과에 적힌 커밋 해시는 이 저장소 이력 기준입니다.

## 9. 라이선스

- 코드: MIT — [LICENSE](LICENSE)
  (`src/`, `runner/`, `traceability/`, `gates/`, `mutation/`, `contracts/`, `gen/*.py`, `tools/`, `scripts/`, `toy/` 의 코드, `mk/`, `Makefile`, `tests/` 의 코드)
- 문서·데이터·그림: CC BY 4.0 — [LICENSE-docs](LICENSE-docs)
  (`docs/`, `requirements/`, `results/`, `gen/runs/`, `gen/prompts/`, `tests/` 의 시나리오 JSON, 그림)
- 위 목록으로 정해지지 않는 파일은 **코드는 MIT, 그 밖은 CC BY 4.0** 원칙을 따릅니다.

ISO 15622, ISO 26262, KS 조항·표 번호와 조항 확인을 위한 짧은 인용은 출처를 밝혀 참조용으로만 실었으며, 표준 문서 자체에 대한 권리는 각 권리자에게 있습니다. 표준 문서의 전문이나 표 전체는 싣지 않았습니다.
