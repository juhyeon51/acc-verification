# 요구사항 v0.3 반영 대조표 (A3 확인용)

> 상태: `draft(ai)` — 코치 AI 작성 (A2, 2026-11-26). A3에서 학생이 확인한다.
> 결정 005(범위 조정)에 따라 A3에서는 2절의 ③·⑤만 판단하고, 나머지는 코치 안을 채택한다. 1절은 훑어보기로 충분하다.
> 대상: requirements/requirements.yaml v0.3, docs/iso15622-fault-mapping.md
> 기준: docs/review-log.md "학생 판정" 29건, docs/decisions.md 결정 002 보강 절

확인 열은 A3에서 학생이 채운다: ✅ 반영 확인 / ✏️ 수정 필요 / ❓ 질문

## 1. 검토 지적별 반영 위치

| 번호 | 판정 | v0.3 반영 위치 | 반영 내용 | 확인 |
|---|---|---|---|---|
| R-001 | 채택 | `terms.plausible` (2)(3)(4), REQ-014 | c·dv는 `lead_detected ∧ range_valid`일 때만 NaN·범위 검사. `self_test_ok`와 `fault_condition`이 같은 `plausible`을 공유 | |
| R-002 | 채택 | `limits.A_max/D_max/J_max`, `limits.interpretation`, `terms.v_ego_valid` | v_ego 무효 시 A_max 2.0, D_max 5.0, J_max 2.5 상수 | |
| R-003 | 채택 | REQ-027 식 `clamp(r, −D_max, A_max)`, `output_pipeline`, REQ-023·024 | 절대 한계가 모든 경로의 마지막 단계. 자체 점검 D1: −4.70 → −3.5 | |
| R-004 | 채택(수정 추가) | REQ-034 식, REQ-012(모드 이동) | `a_k = clamp(min(a_prev, 0) − da_max, −D_max, A_max)`. 자체 점검 D2: a_prev 3.0 → −0.125 | |
| R-005 | 채택 | REQ-005 조건 `a_prev ≥ 0`, REQ-006 조건 `a_prev < 0`, 전이표 STANDBY 행 | 점진 해제 중 SET 무시. STANDBY에서 `a_prev < 0`은 해제 중이라는 뜻(`releasing` 정의) | |
| R-006 | 기각 | REQ-005·006·011 `iso15622` | "v_low 이하" 주석 유지. 본문 경계는 C-4로 수정 | |
| R-007 | 채택 | REQ-011·020(즉시 ≤ 0), `terms.accel_inhibit`, `terms.a_ref`, REQ-022·025, converge 삭제 | D-24 해석. 자체 점검: a_prev 1.0, 거리 무효 → 0.0 (v0.2는 +0.875) | |
| R-008 | 채택 | `meta.timing` (1)~(4), 전이 요구사항 전부 `prev.mode`, 출력 요구사항은 `mode` | REQ-029는 전이 후 mode 기준이라 제동 고장 첫 주기부터 0.0 | |
| R-009 | 채택 | REQ-009(출력 요구사항으로 축소), REQ-007("오버라이드가 함께 true여도 같다"), `priority` 끝 문장, 전이표 ACTIVE 행 | 오버라이드는 출력 수정자. 브레이크와 동시 입력이면 STANDBY | |
| R-010 | 채택 | `definitions.state_transitions`(정보성, 칸마다 REQ ID), REQ-003(ON+OFF), REQ-006·013(v_set NaN, 범위 밖), REQ-016(기본 유지) | 4개 행(ACTIVE는 두 세부 모드를 한 행으로), 우선순위 순서의 칸, "그 밖" 칸 | |
| R-011 | 채택 | `definitions.initial_state`, REQ-017("prev.mode = OFF이면 GAP 무시"), `terms.d_des`, `meta.timing` (4) | 초기 time_gap 1.5. GAP 주기의 d_des는 변경 후 값 | |
| R-012 | 채택 | REQ-001·002·003·004·007·008(mode만), REQ-026(0 출력 담당), 030~033(표시 담당), REQ-019(a_gap의 0.0 이동), REQ-011(저속 제한 이동), REQ-012(034의 모드 이동), REQ-035 신설 | 아래 2절 "코치가 정한 것" ①②도 참고 | |
| R-013 | 채택 | `meta.inputs_field`, 모든 요구사항의 `inputs` | prev.*, 정의된 용어, `all` 정의 | |
| R-014 | 채택 | REQ-018·019 `source` 주석, C절 머리 주석 | 중간값을 출력에 추가하지 않음. 비포화 시나리오 test는 B3 기준 테스트에서 작성 | |
| R-015 | 채택 | REQ-023·024 `verification: [test, analysis]`, DC-03 "절대 한계는 마지막 함수 하나에 태그" | | |
| R-016 | 채택 | REQ-025 전체 재작성 | 허용 구간 I. 예외는 009만. 구현 플래그 없이 입력과 a_prev만으로 판정 | |
| R-017 | 채택 | REQ-031 | 가장 최근 진입 주기 k, `n − k < 40`, k+1~n에 OFF·ACTIVE가 있으면 종료, FAULT에서는 계속 셈 | |
| R-018 | 부분 채택 | REQ-010 `iso15622`·`source`, `terms.v_off` | "5 m/s 이하에서 자동 비활성화 금지 → 제약 v_off > 5", 5.56은 선택값 | |
| R-019 | 채택(문서화) | REQ-023·024·025 `iso15622`("명령 순간값으로 파생")와 `verification`, out_of_scope 7절 | 분석 본문은 결정 002 D-10·D-22 보강에 있음 | |
| R-020 | 부분 채택 | REQ-012·021 `iso15622`("이 식은 그 설계 구현") | 요구사항 문구 유지. 차량 수준 행위 검증은 범위 밖, 위협 요인으로 기록 (결정 005) | |
| R-021 | 채택 | docs/iso15622-fault-mapping.md, REQ-004·013·027·028·029 인용 "6.6 표 2 n행", out_of_scope 4행 | 1행 제동 유지 권고와의 차이 표시 | |
| R-022 | 채택 | out_of_scope "6.3.2 활성 상태·설정 속도 표시" | 새 출력 없음 | |
| R-023 | 채택 | 001·003·017·018·019·032 `type: safety`, `meta.type_field` | 결과적으로 36개 모두 safety | |
| R-024 | 채택 | `meta.hazard_analysis`, `meta.safety_goal_asil` | 자동 검사(contracts)는 A3. 자체 점검으로 36개 상속 일치 확인 | |
| R-025 | 채택 | `terms.ttc_th`, `terms.notice_cycles`, `c_min`, `control_law`의 [예시] 표시, REQ-034 `source`(D-19 근거) | [예시] 학습용 값으로 동결 (결정 005) | |
| C-1 | 채택 | `terms.plausible` (3)(4), `terms.self_test_ok` | 자가 테스트에서 v_set 제외 | |
| C-2 | 채택 | REQ-036 신설 | SG-04, design, test + analysis | |
| C-3 | 보류 → (a) 조치 없음 | REQ-012·032 `source` 주석 | 결정 005. 가속도는 연속이고 출력은 결정적이라 실험에 영향 없음. 문구 변경 없음 | |
| C-4 | 채택 | `terms.v_low`, REQ-005(`v_ego > v_low`), REQ-006·011(`v_ego ≤ v_low`), `accel_inhibit` | | |

결정 004 → DC-03 구체화. 브리프 6절의 NaN 범위 검사 주의(B2) → DC-05 신설.

## 2. 코치가 정한 것 (로그에 직접 근거가 없음 — A3에서 판단할 것)

| # | 위치 | 내용 | 이유 | 대안 |
|---|---|---|---|---|
| ① | REQ-016 | "어떤 전환 조건도 성립하지 않으면 prev.mode 유지"를 016에 추가. 새 ID를 만들지 않음 | R-010이 기본 자기 전이를 요구함. A1에서 정한 신규 ID는 035·036뿐이라 ID를 더 늘리지 않음. 우선순위와 함께 "전이 조합 규칙"이라는 같은 성격 | 기본 유지를 별도 ID(037)로 분리 |
| ② | REQ-026 | "OFF·STANDBY·FAULT이고 releasing이 아니면 0.0"으로 씀 | R-012의 "OFF이면 항상 0"을 포함한다(OFF는 releasing이 될 수 없음). STANDBY·FAULT에서 해제 중이 아닐 때의 0도 담당해야 해서 한 문장으로 묶음. "≤ 0"은 027 식에서 나옴 | OFF 전용 요구사항과 STANDBY·FAULT 요구사항으로 분리 |
| ③ | REQ-005·006 | STANDBY에서 SET과 CANCEL이 같은 주기에 들어오면 SET 무시 | 우선순위 "CANCEL > SET"을 보수적으로 읽음. CANCEL은 STANDBY에서 전환 조건이 아니라서 문면상으로는 SET이 적용될 수도 있었음 | SET 수락(CANCEL은 ACTIVE에서만 의미) |
| ④ | REQ-017 | GAP은 prev.mode로 판정하므로, 같은 주기에 OFF·FAULT로 바뀌어도 time_gap이 바뀜 | 시점 원칙(R-008)을 그대로 적용. 다음 ON에서 1.5로 초기화되므로 무해 | 전이 후 mode가 STANDBY·ACTIVE일 때만 변경 |
| ⑤ | `terms.plausible` (3) | "ACTIVE 중 v_set 검사"는 prev.mode가 ACTIVE일 때. 범위 밖 수치는 FAULT | A1 R-001 "v_set은 SET 주기와 ACTIVE에서만". SET 주기만 범위 밖 수치를 "무시"로 정했고 ACTIVE는 정하지 않았음 | ACTIVE 중 범위 밖 v_set도 무시(직전 유효 값 사용) — 상태가 늘어남 |
| ⑥ | `terms.plausible` (4) | SET 주기에 v_set이 NaN이면 점진 해제 중에도 FAULT | 고장 조건이 SET보다 우선(016) | 해제 중이면 SET 자체를 보지 않음 |
| ⑦ | `terms.releasing` | 플래그 대신 관찰 가능한 조건으로 정의, DC-04에서 해제 플래그를 선택으로 | A2 Q2 학생 승인 | — |
| ⑧ | verification | 023·024·025·026·030·032·033·036은 test + analysis, 나머지 test, DC는 review | 브리프 7절 규칙("모든 주기" 형태 → analysis 추가)을 문장 형태로 적용 | 030·032·033은 test만(판정이 자명) |
| ⑨ | REQ-012 | "accel_override는 세부 모드 선택에 영향을 주지 않는다" 추가 | R-009(오버라이드는 출력 수정자). 오버라이드 중에도 선행차 추종 표시는 사실이므로 | 오버라이드 중 ACTIVE_SPEED 고정 |
| ⑩ | REQ-018·019·021 | "mode가 ACTIVE이면 ~를 012·021·022의 입력으로 사용해야 한다"로 씀 | 중간값이 외부 출력이 아니므로(R-014), 계산 의무를 "어디에 쓰이는가"로 관찰 가능하게 연결 | v0.2 문장("계산해야 한다") 유지 |

## 3. 자체 점검 결과 (코치 수행, 참고용)

코치가 v0.3을 읽고 만든 Python 모델로 확인했다. **같은 사람(AI)이 쓴 명세와 모델이므로 무모순의 근거일 뿐 검증이 아니다.**

- contracts 적재: `contracts.Requirement`로 36개 모두 생성됨. ASIL 상속 불일치 0, ID 결번 0, 전이표의 REQ 참조는 모두 존재
- 무작위 시퀀스 3,000개 × 300주기(속도 급변·경계값 포함): 023·024·025·026(부호)·009·011·020·036 위반 0. 관찰된 (prev.mode → mode) 전이 20종
- 모델을 일부러 망가뜨려 점검기가 실패를 잡는지 확인했다:

| 망가뜨린 것 | 무작위 | 지정 사례 |
|---|---|---|
| 034를 v0.2 식으로 | 025·011 위반 검출 | D2 |
| 가속 금지 경계를 "미만"으로 | 025·011 위반 검출 | — |
| a_ref 제거(v0.2 수렴 방식) | 025·020·011 위반 검출 | — |
| 027에서 절대 한계 제거 | **놓침** | D1·D4에서 024 위반 검출 |
| 022 순서 뒤집기(절대 한계 먼저) | **놓침** | D3에서 023·025 위반 검출 |

- 학습 포인트: 마지막 두 결함은 "큰 가·감속 중 속도 급변"이 겹쳐야 드러나 무작위 입력으로는 거의 나오지 않는다. **B3 기준 테스트와 RQ1 분석에서 이 유형(한계가 바뀌는 주기)을 따로 다뤄야 한다.**
- R-005(점진 해제 중 SET)처럼 전이 자체의 결함은 불변 성질 점검으로 잡을 수 없다. 기대 전이를 적은 테스트가 필요하다.

## 4. A3로 넘기는 것

- [ ] 위 2절 ③·⑤ 판단 (나머지는 코치 안 채택)
- [ ] contracts: `Requirement`에 `verification` 필드 추가(관문 ②가 의존하므로 `extra`에 두면 안 됨). `kind` 주석의 "R-013"을 "R-023"으로 수정. YAML 최상위의 새 절(`state_transitions` 등)을 로더가 무시해도 되는지 확인
- [ ] contracts: ASIL 상속 자동 검사(R-024) 추가, `CHECK_EXTRA` 등록, ASIL 하나를 일부러 틀려 실패 확인
- [ ] HARA 표기 정정(A2 Q3): 2.2절 동작 속도 경계, SG-03의 "(Q-03에 따라 B 가능)", 머리말 상태. 부록 B에 "v0.3 정정(평가 결과 변경 없음)" 기록
- [ ] (보고서 작성 때로 미룸) docs/iso15622-fault-mapping.md 3절 확인 항목
- [ ] 모든 status를 `reviewed`로, `review:` 커밋