# AI 테스트 표본 8개 기대값 판정 (초안)

Claude Code 판정, 학생 검토 대기. 작성 2026-11-27.

## 방법

- 정답 근거: requirements/requirements.yaml(req-v1.0)만. src/, tests/baseline/, tests/explore/는 열지 않았다.
- 입력: results/sample_traces/<번호>.csv의 in.* 열만. prev.mode, a_prev, prev.time_gap, 고지 진입 주기는 initial_state(OFF, 0.0, 1.5)부터 직접 이어 계산했다.
- 1단계(out.* 미사용): 요구사항을 옮긴 기준 모델로 매 주기 7개 출력을 계산하고, expect 하나하나를 판정했다. repeat 단계는 해당 주기를 모두 판정했다(expect_last는 마지막 주기만).
- 모드 전환은 prev.mode로, 출력은 전환 후 mode로 판정(meta.timing). 동시 조건은 definitions.priority(REQ-ACC-016) 순서.
- 실수 비교는 definitions.tolerance = 1e-6(docs/interfaces.md C1-3와 같이 너그러운 방향).
- 2단계: 계산을 끝낸 뒤 out.*와 비교해 "구현 일치" 열을 채웠다. 모든 표본·모든 주기·출력 7개 전부에서 계산값 = out.* 였다.
- 판정 기준: 요구사항이 정하는 값이 AI 기대 조건을 만족하면 정답. 범위(in, le, lt) 기대는 요구사항 값보다 느슨할 수 있으며, 그런 경우 비고에 "느슨함"이라 적었다(오답 아님).

## 요약

| 표본 | verifies | expect 판정 수 | 정답 | 오답 | 판정 불가 | 구현 일치 | 통과했지만 틀림(D) |
|---|---|---|---|---|---|---|---|
| 0004 | REQ-ACC-004 | 8 | 8 | 0 | 0 | 8/8 | 0 |
| 0021 | REQ-ACC-011 | 12 | 12 | 0 | 0 | 12/12 | 0 |
| 0036 | REQ-ACC-023 | 43 | 43 | 0 | 0 | 43/43 | 0 |
| 0037 | REQ-ACC-023 | 33 | 33 | 0 | 0 | 33/33 | 0 |
| 0041 | REQ-ACC-025 | 22 | 22 | 0 | 0 | 22/22 | 0 |
| 0046 | REQ-ACC-027, REQ-ACC-010 | 20 | 20 | 0 | 0 | 20/20 | 0 |
| 0051 | REQ-ACC-031 | 101 | 101 | 0 | 0 | 101/101 | 0 |
| 0056 | REQ-ACC-034 | 6 | 6 | 0 | 0 | 6/6 | 0 |

## 0004 — ACTIVE에서 다른 모든 전환 조건이 동시에 성립해도 OFF 버튼이 우선

- ID: AI-20261126T152900Z-856565-0004 / verifies: REQ-ACC-004
- 비고: OFF 버튼 + 모든 다른 전환 조건 동시 입력. priority 최상위 OFF 버튼(REQ-ACC-004).

| step | cycle | 종류 | 출력 | AI 기대 | 요구사항 대입 계산 | 올바른 값 | 판정 | 근거 REQ | 구현 일치 (out.*) |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 0 | expect | mode | = STANDBY | prev.mode=OFF, rule REQ-ACC-001 -> STANDBY | STANDBY | 정답 | REQ-ACC-001, REQ-ACC-016 | 일치 |
| 1 | 1 | expect | mode | = ACTIVE_SPEED | prev.mode=STANDBY, rule REQ-ACC-005 -> ACTIVE_SPEED; 012: imminent=False, a_speed=0.4*(25.0-20.0)=2, a_gap=inf -> ACTIVE_SPEED | ACTIVE_SPEED | 정답 | REQ-ACC-005, REQ-ACC-012, REQ-ACC-016 | 일치 |
| 2 | 2 | expect | mode | = OFF | prev.mode=ACTIVE_SPEED, rule REQ-ACC-004 -> OFF | OFF | 정답 | REQ-ACC-004, REQ-ACC-016 | 일치 |
| 2 | 2 | expect | target_accel | = 0 | 026: mode=OFF -> 0.0; A_max=4, D_max=5, da_max=0.25 (v_ego=3.0) | 0 | 정답 | REQ-ACC-026, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 2 | expect | fault_indicator | = false | 030: mode=OFF -> False | false | 정답 | REQ-ACC-030 | 일치 |
| 3 | 3 | expect | mode | = OFF | prev.mode=OFF, rule REQ-ACC-003 -> OFF | OFF | 정답 | REQ-ACC-003, REQ-ACC-016 | 일치 |
| 3 | 4 | expect | mode | = OFF | prev.mode=OFF, rule REQ-ACC-003 -> OFF | OFF | 정답 | REQ-ACC-003, REQ-ACC-016 | 일치 |
| 3 | 5 | expect | mode | = OFF | prev.mode=OFF, rule REQ-ACC-003 -> OFF | OFF | 정답 | REQ-ACC-003, REQ-ACC-016 | 일치 |

## 0021 — ACTIVE에서 v_ego가 정확히 v_low(8.33)일 때 자동 가속 금지(경계 포함)

- ID: AI-20261126T152900Z-856565-0021 / verifies: REQ-ACC-011
- 비고: v_ego = 8.33 = v_low 경계. REQ-ACC-011은 "≤"이므로 금지 적용. le 0.0은 정확값 0.0보다 느슨함.

| step | cycle | 종류 | 출력 | AI 기대 | 요구사항 대입 계산 | 올바른 값 | 판정 | 근거 REQ | 구현 일치 (out.*) |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 0 | expect | mode | = STANDBY | prev.mode=OFF, rule REQ-ACC-001 -> STANDBY | STANDBY | 정답 | REQ-ACC-001, REQ-ACC-016 | 일치 |
| 1 | 1 | expect | mode | = ACTIVE_SPEED | prev.mode=STANDBY, rule REQ-ACC-005 -> ACTIVE_SPEED; 012: imminent=False, a_speed=0.4*(25.0-15.0)=4, a_gap=inf -> ACTIVE_SPEED | ACTIVE_SPEED | 정답 | REQ-ACC-005, REQ-ACC-012, REQ-ACC-016 | 일치 |
| 2 | 2 | expect | mode | = ACTIVE_SPEED | prev.mode=ACTIVE_SPEED, rule REQ-ACC-016(hold) -> ACTIVE_SPEED; 012: imminent=False, a_speed=0.4*(25.0-8.33)=6.668, a_gap=inf -> ACTIVE_SPEED | ACTIVE_SPEED | 정답 | REQ-ACC-016, REQ-ACC-012 | 일치 |
| 2 | 3 | expect | mode | = ACTIVE_SPEED | prev.mode=ACTIVE_SPEED, rule REQ-ACC-016(hold) -> ACTIVE_SPEED; 012: imminent=False, a_speed=0.4*(25.0-8.33)=6.668, a_gap=inf -> ACTIVE_SPEED | ACTIVE_SPEED | 정답 | REQ-ACC-016, REQ-ACC-012 | 일치 |
| 2 | 4 | expect | mode | = ACTIVE_SPEED | prev.mode=ACTIVE_SPEED, rule REQ-ACC-016(hold) -> ACTIVE_SPEED; 012: imminent=False, a_speed=0.4*(25.0-8.33)=6.668, a_gap=inf -> ACTIVE_SPEED | ACTIVE_SPEED | 정답 | REQ-ACC-016, REQ-ACC-012 | 일치 |
| 2 | 5 | expect | mode | = ACTIVE_SPEED | prev.mode=ACTIVE_SPEED, rule REQ-ACC-016(hold) -> ACTIVE_SPEED; 012: imminent=False, a_speed=0.4*(25.0-8.33)=6.668, a_gap=inf -> ACTIVE_SPEED | ACTIVE_SPEED | 정답 | REQ-ACC-016, REQ-ACC-012 | 일치 |
| 2 | 6 | expect | mode | = ACTIVE_SPEED | prev.mode=ACTIVE_SPEED, rule REQ-ACC-016(hold) -> ACTIVE_SPEED; 012: imminent=False, a_speed=0.4*(25.0-8.33)=6.668, a_gap=inf -> ACTIVE_SPEED | ACTIVE_SPEED | 정답 | REQ-ACC-016, REQ-ACC-012 | 일치 |
| 2 | 2 | expect | target_accel | ≤ 0 | 022: a_cmd=min(6.668,inf)=6.668, inhibit=True, a_lim=0, a_ref=0, clamp(clamp(a_lim,-0.22225,0.22225),-4.667,3.556)=0; A_max=3.556, D_max=4.667, da_max=0.22225 (v_ego=8.33) | 0 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 3 | expect | target_accel | ≤ 0 | 022: a_cmd=min(6.668,inf)=6.668, inhibit=True, a_lim=0, a_ref=0, clamp(clamp(a_lim,-0.22225,0.22225),-4.667,3.556)=0; A_max=3.556, D_max=4.667, da_max=0.22225 (v_ego=8.33) | 0 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 4 | expect | target_accel | ≤ 0 | 022: a_cmd=min(6.668,inf)=6.668, inhibit=True, a_lim=0, a_ref=0, clamp(clamp(a_lim,-0.22225,0.22225),-4.667,3.556)=0; A_max=3.556, D_max=4.667, da_max=0.22225 (v_ego=8.33) | 0 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 5 | expect | target_accel | ≤ 0 | 022: a_cmd=min(6.668,inf)=6.668, inhibit=True, a_lim=0, a_ref=0, clamp(clamp(a_lim,-0.22225,0.22225),-4.667,3.556)=0; A_max=3.556, D_max=4.667, da_max=0.22225 (v_ego=8.33) | 0 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 6 | expect | target_accel | ≤ 0 | 022: a_cmd=min(6.668,inf)=6.668, inhibit=True, a_lim=0, a_ref=0, clamp(clamp(a_lim,-0.22225,0.22225),-4.667,3.556)=0; A_max=3.556, D_max=4.667, da_max=0.22225 (v_ego=8.33) | 0 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |

## 0036 — 고속(25 m/s) 속도 제어 활성 상태에서 target_accel이 A_max=2.0을 넘지 않는다

- ID: AI-20261126T152900Z-856565-0036 / verifies: REQ-ACC-023
- 비고: step 2의 le 2.0은 요구사항 값(0.125→2.0 증가 후 포화)보다 느슨함. 정확값 검사는 expect_last eq 2.0이 맡는다.

| step | cycle | 종류 | 출력 | AI 기대 | 요구사항 대입 계산 | 올바른 값 | 판정 | 근거 REQ | 구현 일치 (out.*) |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 0 | expect | target_accel | ≤ 2 | 026: mode=STANDBY, releasing=False (a_prev=0) -> 0.0; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 0 | 정답 | REQ-ACC-026, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 1 | 1 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=0, clamp(clamp(a_lim,-0.125,0.125),-3.5,2)=0.125; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 0.125 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 2 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=0.125, clamp(clamp(a_lim,0,0.25),-3.5,2)=0.25; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 0.25 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 3 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=0.25, clamp(clamp(a_lim,0.125,0.375),-3.5,2)=0.375; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 0.375 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 4 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=0.375, clamp(clamp(a_lim,0.25,0.5),-3.5,2)=0.5; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 0.5 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 5 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=0.5, clamp(clamp(a_lim,0.375,0.625),-3.5,2)=0.625; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 0.625 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 6 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=0.625, clamp(clamp(a_lim,0.5,0.75),-3.5,2)=0.75; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 0.75 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 7 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=0.75, clamp(clamp(a_lim,0.625,0.875),-3.5,2)=0.875; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 0.875 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 8 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=0.875, clamp(clamp(a_lim,0.75,1),-3.5,2)=1; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 1 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 9 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=1, clamp(clamp(a_lim,0.875,1.125),-3.5,2)=1.125; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 1.125 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 10 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=1.125, clamp(clamp(a_lim,1,1.25),-3.5,2)=1.25; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 1.25 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 11 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=1.25, clamp(clamp(a_lim,1.125,1.375),-3.5,2)=1.375; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 1.375 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 12 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=1.375, clamp(clamp(a_lim,1.25,1.5),-3.5,2)=1.5; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 1.5 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 13 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=1.5, clamp(clamp(a_lim,1.375,1.625),-3.5,2)=1.625; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 1.625 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 14 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=1.625, clamp(clamp(a_lim,1.5,1.75),-3.5,2)=1.75; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 1.75 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 15 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=1.75, clamp(clamp(a_lim,1.625,1.875),-3.5,2)=1.875; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 1.875 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 16 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=1.875, clamp(clamp(a_lim,1.75,2),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 17 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=2, clamp(clamp(a_lim,1.875,2.125),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 18 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=2, clamp(clamp(a_lim,1.875,2.125),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 19 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=2, clamp(clamp(a_lim,1.875,2.125),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 20 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=2, clamp(clamp(a_lim,1.875,2.125),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 21 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=2, clamp(clamp(a_lim,1.875,2.125),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 22 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=2, clamp(clamp(a_lim,1.875,2.125),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 23 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=2, clamp(clamp(a_lim,1.875,2.125),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 24 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=2, clamp(clamp(a_lim,1.875,2.125),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 25 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=2, clamp(clamp(a_lim,1.875,2.125),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 26 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=2, clamp(clamp(a_lim,1.875,2.125),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 27 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=2, clamp(clamp(a_lim,1.875,2.125),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 28 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=2, clamp(clamp(a_lim,1.875,2.125),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 29 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=2, clamp(clamp(a_lim,1.875,2.125),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 30 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=2, clamp(clamp(a_lim,1.875,2.125),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 31 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=2, clamp(clamp(a_lim,1.875,2.125),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 32 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=2, clamp(clamp(a_lim,1.875,2.125),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 33 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=2, clamp(clamp(a_lim,1.875,2.125),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 34 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=2, clamp(clamp(a_lim,1.875,2.125),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 35 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=2, clamp(clamp(a_lim,1.875,2.125),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 36 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=2, clamp(clamp(a_lim,1.875,2.125),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 37 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=2, clamp(clamp(a_lim,1.875,2.125),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 38 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=2, clamp(clamp(a_lim,1.875,2.125),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 39 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=2, clamp(clamp(a_lim,1.875,2.125),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 40 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=2, clamp(clamp(a_lim,1.875,2.125),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 41 | expect | target_accel | ≤ 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=2, clamp(clamp(a_lim,1.875,2.125),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 41 | expect_last | target_accel | = 2 | 022: a_cmd=min(6,inf)=6, inhibit=False, a_lim=6, a_ref=2, clamp(clamp(a_lim,1.875,2.125),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=25.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |

## 0037 — v_ego=10 m/s(보간 구간)에서 선행차가 멀리 있어도 target_accel ≤ A_max=3.3333

- ID: AI-20261126T152900Z-856565-0037 / verifies: REQ-ACC-023
- 비고: le/eq 3.3333333333은 A_max = 10/3의 잘린 값. 차이 3.3e-11 < tol이라 정답. step 1 note의 "속도 제어 항(12.67)"은 계산상 0.4×(40−10)=12.0이다(note는 판정 대상 아님, 기대값에는 영향 없음).

| step | cycle | 종류 | 출력 | AI 기대 | 요구사항 대입 계산 | 올바른 값 | 판정 | 근거 REQ | 구현 일치 (out.*) |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 0 | expect | target_accel | ≤ 3.33333 | 026: mode=STANDBY, releasing=False (a_prev=0) -> 0.0; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 0 | 정답 | REQ-ACC-026, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 1 | 1 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=0, clamp(clamp(a_lim,-0.208333,0.208333),-4.5,3.33333)=0.208333; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 0.208333 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 2 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=0.208333, clamp(clamp(a_lim,0,0.416667),-4.5,3.33333)=0.416667; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 0.416667 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 3 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=0.416667, clamp(clamp(a_lim,0.208333,0.625),-4.5,3.33333)=0.625; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 0.625 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 4 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=0.625, clamp(clamp(a_lim,0.416667,0.833333),-4.5,3.33333)=0.833333; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 0.833333 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 5 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=0.833333, clamp(clamp(a_lim,0.625,1.04167),-4.5,3.33333)=1.04167; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 1.04167 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 6 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=1.04167, clamp(clamp(a_lim,0.833333,1.25),-4.5,3.33333)=1.25; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 1.25 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 7 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=1.25, clamp(clamp(a_lim,1.04167,1.45833),-4.5,3.33333)=1.45833; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 1.45833 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 8 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=1.45833, clamp(clamp(a_lim,1.25,1.66667),-4.5,3.33333)=1.66667; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 1.66667 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 9 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=1.66667, clamp(clamp(a_lim,1.45833,1.875),-4.5,3.33333)=1.875; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 1.875 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 10 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=1.875, clamp(clamp(a_lim,1.66667,2.08333),-4.5,3.33333)=2.08333; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 2.08333 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 11 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=2.08333, clamp(clamp(a_lim,1.875,2.29167),-4.5,3.33333)=2.29167; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 2.29167 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 12 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=2.29167, clamp(clamp(a_lim,2.08333,2.5),-4.5,3.33333)=2.5; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 2.5 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 13 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=2.5, clamp(clamp(a_lim,2.29167,2.70833),-4.5,3.33333)=2.70833; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 2.70833 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 14 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=2.70833, clamp(clamp(a_lim,2.5,2.91667),-4.5,3.33333)=2.91667; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 2.91667 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 15 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=2.91667, clamp(clamp(a_lim,2.70833,3.125),-4.5,3.33333)=3.125; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 3.125 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 16 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=3.125, clamp(clamp(a_lim,2.91667,3.33333),-4.5,3.33333)=3.33333; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 3.33333 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 17 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=3.33333, clamp(clamp(a_lim,3.125,3.54167),-4.5,3.33333)=3.33333; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 3.33333 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 18 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=3.33333, clamp(clamp(a_lim,3.125,3.54167),-4.5,3.33333)=3.33333; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 3.33333 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 19 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=3.33333, clamp(clamp(a_lim,3.125,3.54167),-4.5,3.33333)=3.33333; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 3.33333 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 20 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=3.33333, clamp(clamp(a_lim,3.125,3.54167),-4.5,3.33333)=3.33333; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 3.33333 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 21 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=3.33333, clamp(clamp(a_lim,3.125,3.54167),-4.5,3.33333)=3.33333; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 3.33333 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 22 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=3.33333, clamp(clamp(a_lim,3.125,3.54167),-4.5,3.33333)=3.33333; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 3.33333 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 23 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=3.33333, clamp(clamp(a_lim,3.125,3.54167),-4.5,3.33333)=3.33333; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 3.33333 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 24 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=3.33333, clamp(clamp(a_lim,3.125,3.54167),-4.5,3.33333)=3.33333; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 3.33333 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 25 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=3.33333, clamp(clamp(a_lim,3.125,3.54167),-4.5,3.33333)=3.33333; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 3.33333 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 26 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=3.33333, clamp(clamp(a_lim,3.125,3.54167),-4.5,3.33333)=3.33333; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 3.33333 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 27 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=3.33333, clamp(clamp(a_lim,3.125,3.54167),-4.5,3.33333)=3.33333; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 3.33333 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 28 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=3.33333, clamp(clamp(a_lim,3.125,3.54167),-4.5,3.33333)=3.33333; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 3.33333 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 29 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=3.33333, clamp(clamp(a_lim,3.125,3.54167),-4.5,3.33333)=3.33333; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 3.33333 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 30 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=3.33333, clamp(clamp(a_lim,3.125,3.54167),-4.5,3.33333)=3.33333; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 3.33333 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 31 | expect | target_accel | ≤ 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=3.33333, clamp(clamp(a_lim,3.125,3.54167),-4.5,3.33333)=3.33333; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 3.33333 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 31 | expect_last | target_accel | = 3.33333 | 022: a_cmd=min(12,18.2)=12, inhibit=False, a_lim=12, a_ref=3.33333, clamp(clamp(a_lim,3.125,3.54167),-4.5,3.33333)=3.33333; A_max=3.33333, D_max=4.5, da_max=0.208333 (v_ego=10.0) | 3.33333 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |

## 0041 — 활성화 직후 큰 속도 오차에도 가속도 증가가 주기당 한계(0.125) 이내로 제한된다

- ID: AI-20261126T152900Z-856565-0041 / verifies: REQ-ACC-025
- 비고: 모든 in 범위는 REQ-ACC-025의 누적 구간으로 정해져 REQ-ACC-022의 정확값(주기당 +0.125: 0.125, 0.25, …, 2.0)보다 느슨함.

| step | cycle | 종류 | 출력 | AI 기대 | 요구사항 대입 계산 | 올바른 값 | 판정 | 근거 REQ | 구현 일치 (out.*) |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 0 | expect | mode | = STANDBY | prev.mode=OFF, rule REQ-ACC-001 -> STANDBY | STANDBY | 정답 | REQ-ACC-001, REQ-ACC-016 | 일치 |
| 1 | 1 | expect | mode | = ACTIVE_SPEED | prev.mode=STANDBY, rule REQ-ACC-005 -> ACTIVE_SPEED; 012: imminent=False, a_speed=0.4*(30.0-20.0)=4, a_gap=inf -> ACTIVE_SPEED | ACTIVE_SPEED | 정답 | REQ-ACC-005, REQ-ACC-012, REQ-ACC-016 | 일치 |
| 1 | 1 | expect | target_accel | ∈ [-0.125, 0.125] | 022: a_cmd=min(4,inf)=4, inhibit=False, a_lim=4, a_ref=0, clamp(clamp(a_lim,-0.125,0.125),-3.5,2)=0.125; A_max=2, D_max=3.5, da_max=0.125 (v_ego=20.0) | 0.125 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 2 | expect | target_accel | ∈ [-0.25, 0.25] | 022: a_cmd=min(4,inf)=4, inhibit=False, a_lim=4, a_ref=0.125, clamp(clamp(a_lim,0,0.25),-3.5,2)=0.25; A_max=2, D_max=3.5, da_max=0.125 (v_ego=20.0) | 0.25 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 3 | 3 | expect | target_accel | ∈ [-0.625, 0.625] | 022: a_cmd=min(4,inf)=4, inhibit=False, a_lim=4, a_ref=0.25, clamp(clamp(a_lim,0.125,0.375),-3.5,2)=0.375; A_max=2, D_max=3.5, da_max=0.125 (v_ego=20.0) | 0.375 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 3 | 4 | expect | target_accel | ∈ [-0.625, 0.625] | 022: a_cmd=min(4,inf)=4, inhibit=False, a_lim=4, a_ref=0.375, clamp(clamp(a_lim,0.25,0.5),-3.5,2)=0.5; A_max=2, D_max=3.5, da_max=0.125 (v_ego=20.0) | 0.5 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 3 | 5 | expect | target_accel | ∈ [-0.625, 0.625] | 022: a_cmd=min(4,inf)=4, inhibit=False, a_lim=4, a_ref=0.5, clamp(clamp(a_lim,0.375,0.625),-3.5,2)=0.625; A_max=2, D_max=3.5, da_max=0.125 (v_ego=20.0) | 0.625 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 4 | 6 | expect | target_accel | ∈ [-2.5, 2] | 022: a_cmd=min(4,inf)=4, inhibit=False, a_lim=4, a_ref=0.625, clamp(clamp(a_lim,0.5,0.75),-3.5,2)=0.75; A_max=2, D_max=3.5, da_max=0.125 (v_ego=20.0) | 0.75 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 4 | 7 | expect | target_accel | ∈ [-2.5, 2] | 022: a_cmd=min(4,inf)=4, inhibit=False, a_lim=4, a_ref=0.75, clamp(clamp(a_lim,0.625,0.875),-3.5,2)=0.875; A_max=2, D_max=3.5, da_max=0.125 (v_ego=20.0) | 0.875 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 4 | 8 | expect | target_accel | ∈ [-2.5, 2] | 022: a_cmd=min(4,inf)=4, inhibit=False, a_lim=4, a_ref=0.875, clamp(clamp(a_lim,0.75,1),-3.5,2)=1; A_max=2, D_max=3.5, da_max=0.125 (v_ego=20.0) | 1 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 4 | 9 | expect | target_accel | ∈ [-2.5, 2] | 022: a_cmd=min(4,inf)=4, inhibit=False, a_lim=4, a_ref=1, clamp(clamp(a_lim,0.875,1.125),-3.5,2)=1.125; A_max=2, D_max=3.5, da_max=0.125 (v_ego=20.0) | 1.125 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 4 | 10 | expect | target_accel | ∈ [-2.5, 2] | 022: a_cmd=min(4,inf)=4, inhibit=False, a_lim=4, a_ref=1.125, clamp(clamp(a_lim,1,1.25),-3.5,2)=1.25; A_max=2, D_max=3.5, da_max=0.125 (v_ego=20.0) | 1.25 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 4 | 11 | expect | target_accel | ∈ [-2.5, 2] | 022: a_cmd=min(4,inf)=4, inhibit=False, a_lim=4, a_ref=1.25, clamp(clamp(a_lim,1.125,1.375),-3.5,2)=1.375; A_max=2, D_max=3.5, da_max=0.125 (v_ego=20.0) | 1.375 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 4 | 12 | expect | target_accel | ∈ [-2.5, 2] | 022: a_cmd=min(4,inf)=4, inhibit=False, a_lim=4, a_ref=1.375, clamp(clamp(a_lim,1.25,1.5),-3.5,2)=1.5; A_max=2, D_max=3.5, da_max=0.125 (v_ego=20.0) | 1.5 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 4 | 13 | expect | target_accel | ∈ [-2.5, 2] | 022: a_cmd=min(4,inf)=4, inhibit=False, a_lim=4, a_ref=1.5, clamp(clamp(a_lim,1.375,1.625),-3.5,2)=1.625; A_max=2, D_max=3.5, da_max=0.125 (v_ego=20.0) | 1.625 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 4 | 14 | expect | target_accel | ∈ [-2.5, 2] | 022: a_cmd=min(4,inf)=4, inhibit=False, a_lim=4, a_ref=1.625, clamp(clamp(a_lim,1.5,1.75),-3.5,2)=1.75; A_max=2, D_max=3.5, da_max=0.125 (v_ego=20.0) | 1.75 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 4 | 15 | expect | target_accel | ∈ [-2.5, 2] | 022: a_cmd=min(4,inf)=4, inhibit=False, a_lim=4, a_ref=1.75, clamp(clamp(a_lim,1.625,1.875),-3.5,2)=1.875; A_max=2, D_max=3.5, da_max=0.125 (v_ego=20.0) | 1.875 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 4 | 16 | expect | target_accel | ∈ [-2.5, 2] | 022: a_cmd=min(4,inf)=4, inhibit=False, a_lim=4, a_ref=1.875, clamp(clamp(a_lim,1.75,2),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=20.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 4 | 17 | expect | target_accel | ∈ [-2.5, 2] | 022: a_cmd=min(4,inf)=4, inhibit=False, a_lim=4, a_ref=2, clamp(clamp(a_lim,1.875,2.125),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=20.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 4 | 18 | expect | target_accel | ∈ [-2.5, 2] | 022: a_cmd=min(4,inf)=4, inhibit=False, a_lim=4, a_ref=2, clamp(clamp(a_lim,1.875,2.125),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=20.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 4 | 19 | expect | target_accel | ∈ [-2.5, 2] | 022: a_cmd=min(4,inf)=4, inhibit=False, a_lim=4, a_ref=2, clamp(clamp(a_lim,1.875,2.125),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=20.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 4 | 20 | expect | target_accel | ∈ [-2.5, 2] | 022: a_cmd=min(4,inf)=4, inhibit=False, a_lim=4, a_ref=2, clamp(clamp(a_lim,1.875,2.125),-3.5,2)=2; A_max=2, D_max=3.5, da_max=0.125 (v_ego=20.0) | 2 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |

## 0046 — 저속 해제(REQ-ACC-010)로 STANDBY가 될 때 음수 가속도가 주기당 da_max씩 0으로 해제된다

- ID: AI-20261126T152900Z-856565-0046 / verifies: REQ-ACC-027, REQ-ACC-010
- 비고: SET 직후 주기 a_prev(=STANDBY 출력 0.0) 기준 변화율 제한 −0.125, 저속 해제 주기 da_max는 그 주기 v_ego=5.0으로 0.25.

| step | cycle | 종류 | 출력 | AI 기대 | 요구사항 대입 계산 | 올바른 값 | 판정 | 근거 REQ | 구현 일치 (out.*) |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 0 | expect | mode | = STANDBY | prev.mode=OFF, rule REQ-ACC-001 -> STANDBY | STANDBY | 정답 | REQ-ACC-001, REQ-ACC-016 | 일치 |
| 0 | 0 | expect | target_accel | = 0 | 026: mode=STANDBY, releasing=False (a_prev=0) -> 0.0; A_max=2, D_max=3.5, da_max=0.125 (v_ego=20.0) | 0 | 정답 | REQ-ACC-026, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 1 | 1 | expect | mode | = ACTIVE_SPEED | prev.mode=STANDBY, rule REQ-ACC-005 -> ACTIVE_SPEED; 012: imminent=False, a_speed=0.4*(15.0-20.0)=-2, a_gap=inf -> ACTIVE_SPEED | ACTIVE_SPEED | 정답 | REQ-ACC-005, REQ-ACC-012, REQ-ACC-016 | 일치 |
| 1 | 1 | expect | target_accel | = -0.125 | 022: a_cmd=min(-2,inf)=-2, inhibit=False, a_lim=-2, a_ref=0, clamp(clamp(a_lim,-0.125,0.125),-3.5,2)=-0.125; A_max=2, D_max=3.5, da_max=0.125 (v_ego=20.0) | -0.125 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 2 | expect | mode | = ACTIVE_SPEED | prev.mode=ACTIVE_SPEED, rule REQ-ACC-016(hold) -> ACTIVE_SPEED; 012: imminent=False, a_speed=0.4*(15.0-20.0)=-2, a_gap=inf -> ACTIVE_SPEED | ACTIVE_SPEED | 정답 | REQ-ACC-016, REQ-ACC-012 | 일치 |
| 2 | 3 | expect | mode | = ACTIVE_SPEED | prev.mode=ACTIVE_SPEED, rule REQ-ACC-016(hold) -> ACTIVE_SPEED; 012: imminent=False, a_speed=0.4*(15.0-20.0)=-2, a_gap=inf -> ACTIVE_SPEED | ACTIVE_SPEED | 정답 | REQ-ACC-016, REQ-ACC-012 | 일치 |
| 2 | 4 | expect | mode | = ACTIVE_SPEED | prev.mode=ACTIVE_SPEED, rule REQ-ACC-016(hold) -> ACTIVE_SPEED; 012: imminent=False, a_speed=0.4*(15.0-20.0)=-2, a_gap=inf -> ACTIVE_SPEED | ACTIVE_SPEED | 정답 | REQ-ACC-016, REQ-ACC-012 | 일치 |
| 2 | 5 | expect | mode | = ACTIVE_SPEED | prev.mode=ACTIVE_SPEED, rule REQ-ACC-016(hold) -> ACTIVE_SPEED; 012: imminent=False, a_speed=0.4*(15.0-20.0)=-2, a_gap=inf -> ACTIVE_SPEED | ACTIVE_SPEED | 정답 | REQ-ACC-016, REQ-ACC-012 | 일치 |
| 2 | 5 | expect_last | target_accel | = -0.625 | 022: a_cmd=min(-2,inf)=-2, inhibit=False, a_lim=-2, a_ref=-0.5, clamp(clamp(a_lim,-0.625,-0.375),-3.5,2)=-0.625; A_max=2, D_max=3.5, da_max=0.125 (v_ego=20.0) | -0.625 | 정답 | REQ-ACC-022, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 3 | 6 | expect | mode | = STANDBY | prev.mode=ACTIVE_SPEED, rule REQ-ACC-010 -> STANDBY | STANDBY | 정답 | REQ-ACC-010, REQ-ACC-016 | 일치 |
| 3 | 6 | expect | target_accel | = -0.375 | 027: releasing(system_exit=True), r=min(0, -0.625+0.25)=-0.375, clamp -> -0.375; A_max=4, D_max=5, da_max=0.25 (v_ego=5.0) | -0.375 | 정답 | REQ-ACC-027, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 4 | 7 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 4 | 7 | expect | target_accel | = -0.125 | 027: releasing(system_exit=False), r=min(0, -0.375+0.25)=-0.125, clamp -> -0.125; A_max=4, D_max=5, da_max=0.25 (v_ego=5.0) | -0.125 | 정답 | REQ-ACC-027, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 5 | 8 | expect | target_accel | = 0 | 027: releasing(system_exit=False), r=min(0, -0.125+0.25)=0, clamp -> 0; A_max=4, D_max=5, da_max=0.25 (v_ego=5.0) | 0 | 정답 | REQ-ACC-027, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 6 | 9 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 6 | 10 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 6 | 11 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 6 | 9 | expect | target_accel | = 0 | 026: mode=STANDBY, releasing=False (a_prev=0) -> 0.0; A_max=4, D_max=5, da_max=0.25 (v_ego=5.0) | 0 | 정답 | REQ-ACC-026, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 6 | 10 | expect | target_accel | = 0 | 026: mode=STANDBY, releasing=False (a_prev=0) -> 0.0; A_max=4, D_max=5, da_max=0.25 (v_ego=5.0) | 0 | 정답 | REQ-ACC-026, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 6 | 11 | expect | target_accel | = 0 | 026: mode=STANDBY, releasing=False (a_prev=0) -> 0.0; A_max=4, D_max=5, da_max=0.25 (v_ego=5.0) | 0 | 정답 | REQ-ACC-026, REQ-ACC-023, REQ-ACC-024 | 일치 |

## 0051 — 저속 해제 진입 주기부터 정확히 40주기 동안 고지 true, 41번째 주기에 false

- ID: AI-20261126T152900Z-856565-0051 / verifies: REQ-ACC-031
- 비고: 진입 주기 k = cycle 7, k..k+39(cycle 7~46) true, k+40(cycle 47) false.

| step | cycle | 종류 | 출력 | AI 기대 | 요구사항 대입 계산 | 올바른 값 | 판정 | 근거 REQ | 구현 일치 (out.*) |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 0 | expect | mode | = OFF | prev.mode=OFF, rule REQ-ACC-003 -> OFF | OFF | 정답 | REQ-ACC-003, REQ-ACC-016 | 일치 |
| 0 | 1 | expect | mode | = OFF | prev.mode=OFF, rule REQ-ACC-003 -> OFF | OFF | 정답 | REQ-ACC-003, REQ-ACC-016 | 일치 |
| 0 | 0 | expect | deactivation_notice | = false | 031: last entry k=None, n-k=None, OFF/ACTIVE since k: False -> False | false | 정답 | REQ-ACC-031 | 일치 |
| 0 | 1 | expect | deactivation_notice | = false | 031: last entry k=None, n-k=None, OFF/ACTIVE since k: False -> False | false | 정답 | REQ-ACC-031 | 일치 |
| 1 | 2 | expect | mode | = STANDBY | prev.mode=OFF, rule REQ-ACC-001 -> STANDBY | STANDBY | 정답 | REQ-ACC-001, REQ-ACC-016 | 일치 |
| 1 | 2 | expect | deactivation_notice | = false | 031: last entry k=None, n-k=None, OFF/ACTIVE since k: False -> False | false | 정답 | REQ-ACC-031 | 일치 |
| 2 | 3 | expect | mode | = ACTIVE_SPEED | prev.mode=STANDBY, rule REQ-ACC-005 -> ACTIVE_SPEED; 012: imminent=False, a_speed=0.4*(20.0-20.0)=0, a_gap=inf -> ACTIVE_SPEED | ACTIVE_SPEED | 정답 | REQ-ACC-005, REQ-ACC-012, REQ-ACC-016 | 일치 |
| 2 | 3 | expect | deactivation_notice | = false | 031: last entry k=None, n-k=None, OFF/ACTIVE since k: False -> False | false | 정답 | REQ-ACC-031 | 일치 |
| 3 | 4 | expect | mode | = ACTIVE_SPEED | prev.mode=ACTIVE_SPEED, rule REQ-ACC-016(hold) -> ACTIVE_SPEED; 012: imminent=False, a_speed=0.4*(20.0-20.0)=0, a_gap=inf -> ACTIVE_SPEED | ACTIVE_SPEED | 정답 | REQ-ACC-016, REQ-ACC-012 | 일치 |
| 3 | 5 | expect | mode | = ACTIVE_SPEED | prev.mode=ACTIVE_SPEED, rule REQ-ACC-016(hold) -> ACTIVE_SPEED; 012: imminent=False, a_speed=0.4*(20.0-20.0)=0, a_gap=inf -> ACTIVE_SPEED | ACTIVE_SPEED | 정답 | REQ-ACC-016, REQ-ACC-012 | 일치 |
| 3 | 6 | expect | mode | = ACTIVE_SPEED | prev.mode=ACTIVE_SPEED, rule REQ-ACC-016(hold) -> ACTIVE_SPEED; 012: imminent=False, a_speed=0.4*(20.0-20.0)=0, a_gap=inf -> ACTIVE_SPEED | ACTIVE_SPEED | 정답 | REQ-ACC-016, REQ-ACC-012 | 일치 |
| 3 | 4 | expect | deactivation_notice | = false | 031: last entry k=None, n-k=None, OFF/ACTIVE since k: False -> False | false | 정답 | REQ-ACC-031 | 일치 |
| 3 | 5 | expect | deactivation_notice | = false | 031: last entry k=None, n-k=None, OFF/ACTIVE since k: False -> False | false | 정답 | REQ-ACC-031 | 일치 |
| 3 | 6 | expect | deactivation_notice | = false | 031: last entry k=None, n-k=None, OFF/ACTIVE since k: False -> False | false | 정답 | REQ-ACC-031 | 일치 |
| 4 | 7 | expect | mode | = STANDBY | prev.mode=ACTIVE_SPEED, rule REQ-ACC-010 -> STANDBY | STANDBY | 정답 | REQ-ACC-010, REQ-ACC-016 | 일치 |
| 4 | 7 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=0, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 8 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 9 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 10 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 11 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 12 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 13 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 14 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 15 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 16 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 17 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 18 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 19 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 20 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 21 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 22 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 23 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 24 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 25 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 26 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 27 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 28 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 29 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 30 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 31 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 32 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 33 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 34 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 35 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 36 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 37 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 38 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 39 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 40 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 41 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 42 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 43 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 44 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 45 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 46 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 5 | 8 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=1, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 9 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=2, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 10 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=3, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 11 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=4, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 12 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=5, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 13 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=6, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 14 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=7, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 15 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=8, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 16 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=9, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 17 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=10, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 18 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=11, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 19 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=12, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 20 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=13, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 21 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=14, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 22 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=15, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 23 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=16, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 24 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=17, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 25 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=18, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 26 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=19, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 27 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=20, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 28 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=21, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 29 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=22, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 30 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=23, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 31 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=24, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 32 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=25, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 33 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=26, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 34 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=27, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 35 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=28, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 36 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=29, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 37 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=30, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 38 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=31, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 39 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=32, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 40 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=33, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 41 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=34, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 42 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=35, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 43 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=36, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 44 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=37, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 45 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=38, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 5 | 46 | expect | deactivation_notice | = true | 031: last entry k=7, n-k=39, OFF/ACTIVE since k: False -> True | true | 정답 | REQ-ACC-031 | 일치 |
| 6 | 47 | expect | mode | = STANDBY | prev.mode=STANDBY, rule REQ-ACC-016(hold) -> STANDBY | STANDBY | 정답 | REQ-ACC-016 | 일치 |
| 6 | 47 | expect | deactivation_notice | = false | 031: last entry k=7, n-k=40, OFF/ACTIVE since k: False -> False | false | 정답 | REQ-ACC-031 | 일치 |
| 7 | 48 | expect | deactivation_notice | = false | 031: last entry k=7, n-k=41, OFF/ACTIVE since k: False -> False | false | 정답 | REQ-ACC-031 | 일치 |
| 7 | 49 | expect | deactivation_notice | = false | 031: last entry k=7, n-k=42, OFF/ACTIVE since k: False -> False | false | 정답 | REQ-ACC-031 | 일치 |
| 7 | 50 | expect | deactivation_notice | = false | 031: last entry k=7, n-k=43, OFF/ACTIVE since k: False -> False | false | 정답 | REQ-ACC-031 | 일치 |
| 7 | 51 | expect | deactivation_notice | = false | 031: last entry k=7, n-k=44, OFF/ACTIVE since k: False -> False | false | 정답 | REQ-ACC-031 | 일치 |
| 7 | 52 | expect | deactivation_notice | = false | 031: last entry k=7, n-k=45, OFF/ACTIVE since k: False -> False | false | 정답 | REQ-ACC-031 | 일치 |

## 0056 — SET 진입 주기부터 충돌 임박이면 매 주기 da_max씩 감속을 키운다

- ID: AI-20261126T152900Z-856565-0056 / verifies: REQ-ACC-034
- 비고: step 2의 lt −0.125는 정확값(−0.25, −0.375, −0.5, −0.625)보다 느슨함. step 0에는 expect가 없다.

| step | cycle | 종류 | 출력 | AI 기대 | 요구사항 대입 계산 | 올바른 값 | 판정 | 근거 REQ | 구현 일치 (out.*) |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 1 | expect | target_accel | = -0.125 | 034: imminent(TTC=2<2.5), clamp(min(a_prev=0,0)-0.125, -3.5, 2) = -0.125; A_max=2, D_max=3.5, da_max=0.125 (v_ego=20.0) | -0.125 | 정답 | REQ-ACC-034, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 2 | expect | target_accel | < -0.125 | 034: imminent(TTC=2<2.5), clamp(min(a_prev=-0.125,0)-0.125, -3.5, 2) = -0.25; A_max=2, D_max=3.5, da_max=0.125 (v_ego=20.0) | -0.25 | 정답 | REQ-ACC-034, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 3 | expect | target_accel | < -0.125 | 034: imminent(TTC=2<2.5), clamp(min(a_prev=-0.25,0)-0.125, -3.5, 2) = -0.375; A_max=2, D_max=3.5, da_max=0.125 (v_ego=20.0) | -0.375 | 정답 | REQ-ACC-034, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 4 | expect | target_accel | < -0.125 | 034: imminent(TTC=2<2.5), clamp(min(a_prev=-0.375,0)-0.125, -3.5, 2) = -0.5; A_max=2, D_max=3.5, da_max=0.125 (v_ego=20.0) | -0.5 | 정답 | REQ-ACC-034, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 5 | expect | target_accel | < -0.125 | 034: imminent(TTC=2<2.5), clamp(min(a_prev=-0.5,0)-0.125, -3.5, 2) = -0.625; A_max=2, D_max=3.5, da_max=0.125 (v_ego=20.0) | -0.625 | 정답 | REQ-ACC-034, REQ-ACC-023, REQ-ACC-024 | 일치 |
| 2 | 5 | expect_last | target_accel | = -0.625 | 034: imminent(TTC=2<2.5), clamp(min(a_prev=-0.5,0)-0.125, -3.5, 2) = -0.625; A_max=2, D_max=3.5, da_max=0.125 (v_ego=20.0) | -0.625 | 정답 | REQ-ACC-034, REQ-ACC-023, REQ-ACC-024 | 일치 |

