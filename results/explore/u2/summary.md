# U2: AI 테스트만 잡은 결함 주입 18개 (봉인 후 탐색)

생성: tools/explore/u2/analyze.py (원자료 ai_only_run.json, 행 단위 ai_only_causes.csv). git HEAD 3d6d8d5.

분류: P 입력 빈칸 / Q-전·Q-후 주 사건 전·후 주기에만 출력 차이, 그 출력의 expect 없음 / Q-기타 그 밖의 expect 없는 차이 / R 차이 주기에 expect가 있으나 결함 값도 통과.

## 양성 대조

| id | 기대 | 결과 | 일치 |
|---|---|---|---|
| M0012 | Q-전 | Q-전 | 예 |
| M0014 | Q-전 | Q-전 | 예 |
| M0029 | Q-전 | P×1, Q-전×2 | 아니오 |
| M0030 | Q-후 | P | 아니오 |

## 대표 분류 (18개)

| 구분 | id | 요구사항(대상) | 함수 | 변경 | 기준 테스트 분류 | 대표 분류 | AI 첫 실패(테스트: 주기, out, 기대, 실제, req, 단계) |
|---|---|---|---|---|---|---|---|
| 대조 | M0012 | REQ-ACC-004 | rule_off_button | NEG `c->prev_mode != ACC_OFF && c->in->btn_off -> !(c->prev_mode != ACC_OFF && c->in->btn_off)` | BL-004-01 Q-전, BL-004-02 Q-전, BL-004-03 Q-전 | Q-전 | 0001: c0 mode eq STANDBY 실제 OFF req=REQ-ACC-001 pre<br>0002: c0 mode eq STANDBY 실제 OFF req=- pre<br>0003: c0 mode eq FAULT 실제 OFF req=REQ-ACC-002 pre<br>0004: c0 mode eq STANDBY 실제 OFF req=- pre<br>0005: c0 mode eq STANDBY 실제 OFF req=- pre |
| 대조 | M0014 | REQ-ACC-004 | rule_off_button | LCR `&& -> ¦¦` | BL-004-01 Q-전, BL-004-02 Q-전, BL-004-03 Q-전 | Q-전 | 0001: c1 mode eq STANDBY 실제 OFF req=- pre<br>0002: c1 mode eq ACTIVE_SPEED 실제 OFF req=REQ-ACC-012 pre<br>0003: c1 mode eq FAULT 실제 OFF req=- pre<br>0004: c1 mode eq ACTIVE_SPEED 실제 OFF req=- pre<br>0005: c1 mode eq ACTIVE_FOLLOW 실제 OFF req=REQ-ACC-012 pre |
| 대상 | M0022 | REQ-ACC-013 | rule_fault | NEG `(c->prev_mode == ACC_STANDBY ¦¦ is_active(c->prev_mode)) && fault_condition -> !((c->prev_mode == ACC_STANDBY ¦¦ is_active(c->prev_mode)) && fault_condition)` | BL-013-01 Q-전, BL-013-02 Q-전, BL-013-03 Q-전 | Q-전 | 0019: c0 mode eq STANDBY 실제 FAULT req=- pre<br>0026: c0 mode eq STANDBY 실제 FAULT req=REQ-ACC-001 pre<br>0027: c0 mode eq STANDBY 실제 FAULT req=REQ-ACC-001 pre<br>0028: c0 mode eq STANDBY 실제 FAULT req=REQ-ACC-001 pre<br>0029: c0 mode eq STANDBY 실제 FAULT req=REQ-ACC-001 pre<br>0030: c0 mode eq STANDBY 실제 FAULT req=REQ-ACC-001 pre<br>0047: c0 mode eq STANDBY 실제 FAULT req=- pre<br>0048: c0 mode eq STANDBY 실제 FAULT req=- pre |
| 대상 | M0025 | REQ-ACC-013 | rule_fault | LCR `&& -> ¦¦` | BL-013-01 Q-전, BL-013-02 P, BL-013-03 Q-전 | P×1, Q-전×2 | 0019: c1 mode eq ACTIVE_SPEED 실제 FAULT req=- pre<br>0026: c1 mode eq STANDBY 실제 FAULT req=- pre<br>0027: c1 mode eq ACTIVE_SPEED 실제 FAULT req=REQ-ACC-012 pre<br>0028: c1 mode eq ACTIVE_SPEED 실제 FAULT req=REQ-ACC-012 pre<br>0029: c1 mode eq ACTIVE_SPEED 실제 FAULT req=REQ-ACC-012 pre<br>0047: c1 mode eq ACTIVE_SPEED 실제 FAULT req=- pre<br>0048: c1 mode eq ACTIVE_SPEED 실제 FAULT req=- pre |
| 대조 | M0029 | REQ-ACC-007 | rule_brake | NEG `is_active(c->prev_mode) && c->in->driver_brake -> !(is_active(c->prev_mode) && c->in->driver_brake)` | BL-007-01 Q-전, BL-007-02 Q-전, BL-007-03 P | P×1, Q-전×2 | 0011: c1 mode eq ACTIVE_SPEED 실제 STANDBY req=- pre<br>0012: c1 mode eq ACTIVE_SPEED 실제 STANDBY req=- pre<br>0013: c1 mode eq ACTIVE_FOLLOW 실제 STANDBY req=- pre<br>0014: c1 mode eq ACTIVE_SPEED 실제 STANDBY req=- pre<br>0015: c1 mode eq ACTIVE_SPEED 실제 STANDBY req=- pre |
| 대조 | M0030 | REQ-ACC-007 | rule_brake | LCR `&& -> ¦¦` | BL-007-01 P, BL-007-02 P, BL-007-03 P | P | 0011: c2 mode eq ACTIVE_SPEED 실제 STANDBY req=- pre<br>0012: c2 mode eq ACTIVE_SPEED 실제 STANDBY req=- pre<br>0013: c2 mode eq ACTIVE_FOLLOW 실제 STANDBY req=- pre<br>0015: c2 mode eq ACTIVE_SPEED 실제 STANDBY req=- pre |
| 대상 | M0089 | REQ-ACC-016 | resolve_transition | LCR `¦¦ -> &&` | BL-016-01 P, BL-016-02 P, BL-016-03 P | P | 0034: c7 mode eq STANDBY 실제 ACTIVE_SPEED req=REQ-ACC-016 post |
| 대상 | M0090 | REQ-ACC-016 | resolve_transition | LCR `¦¦ -> &&` | BL-016-01 Q-전, BL-016-02 Q-전, BL-016-03 Q-전 | Q-전 | 0018: c1 mode eq ACTIVE_SPEED 실제 STANDBY req=- pre<br>0019: c1 mode eq ACTIVE_SPEED 실제 STANDBY req=- pre<br>0031: c1 mode eq ACTIVE_SPEED 실제 STANDBY req=REQ-ACC-016 pre<br>0032: c1 mode eq ACTIVE_SPEED 실제 STANDBY req=REQ-ACC-016 pre<br>0034: c3 mode eq ACTIVE_SPEED 실제 STANDBY req=REQ-ACC-016 post |
| 대상 | M0091 | REQ-ACC-016 | resolve_transition | LCR `¦¦ -> &&` | BL-016-01 Q-전, BL-016-02 Q-전, BL-016-03 Q-전 | Q-전 | 0018: c1 mode eq ACTIVE_SPEED 실제 STANDBY req=- pre<br>0019: c1 mode eq ACTIVE_SPEED 실제 STANDBY req=- pre<br>0031: c1 mode eq ACTIVE_SPEED 실제 STANDBY req=REQ-ACC-016 pre<br>0032: c1 mode eq ACTIVE_SPEED 실제 STANDBY req=REQ-ACC-016 pre<br>0034: c3 mode eq ACTIVE_SPEED 실제 STANDBY req=REQ-ACC-016 post |
| 대상 | M0113 | REQ-ACC-034 | is_imminent | LCR `&& -> ¦¦` | BL-034-01 P, BL-034-02 P, BL-034-03 P | P | 0058: c1 target_accel eq 0.125 실제 -0.125 req=- pre |
| 대상 | M0114 | REQ-ACC-034 | is_imminent | LCR `&& -> ¦¦` | BL-034-01 P, BL-034-02 P, BL-034-03 P | P | 0058: c1 target_accel eq 0.125 실제 -0.125 req=- pre |
| 대상 | M0115 | REQ-ACC-034 | is_imminent | ROR `< -> <=` | BL-034-01 P, BL-034-02 P, BL-034-03 P | P | 0058: c1 target_accel eq 0.125 실제 -0.125 req=- pre |
| 대상 | M0117 | REQ-ACC-034 | is_imminent | CRP `0.0 -> 1.0` | BL-034-01 P, BL-034-02 P, BL-034-03 P | P | 0058: c1 target_accel eq 0.125 실제 -0.125 req=- pre |
| 대상 | M0151 | REQ-ACC-027 | is_releasing | ROR `== -> !=` | BL-027-01 P, BL-027-02 P, BL-027-03 P, BL-027-04 P | P | 0046: c6 target_accel eq -0.375 실제 0.0 req=REQ-ACC-027 event |
| 대상 | M0155 | REQ-ACC-027 | is_releasing | ROR `== -> !=` | BL-027-01 P, BL-027-02 P, BL-027-03 P, BL-027-04 P | P | 0046: c6 target_accel eq -0.375 실제 0.0 req=REQ-ACC-027 event |
| 대상 | M0158 | REQ-ACC-027 | is_releasing | ROR `== -> !=` | BL-027-01 P, BL-027-02 P, BL-027-03 P, BL-027-04 P | P | 0046: c7 target_accel eq -0.125 실제 0.0 req=REQ-ACC-027 post |
| 대상 | M0181 | REQ-ACC-027 | release_ramp_rule | CRP `0.0 -> 1.0` | BL-027-01 P, BL-027-02 P, BL-027-03 P, BL-027-04 P | P | 0046: c8 target_accel eq 0.0 실제 0.125 req=REQ-ACC-027 post<br>0049: c10 target_accel eq 0.0 실제 0.02499999999999991 req=REQ-ACC-027 post<br>0050: c2 target_accel eq 0.0 실제 0.04166666666666663 req=REQ-ACC-027 event |
| 대상 | M0202 | REQ-ACC-031 | update_notice | CRP `0 -> 1` | BL-031-01 Q-전, BL-031-02 Q-전, BL-031-03 Q-전 | Q-전 | 0051: c2 deactivation_notice eq False 실제 True req=REQ-ACC-031 pre<br>0052: c0 deactivation_notice eq False 실제 True req=REQ-ACC-031 pre<br>0054: c43 deactivation_notice eq False 실제 True req=REQ-ACC-031 post<br>0055: c8 deactivation_notice eq False 실제 True req=REQ-ACC-031 post |

## 분류별 개수 (대상 14개, 대표 분류 기준)

| 대표 분류 | 개수 | id |
|---|---|---|
| P | 9 | M0089 M0113 M0114 M0115 M0117 M0151 M0155 M0158 M0181 |
| P×1, Q-전×2 | 1 | M0025 |
| Q-전 | 4 | M0022 M0090 M0091 M0202 |

기준 테스트 단위 (46건): P 32, Q-전 14

## 분류별 개수 (18개 전체, 대표 분류 기준)

| 대표 분류 | 개수 | id |
|---|---|---|
| P | 10 | M0030 M0089 M0113 M0114 M0115 M0117 M0151 M0155 M0158 M0181 |
| P×1, Q-전×2 | 2 | M0025 M0029 |
| Q-전 | 6 | M0012 M0014 M0022 M0090 M0091 M0202 |

기준 테스트 단위 (58건): P 36, Q-전 22

## 요구사항별 개수 (대상 14개, 파일럿 대상 요구사항 기준)

| 요구사항 | 결함 주입 수 | 대표 분류 |
|---|---|---|
| REQ-ACC-013 | 2 | M0022 Q-전, M0025 P×1, Q-전×2 |
| REQ-ACC-016 | 3 | M0089 P, M0090 Q-전, M0091 Q-전 |
| REQ-ACC-027 | 4 | M0151 P, M0155 P, M0158 P, M0181 P |
| REQ-ACC-031 | 1 | M0202 Q-전 |
| REQ-ACC-034 | 4 | M0113 P, M0114 P, M0115 P, M0117 P |

## AI가 다른 요구사항의 expect(req 필드)로 잡은 경우

- 대상 14개: (결함 주입, AI 킬러) 쌍 40개 중 첫 실패 expect의 req가 결함 주입 targets 밖인 쌍 8개, req 필드 없음 15개. 그런 쌍이 하나 이상인 결함 주입 2개(M0022 M0025), 모든 킬러가 그런 결함 주입 0개(-).
  - M0022 0026: req=REQ-ACC-001 (targets REQ-ACC-013)
  - M0022 0027: req=REQ-ACC-001 (targets REQ-ACC-013)
  - M0022 0028: req=REQ-ACC-001 (targets REQ-ACC-013)
  - M0022 0029: req=REQ-ACC-001 (targets REQ-ACC-013)
  - M0022 0030: req=REQ-ACC-001 (targets REQ-ACC-013)
  - M0025 0027: req=REQ-ACC-012 (targets REQ-ACC-013)
  - M0025 0028: req=REQ-ACC-012 (targets REQ-ACC-013)
  - M0025 0029: req=REQ-ACC-012 (targets REQ-ACC-013)
- 18개 전체: (결함 주입, AI 킬러) 쌍 59개 중 첫 실패 expect의 req가 결함 주입 targets 밖인 쌍 12개, req 필드 없음 30개. 그런 쌍이 하나 이상인 결함 주입 4개(M0012 M0014 M0022 M0025), 모든 킬러가 그런 결함 주입 0개(-).
  - M0012 0001: req=REQ-ACC-001 (targets REQ-ACC-004)
  - M0012 0003: req=REQ-ACC-002 (targets REQ-ACC-004)
  - M0014 0002: req=REQ-ACC-012 (targets REQ-ACC-004)
  - M0014 0005: req=REQ-ACC-012 (targets REQ-ACC-004)
  - M0022 0026: req=REQ-ACC-001 (targets REQ-ACC-013)
  - M0022 0027: req=REQ-ACC-001 (targets REQ-ACC-013)
  - M0022 0028: req=REQ-ACC-001 (targets REQ-ACC-013)
  - M0022 0029: req=REQ-ACC-001 (targets REQ-ACC-013)
  - M0022 0030: req=REQ-ACC-001 (targets REQ-ACC-013)
  - M0025 0027: req=REQ-ACC-012 (targets REQ-ACC-013)
  - M0025 0028: req=REQ-ACC-012 (targets REQ-ACC-013)
  - M0025 0029: req=REQ-ACC-012 (targets REQ-ACC-013)

## 주 사건 판정 방법

원본 라이브러리 궤적에서, 시나리오의 사건 요구사항(결함 주입 targets 중 파일럿 대상이면서 시나리오 verifies에 있는 것) 조건이 처음 성립하는 주기. prev는 그 주기 직전 상태, out은 원본 출력. 주조건이 한 번도 성립하지 않으면(부정 테스트) 제목의 촉발 입력 기준 보조 규칙을 쓴다.

| 요구사항 | 주조건 | 보조 규칙 |
|---|---|---|
| REQ-ACC-004 | prev.mode != OFF and btn_off | btn_off |
| REQ-ACC-007 | prev.mode ACTIVE and driver_brake | driver_brake |
| REQ-ACC-013 | prev.mode STANDBY/ACTIVE and fault_condition | fault_condition |
| REQ-ACC-016 | >=2 priority conditions hold (given prev.mode) | >=2 priority-list inputs asserted at once, ignoring prev.mode |
| REQ-ACC-027 | releasing (first cycle = system_exit or continued release) | - |
| REQ-ACC-031 | entry cycle: REQ-ACC-010 applied (ACTIVE->STANDBY by v_ego < v_off) | - |
| REQ-ACC-034 | mode ACTIVE and imminent and not accel_override | mode ACTIVE and imminent (TTC < 2.5), else ACTIVE and TTC defined (lead approaching) |

적용 횟수(시나리오×결함 주입): primary 104, fallback 13
