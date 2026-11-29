# REQ-ACC-016 시나리오의 단계별 실제 입력 (U1 작업 3)

봉인 후 탐색(U1). `tools/explore/u1/inputs_016.py`가 생성. 입력은 defaults → 이전 단계 `in`(유지) → 이번 `in` → 첫 주기에만 `pulse`(C1-2)를 반영한 값이다. 값 뒤의 ᵖ는 pulse라 그 단계의 첫 주기에만 그 값이고 둘째 주기부터 유지 값으로 돌아간다는 뜻이다.

- prev.mode / mode(실제): 원본 라이브러리(build-explore/u1/orig)로 실행한 값. 단계의 첫 주기 기준, 단계 안에서 바뀌면 `a→b`.
- 기대 mode: 그 단계의 mode 검사. ∀ = expect(모든 주기), 끝 = expect_last, ∃ = expect_eventually.
- ★: 그 단계의 어떤 주기에서 "prev.mode가 ACTIVE이고 driver_brake 또는 btn_cancel이 true이며, 더 높은 순위 조건(btn_off, fault_condition = ¬sensor_valid ∨ engine_fault ∨ brake_fault ∨ ¬plausible)과 저속 해제(v_ego < v_off = 5.56)가 없음"이 성립. 괄호 안은 그 주기 번호.

## BL-016-01 (기준)

- 제목: 브레이크 + CANCEL + 저속 동시
- verifies: REQ-ACC-016
- 파일: `tests/baseline/acc/scenarios/BL-016-01.json`

| 단계 | 주기 | repeat | driver_brake | btn_cancel | btn_off | btn_set | btn_on | v_ego | sensor_valid | engine_fault | brake_fault | prev.mode(실제) | 기대 mode | mode(실제) | ★ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 0 | 1 | · | · | · | · | T | 20 | T | · | · | OFF | — | STANDBY |  |
| 1 | 1 | 1 | · | · | · | T | · | 20 | T | · | · | STANDBY | — | ACTIVE_SPEED |  |
| 2 | 2 | 1 | T | T | · | · | · | 5 | T | · | · | ACTIVE_SPEED | ∀=STANDBY | STANDBY |  |

★ 단계 없음.

## BL-016-02 (기준)

- 제목: 제동 고장 + 브레이크 동시
- verifies: REQ-ACC-016
- 파일: `tests/baseline/acc/scenarios/BL-016-02.json`

| 단계 | 주기 | repeat | driver_brake | btn_cancel | btn_off | btn_set | btn_on | v_ego | sensor_valid | engine_fault | brake_fault | prev.mode(실제) | 기대 mode | mode(실제) | ★ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 0 | 1 | · | · | · | · | T | 20 | T | · | · | OFF | — | STANDBY |  |
| 1 | 1 | 1 | · | · | · | T | · | 20 | T | · | · | STANDBY | — | ACTIVE_SPEED |  |
| 2 | 2 | 1 | T | · | · | · | · | 20 | T | · | T | ACTIVE_SPEED | ∀=FAULT | FAULT |  |

★ 단계 없음.

## BL-016-03 (기준)

- 제목: OFF 버튼 + 센서 무효 동시
- verifies: REQ-ACC-016
- 파일: `tests/baseline/acc/scenarios/BL-016-03.json`

| 단계 | 주기 | repeat | driver_brake | btn_cancel | btn_off | btn_set | btn_on | v_ego | sensor_valid | engine_fault | brake_fault | prev.mode(실제) | 기대 mode | mode(실제) | ★ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 0 | 1 | · | · | · | · | T | 20 | T | · | · | OFF | — | STANDBY |  |
| 1 | 1 | 1 | · | · | · | T | · | 20 | T | · | · | STANDBY | — | ACTIVE_SPEED |  |
| 2 | 2 | 1 | · | · | T | · | · | 20 | · | · | · | ACTIVE_SPEED | ∀=OFF | OFF |  |

★ 단계 없음.

## AI-20261126T152900Z-856565-0018 (AI)

- 제목: 저속 해제 조건과 OFF 버튼이 동시에 성립하면 OFF가 우선
- verifies: REQ-ACC-010, REQ-ACC-016
- 파일: `gen/runs/20261126T152900Z-856565/scenarios/AI-20261126T152900Z-856565-0018.json`

| 단계 | 주기 | repeat | driver_brake | btn_cancel | btn_off | btn_set | btn_on | v_ego | sensor_valid | engine_fault | brake_fault | prev.mode(실제) | 기대 mode | mode(실제) | ★ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 0 | 1 | · | · | · | · | T | 20 | T | · | · | OFF | ∀=STANDBY | STANDBY |  |
| 1 | 1 | 1 | · | · | · | T | · | 20 | T | · | · | STANDBY | ∀=ACTIVE_SPEED | ACTIVE_SPEED |  |
| 2 | 2 | 1 | · | · | T | · | · | 3 | T | · | · | ACTIVE_SPEED | ∀=OFF ∀≠STANDBY | OFF |  |
| 3 | 3–4 | 2 | · | · | · | · | · | 3 | T | · | · | OFF | ∀=OFF | OFF |  |

★ 단계 없음.

## AI-20261126T152900Z-856565-0019 (AI)

- 제목: 저속 해제 조건과 센서 고장이 동시에 성립하면 FAULT가 우선
- verifies: REQ-ACC-010, REQ-ACC-013, REQ-ACC-016
- 파일: `gen/runs/20261126T152900Z-856565/scenarios/AI-20261126T152900Z-856565-0019.json`

| 단계 | 주기 | repeat | driver_brake | btn_cancel | btn_off | btn_set | btn_on | v_ego | sensor_valid | engine_fault | brake_fault | prev.mode(실제) | 기대 mode | mode(실제) | ★ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 0 | 1 | · | · | · | · | T | 20 | T | · | · | OFF | ∀=STANDBY | STANDBY |  |
| 1 | 1 | 1 | · | · | · | T | · | 20 | T | · | · | STANDBY | ∀=ACTIVE_SPEED | ACTIVE_SPEED |  |
| 2 | 2 | 1 | · | · | · | · | · | 3 | · | · | · | ACTIVE_SPEED | ∀=FAULT ∀≠STANDBY | FAULT |  |

★ 단계 없음.

## AI-20261126T152900Z-856565-0031 (AI)

- 제목: ACTIVE에서 OFF 버튼은 고장·브레이크·CANCEL·저속 조건과 동시에 성립해도 OFF가 된다
- verifies: REQ-ACC-016
- 파일: `gen/runs/20261126T152900Z-856565/scenarios/AI-20261126T152900Z-856565-0031.json`

| 단계 | 주기 | repeat | driver_brake | btn_cancel | btn_off | btn_set | btn_on | v_ego | sensor_valid | engine_fault | brake_fault | prev.mode(실제) | 기대 mode | mode(실제) | ★ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 0 | 1 | · | · | · | · | T | 20 | T | · | · | OFF | ∀=STANDBY | STANDBY |  |
| 1 | 1 | 1 | · | · | · | T | · | 20 | T | · | · | STANDBY | ∀=ACTIVE_SPEED | ACTIVE_SPEED |  |
| 2 | 2–3 | 2 | · | · | · | · | · | 20 | T | · | · | ACTIVE_SPEED | ∀=ACTIVE_SPEED | ACTIVE_SPEED |  |
| 3 | 4 | 1 | T | T | T | · | · | 3 | · | · | · | ACTIVE_SPEED | ∀=OFF | OFF |  |
| 4 | 5–6 | 2 | T | · | · | · | · | 3 | · | · | · | OFF | ∀=OFF | OFF |  |

★ 단계 없음.

## AI-20261126T152900Z-856565-0032 (AI)

- 제목: ACTIVE에서 고장 조건은 브레이크·CANCEL·저속 해제보다 우선하여 FAULT가 된다
- verifies: REQ-ACC-016
- 파일: `gen/runs/20261126T152900Z-856565/scenarios/AI-20261126T152900Z-856565-0032.json`

| 단계 | 주기 | repeat | driver_brake | btn_cancel | btn_off | btn_set | btn_on | v_ego | sensor_valid | engine_fault | brake_fault | prev.mode(실제) | 기대 mode | mode(실제) | ★ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 0 | 1 | · | · | · | · | T | 20 | T | · | · | OFF | ∀=STANDBY | STANDBY |  |
| 1 | 1 | 1 | · | · | · | T | · | 20 | T | · | · | STANDBY | ∀=ACTIVE_SPEED | ACTIVE_SPEED |  |
| 2 | 2 | 1 | T | T | · | · | · | 3 | T | T | · | ACTIVE_SPEED | ∀=FAULT | FAULT |  |

★ 단계 없음.

## AI-20261126T152900Z-856565-0033 (AI)

- 제목: STANDBY에서 SET 활성화 조건이 충족돼도 센서 고장이 동시에 있으면 FAULT
- verifies: REQ-ACC-016
- 파일: `gen/runs/20261126T152900Z-856565/scenarios/AI-20261126T152900Z-856565-0033.json`

| 단계 | 주기 | repeat | driver_brake | btn_cancel | btn_off | btn_set | btn_on | v_ego | sensor_valid | engine_fault | brake_fault | prev.mode(실제) | 기대 mode | mode(실제) | ★ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 0 | 1 | · | · | · | · | T | 20 | T | · | · | OFF | ∀=STANDBY | STANDBY |  |
| 1 | 1–2 | 2 | · | · | · | · | · | 20 | T | · | · | STANDBY | ∀=STANDBY | STANDBY |  |
| 2 | 3 | 1 | · | · | · | T | · | 20 | · | · | · | STANDBY | ∀=FAULT | FAULT |  |

★ 단계 없음.

## AI-20261126T152900Z-856565-0034 (AI)

- 제목: STANDBY·ACTIVE에서 상위 조건이 SET·ON보다 우선하고, 전이 조건이 없으면 모드를 유지한다
- verifies: REQ-ACC-016
- 파일: `gen/runs/20261126T152900Z-856565/scenarios/AI-20261126T152900Z-856565-0034.json`

| 단계 | 주기 | repeat | driver_brake | btn_cancel | btn_off | btn_set | btn_on | v_ego | sensor_valid | engine_fault | brake_fault | prev.mode(실제) | 기대 mode | mode(실제) | ★ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 0 | 1 | · | · | · | · | T | 20 | T | · | · | OFF | ∀=STANDBY | STANDBY |  |
| 1 | 1 | 1 | T | · | · | T | · | 20 | T | · | · | STANDBY | ∀=STANDBY | STANDBY |  |
| 2 | 2 | 1 | · | T | · | T | · | 20 | T | · | · | STANDBY | ∀=STANDBY | STANDBY |  |
| 3 | 3 | 1 | · | · | · | T | · | 20 | T | · | · | STANDBY | ∀=ACTIVE_SPEED | ACTIVE_SPEED |  |
| 4 | 4–6 | 3 | · | · | · | Tᵖ | Tᵖ | 20 | T | · | · | ACTIVE_SPEED | ∀=ACTIVE_SPEED | ACTIVE_SPEED |  |
| 5 | 7 | 1 | · | · | · | T | · | 5 | T | · | · | ACTIVE_SPEED | ∀=STANDBY | STANDBY |  |

★ 단계 없음.

## AI-20261126T152900Z-856565-0035 (AI)

- 제목: OFF에서 ON과 OFF 동시 입력, 자가 테스트 실패 상황의 우선순위
- verifies: REQ-ACC-016
- 파일: `gen/runs/20261126T152900Z-856565/scenarios/AI-20261126T152900Z-856565-0035.json`

| 단계 | 주기 | repeat | driver_brake | btn_cancel | btn_off | btn_set | btn_on | v_ego | sensor_valid | engine_fault | brake_fault | prev.mode(실제) | 기대 mode | mode(실제) | ★ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 0–1 | 2 | · | · | · | · | · | 20 | · | · | · | OFF | ∀=OFF | OFF |  |
| 1 | 2 | 1 | · | · | T | · | T | 20 | · | · | · | OFF | ∀=OFF | OFF |  |
| 2 | 3 | 1 | · | · | · | · | T | 20 | · | · | · | OFF | ∀=FAULT | FAULT |  |

★ 단계 없음.

## 요약

| 시나리오 | 그룹 | ★ 단계 | ACTIVE에서 브레이크/CANCEL이 있었지만 ★가 아닌 주기 (이유) |
|---|---|---|---|
| BL-016-01 | 기준 | 없음 | 주기 2: driver_brake+btn_cancel 있으나 저속(v_ego 5) |
| BL-016-02 | 기준 | 없음 | 주기 2: driver_brake 있으나 고장 |
| BL-016-03 | 기준 | 없음 | — |
| AI-20261126T152900Z-856565-0018 | AI | 없음 | — |
| AI-20261126T152900Z-856565-0019 | AI | 없음 | — |
| AI-20261126T152900Z-856565-0031 | AI | 없음 | 주기 4: driver_brake+btn_cancel 있으나 btn_off, 고장, 저속(v_ego 3) |
| AI-20261126T152900Z-856565-0032 | AI | 없음 | 주기 2: driver_brake+btn_cancel 있으나 고장, 저속(v_ego 3) |
| AI-20261126T152900Z-856565-0033 | AI | 없음 | — |
| AI-20261126T152900Z-856565-0034 | AI | 없음 | — |
| AI-20261126T152900Z-856565-0035 | AI | 없음 | — |

016 시나리오 10개 중 ★ 단계가 있는 시나리오: 0개.
