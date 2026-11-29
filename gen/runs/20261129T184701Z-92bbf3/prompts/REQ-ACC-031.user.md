# 시나리오 형식 설명

# 시나리오 형식 `scenario/1` (테스트 생성용)

테스트 케이스 하나는 **시나리오** 하나다. 대상 시스템은 주기적으로 실행되며 상태를 가진다. 시나리오는 첫 주기 전의 입력 값, 주기별 입력 변화, 주기별 기대 조건으로 이루어진다. 형식은 JSON이다.

## 1. 최상위 골격

```json
{
  "format": "scenario/1",
  "id": "(채우지 않아도 된다. 생성 스크립트가 덮어쓴다)",
  "title": "사람이 읽는 한 줄 설명",
  "target": "<대상 이름>",
  "verifies": ["REQ-XXX-NNN"],
  "origin": "ai",
  "defaults": { "<입력 필드>": <값>, ... },
  "steps": [ { ... }, ... ]
}
```

| 필드 | 필수 | 의미 |
|---|---|---|
| `format` | 예 | 항상 `"scenario/1"` |
| `id` | 예 | 테스트 ID. 생성 스크립트가 덮어쓴다 |
| `title` | | 사람이 읽는 한 줄 설명 |
| `target` | 예 | 대상 이름. 작업 지시에 적힌 값을 그대로 쓴다 |
| `verifies` | 예 | 이 시나리오가 검증하는 요구사항 ID 목록(하나 이상, 중복 없음) |
| `origin` | 예 | 항상 `"ai"` |
| `meta` | | 자유 형식. 판정에 쓰이지 않는다 |
| `defaults` | | 입력 필드의 시작 값 |
| `steps` | 예 | 단계 목록(하나 이상). 각 단계는 1주기 이상 |

`initial_state`는 쓰지 않는다. 원하는 상태는 입력을 주어 만들어 간다(예: 버튼을 눌러 원하는 모드로 진입).

## 2. 단계(step)의 키

| 키 | 의미 |
|---|---|
| `note` | 설명(선택) |
| `in` | 이 단계부터 바꿀 입력 값. 유지된다 |
| `pulse` | 이 단계의 첫 주기에만 적용할 입력 값 |
| `repeat` | 이 단계를 실행할 주기 수(기본 1) |
| `expect` | 이 단계의 모든 주기에서 참이어야 하는 조건 목록 |
| `expect_last` | 이 단계의 마지막 주기에서 참이어야 하는 조건 목록 |
| `expect_eventually` | 이 단계의 주기 중 한 번 이상 참이어야 하는 조건 목록 |

이 밖의 키는 쓸 수 없다.

## 3. 판정 규칙

여기 없는 기능을 쓴 시나리오는 판정할 수 없는 시나리오(`error`)로 처리된다.

**입력**
- 첫 주기 전에 모든 입력 필드가 값을 가져야 한다(`defaults` 또는 첫 단계의 `in`). 하나라도 빠지면 `error`다. 0이나 false로 채워지지 않는다.
- `in`은 유지된다. 한 번 정한 값은 다른 단계의 `in`이 바꿀 때까지 그대로다.
- `pulse`는 그 단계의 첫 주기에만 적용된다. 버튼 입력(누른 순간만 참)은 `pulse`로 쓴다. 버튼을 `in`으로 쓰면 계속 누르고 있는 것이 된다.
- `repeat`(기본 1, 1 이상의 정수): 그 단계를 몇 주기 실행할지.
- 값의 형: 실수 필드는 JSON 수, 불리언 필드는 `true`/`false`, 열거형 필드는 이름 문자열(예: `"OFF"`). 형이 맞지 않거나 없는 필드 이름이면 `error`다.
- **실수 입력에 NaN을 넣으려면 문자열 `"NaN"`을 쓴다** (예: `"temp": "NaN"`). 대소문자까지 정확히 `"NaN"`이어야 한다. 실수 입력 필드에만 쓸 수 있고, 정수·불리언·열거형 필드, 기대 조건의 값, 다른 문자열(`"nan"`, `"Infinity"` 등)은 `error`다. 무한대는 쓸 수 없다. JSON 표준이 아닌 맨 `NaN`·`Infinity` 토큰도 `error`다.

**기대 조건** — 조건 하나는 `{"out": <출력 필드>, <연산자>: <값>}`이다. 연산자는 정확히 하나만 쓴다. 선택 필드는 `req`(그 조건의 근거 요구사항 ID), `id`, `note`, `tol`이다.

| 연산자 | 값 | 참인 경우 (x = 출력, tol = 허용 오차) | 쓸 수 있는 출력 |
|---|---|---|---|
| `eq` | 수, 불리언, 열거형 이름 | 수: \|x − v\| ≤ tol. 그 밖: 같음 | 모두 |
| `ne` | 수, 불리언, 열거형 이름 | x ≠ v (수에도 tol을 적용하지 않음) | 모두 |
| `lt` / `le` | 수 | x < v + tol / x ≤ v + tol | 수 |
| `gt` / `ge` | 수 | x > v − tol / x ≥ v − tol | 수 |
| `in` | `[lo, hi]`, lo ≤ hi | lo − tol ≤ x ≤ hi + tol | 수 |

- `tol`은 실수 출력에서 기본 **1e-6**(절대 오차)이고, 정수 출력에서는 0이다. 불리언·열거형 출력에는 쓸 수 없다. 오차는 판정을 너그럽게 하는 방향으로만 적용한다.
- 출력이 NaN이면 모든 수 비교가 거짓이다.
- 판정 대상은 출력뿐이다. 내부 상태는 조건에 쓸 수 없다.

**시간 범위**
- `expect`: 그 단계의 모든 주기에서 참
- `expect_last`: 그 단계의 마지막 주기에서 참
- `expect_eventually`: 그 단계의 주기 중 한 번 이상 참. 판정 구간은 그 단계(`repeat`) 안으로 한정되고 단계 경계를 넘지 않는다.

**지원하지 않음** (쓰면 `error`)
- `converge`
- `expr`(식 조건)
- 위 표에 없는 키(오타 포함)

**판정 결과**: `pass`는 모든 조건이 참인 경우, `fail`은 조건이 하나 이상 거짓인 경우, `error`는 시나리오가 위 규칙을 어겨 판정할 수 없는 경우다.

## 4. 완전한 예시 (장난감 온도 조절기, 형식 설명용)

이 예시의 대상은 장난감 온도 조절기(`toy_thermo`)이며, 실제 작업의 대상과는 다르다. 형식을 보여 주기 위한 것이다.
입력: `temp`, `set_point`, `sensor_valid`, `btn_on`, `btn_off`. 출력: `mode`(OFF | IDLE | HEATING | FAULT), `power`, `fault`.
요구사항 예: "mode가 OFF이고 btn_on이 true이며 btn_off가 false이면, 같은 주기에 mode를 IDLE로 전환해야 한다."

```json
{
  "format": "scenario/1",
  "id": "EXAMPLE-0001",
  "title": "OFF에서 ON 버튼을 누르면 같은 주기에 IDLE",
  "target": "toy_thermo",
  "verifies": ["REQ-TOY-001"],
  "origin": "ai",
  "defaults": {
    "temp": 20.0, "set_point": 20.0, "sensor_valid": true,
    "btn_on": false, "btn_off": false
  },
  "steps": [
    {
      "note": "아무것도 누르지 않으면 OFF 유지",
      "repeat": 3,
      "expect": [{"out": "mode", "eq": "OFF"}, {"out": "power", "eq": 0.0}]
    },
    {
      "note": "ON 펄스: 누른 주기에 IDLE",
      "pulse": {"btn_on": true},
      "expect": [{"out": "mode", "eq": "IDLE", "req": "REQ-TOY-001"}]
    },
    {
      "note": "펄스가 끝나도 IDLE 유지",
      "repeat": 5,
      "expect": [{"out": "mode", "eq": "IDLE"}]
    }
  ]
}
```

# 요구사항 문서 (원문)

```yaml
# ACC 요구사항 v1.0 — 동결 (req-v1.0)
# 상태: AI 초안 원본(코치 AI 작성). 학생 검토 전. 커밋 시 "draft(ai): ACC 요구사항 v0.3 (A1 판정 반영)"
# 입력: requirements.yaml v0.2, docs/review-log.md(A1 판정), docs/decisions.md 결정 002(D-01~D-24, A1 보강 절)
# 위험 분석: docs/hazard-analysis.md (v0.3, 동결)
# 반영 대조표: docs/req-v0.3-changes.md   고장 대응 대조: docs/iso15622-fault-mapping.md
#
# v0.2 → v0.3 주요 변경 (상세는 대조표)
#   - 시점 원칙: 전이 가드는 prev.mode, 출력 판정은 전이 후 mode (R-008)
#   - 상태 전이표 추가 (R-010). 정보성 표이며 요구사항과 다르면 요구사항이 우선
#   - 출력 처리 순서: 기본 계산 → 가속 금지 → 변화율 제한 → 절대 한계(모든 경로의 마지막) (R-003, R-004, R-015)
#   - 입력 타당성 재정의 (R-001, C-1, R-002), v_low 경계 "이하" (C-4), 가속 금지 해석 (D-24)
#   - REQ-ACC-025를 허용 구간으로 재작성 (R-016), converge 정의 삭제
#   - 한 요구사항 = 한 전이 또는 한 출력의 한 의무 (R-012). REQ-ACC-035, 036 신설
#   - verification 필드 추가. ASIL이 있으면 type: safety (R-023)
#   - ID는 v0.2와 같다. 삭제·재번호 없음 (ISO 26262-8 6.4.2.5 a)
#   - 결정 005(요구사항 단계 범위 조정): [예시] 값 동결, C-3 (a) 조치 없음
#
# 수치 표시: [ISO] ISO 15622 원문 값 / [D-nn] 결정 기록 근거 / [예시] 학습용 값 (결정 005: 이 값으로 동결, 차량 수준 타당성은 확인하지 않음)

meta:
  version: "1.0"
  date: "2026-11-26"
  status: frozen
  system_type: LSRA-2                                  # [D-01]
  allocated_to: "ACC 제어기 소프트웨어 (acc_step)"      # ISO 26262-8 6.4.2.3: 모든 요구사항의 할당 대상
  notation: "준정형 — 자연어 + 정의된 용어(definitions) + 수식 + 상태 전이표 + YAML 템플릿 (ISO 26262-8 표 1 1b, 각주 a·c)"
  status_values: "proposed(draft(ai)) → reviewed(review: 커밋) → accepted(req-v1.0 동결) → verified(기준 테스트·변이 검사 통과)"

  # R-024: 안전 목표 정본은 HARA v0.3 6절. 각 요구사항의 asil = 연결된 안전 목표 중 최고 ASIL
  hazard_analysis: {path: docs/hazard-analysis.md, version: "0.3"}
  safety_goal_asil: {SG-01: C, SG-02: C, SG-03: C, SG-04: C, SG-05: C, SG-06: A}

  # R-008: 시점 원칙
  timing: >
    시스템은 매 주기(T) 한 번 실행된다. 각 주기는 그 주기의 입력과 직전 주기의 출력(prev.*)으로 이번 주기 출력을 정한다.
    (1) 모드 전환 요구사항의 조건은 prev.mode(직전 주기에 출력한 mode)로 판정한다.
    (2) 출력 요구사항에서 "mode가 X이면"은 이번 주기에 전환을 적용한 뒤의 mode, 즉 이번 주기에 출력하는 mode를 뜻한다.
    (3) "mode가 ACTIVE이면"은 이번 주기 mode가 ACTIVE_SPEED 또는 ACTIVE_FOLLOW라는 뜻이다. 둘 중 어느 것인지는 REQ-ACC-012가 정한다.
    (4) 이번 주기 출력값 사이에 의존이 있으면(예: d_des가 이번 주기 time_gap을 사용) 이번 주기 값을 쓴다.

  # R-013: inputs 필드의 뜻
  inputs_field: >
    inputs는 그 요구사항의 판정에 영향을 주는 모든 것을 나열한다. 입력 신호(definitions.inputs),
    직전 주기 출력(prev.mode, prev.target_accel = a_prev, prev.time_gap, prev.deactivation_notice 등),
    정의된 용어(definitions.terms, definitions.limits, definitions.control_law의 이름)를 이름으로 참조한다.
    정의된 용어를 참조하면 그 용어가 쓰는 입력도 간접 입력이다.
    all은 definitions.inputs의 모든 입력 신호를 뜻한다.

  verification_field: >
    test: 시나리오 테스트(docs/interfaces.md C1)로 확인한다. 검증 관문 ②(요구사항 표적 변이 검사)는 test가 있는 요구사항에만 적용한다.
    analysis: "모든 주기·모든 입력" 형태의 불변 성질을 분석(논증)으로도 확인한다.
    review: 코드 검토로 확인한다(설계 제약).

  type_field: "ASIL(A~D)이 있으면 safety, functional은 QM 항목에만 쓴다 (R-023)."

# ===========================================================================
# 정의
# ===========================================================================
definitions:
  units: {speed: m/s, distance: m, time: s, accel: m/s^2, jerk: m/s^3}   # [D-02]
  cycle_time: {symbol: T, value: 0.05}

  inputs:
    v_ego: 자차 속도
    v_set: 설정 속도 (HMI가 제공, 가정 A-07). SET을 누른 주기와 prev.mode가 ACTIVE인 주기에만 의미가 있다
    lead_detected: 선행 차량 검지 여부 (bool)
    range_valid: 선행 차량 거리 측정 유효 여부 (bool, lead_detected가 true일 때만 의미, D-17)
    c: 선행 차량과의 차량 간격 (lead_detected ∧ range_valid 일 때만 의미)
    dv: 상대 속도 = 선행차 속도 − 자차 속도. 음수이면 접근 중 (lead_detected ∧ range_valid 일 때만 의미)
    driver_brake: 운전자 브레이크 페달 (bool, D-12)
    accel_override: 운전자 가속 페달 요구가 ACC 요구보다 큼 (bool, D-13)
    btn_on / btn_off / btn_set / btn_cancel / btn_gap: 버튼 이벤트 (bool, 누른 주기 한 번만 true, 가정 A-02)
    sensor_valid: 검지·거리 측정 센서 정상 여부 (bool)
    engine_fault: 엔진 제어 고장 (bool, D-14)
    brake_fault: 제동 시스템 고장 (bool, D-14)

  outputs:
    mode: OFF | STANDBY | ACTIVE_SPEED | ACTIVE_FOLLOW | FAULT
    target_accel: 목표 가속도 a_k
    time_gap: 현재 시간 간격 tau
    fault_indicator: 고장 고지 (ISO 15622 6.3.2, 6.6)
    deactivation_notice: 자동 비활성화 고지 (ISO 15622 6.3.2)
    vehicle_detected: 차량 검지 표시 (ISO 15622 6.3.2)
    takeover_request: 운전자 인수 요청 (확장, D-19)

  # R-011: 최초 호출 시 prev.*의 값
  initial_state:
    mode: OFF
    target_accel: 0.0
    time_gap: 1.5
    fault_indicator: false
    deactivation_notice: false
    vehicle_detected: false
    takeover_request: false
    note: "최초 호출 이전에는 REQ-ACC-010의 진입 주기가 없다 (REQ-ACC-031)."

  terms:
    ACTIVE: mode가 ACTIVE_SPEED 또는 ACTIVE_FOLLOW
    a_prev: prev.target_accel (최초 호출 시 0.0)
    v_low: "8.33 (30 km/h). v_ego > v_low 일 때만 활성화한다. ACTIVE에서 v_ego ≤ v_low 이면 자동 가속을 금지한다 [D-05, ISO 6.1: v_low 이하에서 활성화·자동 가속 금지, 6.4: v_low ≥ 5]"
    v_off: "5.56 (20 km/h). ACTIVE에서 v_ego < v_off 이면 대기로 전환한다 [D-05 선택값. 제약: v_off > 5, ISO 6.4: 5 m/s 이하에서 자동 비활성화 금지]"
    tau_set: "{1.0, 1.5, 2.0} s. 기본값 1.5 [D-08, ISO 6.2.3.1: tau_min ≥ 0.8, 1.5~2.2 중 하나 이상, 6.3.1.8: 기본값 ≥ 1.5]"
    gap_next: "time_gap의 다음 값: 1.5 → 2.0, 2.0 → 1.0, 1.0 → 1.5 [D-08]"
    c_min: "5.0 m [예시] (ISO 15622의 c_min, 값은 ISO가 정하지 않음)"
    d_des: "목표 차량 간격 = max(c_min, time_gap × v_ego). time_gap은 이번 주기 출력값 [D-07, ISO 6.2.3.1]"
    TTC: "c / (−dv), lead_detected ∧ range_valid ∧ dv < 0 일 때만 정의"
    ttc_th: "2.5 s [예시] 충돌 임박 판단 기준"
    notice_cycles: "40 주기 (2.0 s) [예시] 자동 비활성화 고지 지속 시간"

    v_ego_valid: "v_ego가 NaN이 아니고 0 ≤ v_ego ≤ 70 [예시 범위]"
    v_set_in_range: "v_set이 NaN이 아니고 8.33 ≤ v_set ≤ 41.67 [D-04]"
    set_cycle: "prev.mode = STANDBY ∧ btn_set"
    plausible: >
      다음을 모두 만족하면 입력이 타당하다 (R-001, C-1, D-16).
      (1) v_ego_valid.
      (2) lead_detected ∧ range_valid 이면, c와 dv가 NaN이 아니고 0 ≤ c ≤ 250, −70 ≤ dv ≤ 70 [예시 범위].
          그 밖의 경우 c와 dv의 값은 판정에 쓰지 않는다.
      (3) prev.mode가 ACTIVE이면 v_set_in_range.
      (4) set_cycle이면 v_set이 NaN이 아니다. (NaN이 아닌 범위 밖 값은 고장이 아니라 SET 무시: REQ-ACC-006)
      그 밖의 경우 v_set의 값은 판정에 쓰지 않는다.
    fault_condition: "¬sensor_valid ∨ engine_fault ∨ brake_fault ∨ ¬plausible"
    self_test_ok: "sensor_valid ∧ ¬engine_fault ∧ ¬brake_fault ∧ plausible. prev.mode = OFF 이므로 plausible의 (3)(4)는 해당하지 않는다 [D-16]"

    imminent: "lead_detected ∧ range_valid ∧ dv < 0 ∧ TTC < ttc_th"
    accel_inhibit: >
      mode가 ACTIVE이고 다음 중 하나 이상이 성립한다 [D-24].
      v_ego ≤ v_low (REQ-ACC-011) / lead_detected ∧ ¬range_valid (REQ-ACC-020) / imminent (REQ-ACC-034)
    a_ref: "accel_inhibit이면 min(a_prev, 0.0), 아니면 a_prev. 변화율 제한의 기준점 [D-24]"

    system_exit: >
      이번 주기에 REQ-ACC-010(저속 해제) 또는 REQ-ACC-013(고장 전환)에 따라 mode가 ACTIVE에서
      STANDBY 또는 FAULT로 바뀌었다. (REQ-ACC-002는 OFF에서 FAULT로 가므로 해당하지 않는다.)
    releasing: >
      점진 해제 중. mode가 STANDBY 또는 FAULT이고, 다음 중 하나가 성립한다.
      (1) system_exit
      (2) prev.mode가 STANDBY 또는 FAULT이고 a_prev < 0
      REQ-ACC-026에 따라 STANDBY·FAULT의 음수 출력은 점진 해제 중에만 나오므로, (2)는 직전 주기까지 해제가
      끝나지 않았다는 뜻이다. target_accel이 0.0이 되면 다음 주기부터 releasing이 아니다.

  # ISO 15622 6.4 속도 의존 한계 — 5 m/s 이하와 20 m/s 이상은 일정, 그 사이는 직선 보간 [ISO, D-09]
  limits:
    lin: "lin(v, y5, y20) = y5 (v ≤ 5), y20 (v ≥ 20), y5 + (y20 − y5)(v − 5)/15 (그 사이)"
    A_max: "v_ego_valid이면 lin(v_ego, 4.0, 2.0), 아니면 2.0   최대 가속"
    D_max: "v_ego_valid이면 lin(v_ego, 5.0, 3.5), 아니면 5.0   최대 감속 (크기)"
    J_max: "v_ego_valid이면 lin(v_ego, 5.0, 2.5), 아니면 2.5   최대 저크 (크기)"
    da_max: "J_max × T   주기당 가속도 변화 한계"
    interpretation: >
      한계는 매 주기 그 주기의 v_ego로 계산하고 명령(target_accel)의 순간값에 적용한다 [D-10, D-22].
      v_ego가 무효인 주기의 상수는 보수값이다: 가속 상한은 가장 낮게, 감속 한계는 가장 크게(강한 제동을 강제로 풀지 않음),
      저크는 가장 작게(가장 느린 해제) [D-09·D-22 보강, R-002].

  # 제어 법칙 — 모드 판정(D-06 ②)을 위해 명세한다. 이득은 [예시] 학습용 값 (결정 005)
  control_law:
    K_v: 0.4      # 1/s   [예시]
    K_d: 0.2      # 1/s^2 [예시]
    K_r: 0.6      # 1/s   [예시]
    a_speed: "K_v × (v_set − v_ego)   (REQ-ACC-018)"
    a_gap: "¬lead_detected 이면 +∞ / lead_detected ∧ ¬range_valid 이면 0.0 / lead_detected ∧ range_valid 이면 K_d × (c − d_des) + K_r × dv   (REQ-ACC-019)"
    a_cmd: "min(a_speed, a_gap)   (REQ-ACC-021)"

  tolerance: 1.0e-6     # 실수 출력의 비교 허용오차

  # 출력 처리 순서 (정보성 요약. 규범은 각 요구사항)
  output_pipeline: >
    mode가 ACTIVE: 기본 계산(018·019·021) → 가속 금지(011·020, accel_inhibit) → 변화율 제한(025) → 절대 한계(023·024).
    가속 오버라이드(009)와 충돌 임박 감속(034)은 기본 계산을 대신한다.
    mode가 STANDBY·FAULT: 점진 해제(027) 또는 0.0(026, 028, 029) → 절대 한계(023·024).
    mode가 OFF: 0.0(026).
    절대 한계는 모든 모드·모든 경로의 마지막 단계다.

  priority: >
    한 주기에 둘 이상의 모드 전환 조건이 성립하면 다음 순서로 하나만 적용한다 (REQ-ACC-016).
    OFF 버튼 > 고장 조건 > 운전자 브레이크 > CANCEL > 저속 해제 > SET > ON.
    accel_override는 모드 전환 조건이 아니라 출력 수정자다 (REQ-ACC-009).

  # R-010: 상태 전이표 (정보성). 행은 prev.mode, 열은 위에서부터 우선순위 순서. 첫 번째로 성립하는 칸이 적용된다.
  # 표와 요구사항이 다르면 요구사항이 우선한다. 모든 칸에 근거 요구사항을 적는다.
  state_transitions:
    OFF:
      - {condition: "btn_off", next: OFF, req: [REQ-ACC-003]}            # ON과 OFF 동시 입력 → OFF 유지 (R-010)
      - {condition: "btn_on ∧ self_test_ok", next: STANDBY, req: [REQ-ACC-001, REQ-ACC-035]}
      - {condition: "btn_on ∧ ¬self_test_ok", next: FAULT, req: [REQ-ACC-002]}
      - {condition: "그 밖 (다른 모든 입력과 무관)", next: OFF, req: [REQ-ACC-003]}
    STANDBY:
      - {condition: "btn_off", next: OFF, req: [REQ-ACC-004]}
      - {condition: "fault_condition (set_cycle에서 v_set NaN 포함)", next: FAULT, req: [REQ-ACC-013, REQ-ACC-014]}
      - {condition: "btn_set ∧ ¬driver_brake ∧ ¬btn_cancel ∧ v_ego > v_low ∧ v_set_in_range ∧ a_prev ≥ 0", next: ACTIVE, req: [REQ-ACC-005, REQ-ACC-012]}
      - {condition: "btn_set (위 조건 불충족: 저속, 브레이크, CANCEL, v_set 범위 밖, 점진 해제 중)", next: STANDBY, req: [REQ-ACC-006]}
      - {condition: "그 밖 (driver_brake, btn_cancel, btn_on, 저속만 있는 경우 포함)", next: STANDBY, req: [REQ-ACC-016]}
    ACTIVE:
      - {condition: "btn_off", next: OFF, req: [REQ-ACC-004]}
      - {condition: "fault_condition", next: FAULT, req: [REQ-ACC-013, REQ-ACC-014]}
      - {condition: "driver_brake", next: STANDBY, req: [REQ-ACC-007]}   # 브레이크 + 오버라이드 → STANDBY (R-009)
      - {condition: "btn_cancel", next: STANDBY, req: [REQ-ACC-008]}
      - {condition: "v_ego < v_off", next: STANDBY, req: [REQ-ACC-010]}
      - {condition: "그 밖 (btn_set, btn_on, accel_override 포함)", next: ACTIVE, req: [REQ-ACC-016, REQ-ACC-012]}
    FAULT:
      - {condition: "btn_off", next: OFF, req: [REQ-ACC-004]}
      - {condition: "그 밖 (고장 회복 포함)", next: FAULT, req: [REQ-ACC-015]}
    note: "ACTIVE 행은 prev.mode가 ACTIVE_SPEED 또는 ACTIVE_FOLLOW인 경우다. next가 ACTIVE이면 세부 모드는 REQ-ACC-012가 정한다."

requirements:

# ===========================================================================
# A. 상태 관리 (모드 전환은 prev.mode로 판정)
# ===========================================================================

- id: REQ-ACC-001
  title: 자가 테스트 통과 시 대기 진입
  type: safety                  # R-023: functional → safety
  safety_goal: [SG-06]
  asil: A
  status: accepted
  verification: [test]
  iso15622: ["6.1 상태도(ACC 켜짐*)", "6.6"]
  source: ISO15622
  text: >
    prev.mode가 OFF이고 btn_on이 true이고 btn_off가 false이고 self_test_ok이면,
    시스템은 같은 주기에 mode를 STANDBY로 전환해야 한다.
  inputs: [prev.mode, btn_on, btn_off, self_test_ok]
  outputs: [mode]

- id: REQ-ACC-002
  title: 자가 테스트 실패 시 FAULT
  type: safety
  safety_goal: [SG-05]
  asil: C
  status: accepted
  verification: [test]
  iso15622: ["6.6 (자가 테스트 성공 전 재가동 금지)"]
  source: design   # D-16 ①: 실패 시 OFF 대신 FAULT로 가서 고지
  text: >
    prev.mode가 OFF이고 btn_on이 true이고 btn_off가 false이고 self_test_ok가 아니면,
    시스템은 같은 주기에 mode를 FAULT로 전환해야 한다.
  inputs: [prev.mode, btn_on, btn_off, self_test_ok]
  outputs: [mode]

- id: REQ-ACC-003
  title: OFF 상태 유지
  type: safety                  # R-023
  safety_goal: [SG-06]
  asil: A
  status: accepted
  verification: [test]
  iso15622: ["3 용어(ACC 꺼짐 상태)"]
  source: ISO15622
  text: >
    prev.mode가 OFF이고 (btn_on이 false 또는 btn_off가 true)이면, 시스템은 다른 모든 입력과 관계없이
    mode를 OFF로 유지해야 한다.
  inputs: [prev.mode, btn_on, btn_off, all]
  outputs: [mode]

- id: REQ-ACC-004
  title: OFF 버튼
  type: safety
  safety_goal: [SG-03]
  asil: C
  status: accepted
  verification: [test]
  iso15622: ["6.1 상태도(ACC 꺼짐*)", "6.6 표 2 3행(ACC 꺼짐 스위치 개입 후 즉시 종료)"]
  source: ISO15622
  text: >
    prev.mode가 OFF가 아니고 btn_off가 true이면, 시스템은 다른 모든 입력과 관계없이 같은 주기에
    mode를 OFF로 전환해야 한다.
  inputs: [prev.mode, btn_off, all]
  outputs: [mode]

- id: REQ-ACC-005
  title: SET으로 활성화
  type: safety
  safety_goal: [SG-06]
  asil: A
  status: accepted
  verification: [test]
  iso15622: ["6.1 (LSRA: v_low 이하 활성화 금지)", "6.4 (v_low ≥ 5 m/s)"]
  source: ISO15622   # C-4: 경계 "이하" → 활성화는 v_ego > v_low. R-005: 점진 해제 중 SET 무시
  text: >
    prev.mode가 STANDBY이고 btn_set이 true이고 driver_brake와 btn_cancel이 false이고
    v_ego > v_low 이고 v_set_in_range이고 a_prev ≥ 0 이면, REQ-ACC-016에 따라 더 높은 우선순위의
    전환(OFF 버튼, 고장 조건)이 없는 한, 시스템은 같은 주기에 mode를 ACTIVE로 전환해야 한다.
    ACTIVE_SPEED와 ACTIVE_FOLLOW 중 어느 것인지는 REQ-ACC-012를 따른다.
  inputs: [prev.mode, btn_set, driver_brake, btn_cancel, v_ego, v_low, v_set, v_set_in_range, a_prev]
  outputs: [mode]

- id: REQ-ACC-006
  title: 활성화 조건 미충족 시 SET 무시
  type: safety
  safety_goal: [SG-06]
  asil: A
  status: accepted
  verification: [test]
  iso15622: ["6.1 (LSRA: v_low 이하 활성화 금지)"]
  source: ISO15622   # D-16 보강: v_set 범위 밖 수치는 SET 무시. R-005: a_prev < 0(점진 해제 중)이면 무시
  text: >
    prev.mode가 STANDBY이고 btn_set이 true이고 다음 중 하나 이상이 성립하면, REQ-ACC-016에 따라 더 높은
    우선순위의 전환이 없는 한, 시스템은 mode를 STANDBY로 유지해야 한다.
    v_ego ≤ v_low / driver_brake가 true / btn_cancel이 true / v_set_in_range가 아님 / a_prev < 0
  inputs: [prev.mode, btn_set, v_ego, v_low, driver_brake, btn_cancel, v_set, v_set_in_range, a_prev]
  outputs: [mode]

- id: REQ-ACC-007
  title: 운전자 브레이크로 비활성화
  type: safety
  safety_goal: [SG-03]
  asil: C
  status: accepted
  verification: [test]
  iso15622: ["6.3.1.2"]
  source: ISO15622   # D-12: 제동력 비교 대신 브레이크 입력만으로 해제 (ISO 최소 요구보다 엄격)
  text: >
    prev.mode가 ACTIVE이고 driver_brake가 true이면, REQ-ACC-016에 따라 더 높은 우선순위의 전환이 없는 한,
    시스템은 같은 주기에 mode를 STANDBY로 전환해야 한다. accel_override가 함께 true여도 같다.
  inputs: [prev.mode, driver_brake]
  outputs: [mode]

- id: REQ-ACC-008
  title: CANCEL로 비활성화
  type: safety
  safety_goal: [SG-03]
  asil: C
  status: accepted
  verification: [test]
  iso15622: ["6.1 상태도(비활성화)"]
  source: ISO15622
  text: >
    prev.mode가 ACTIVE이고 btn_cancel이 true이면, REQ-ACC-016에 따라 더 높은 우선순위의 전환이 없는 한,
    시스템은 같은 주기에 mode를 STANDBY로 전환해야 한다.
  inputs: [prev.mode, btn_cancel]
  outputs: [mode]

- id: REQ-ACC-009
  title: 가속 페달 오버라이드
  type: safety
  safety_goal: [SG-03]
  asil: C
  status: accepted
  verification: [test]
  iso15622: ["6.3.1.4"]
  source: ISO15622   # D-13 ①, R-009: 전이 사건이 아니라 출력 수정자
  text: >
    mode가 ACTIVE이고 accel_override가 true이면, 시스템은 target_accel = 0.0 을 출력해야 한다.
    이 요구사항은 REQ-ACC-022, REQ-ACC-025, REQ-ACC-034보다 우선한다.
  inputs: [mode, accel_override]
  outputs: [target_accel]

- id: REQ-ACC-010
  title: 저속 자동 비활성화
  type: safety
  safety_goal: [SG-05]
  asil: C
  status: accepted
  verification: [test]
  iso15622: ["6.1 (LSRA: 활성 → 대기 전환 허용)", "6.4 (5 m/s 이하에서 자동 비활성화 금지 → 제약 v_off > 5)"]
  source: ISO15622   # D-05 ②, R-018: v_off = 5.56은 프로젝트 선택값
  text: >
    prev.mode가 ACTIVE이고 v_ego < v_off 이면, REQ-ACC-016에 따라 더 높은 우선순위의 전환이 없는 한,
    시스템은 같은 주기에 mode를 STANDBY로 전환해야 한다.
  inputs: [prev.mode, v_ego, v_off]
  outputs: [mode]

- id: REQ-ACC-011
  title: v_low 이하에서 자동 가속 금지
  type: safety
  safety_goal: [SG-02]
  asil: C
  status: accepted
  verification: [test]
  iso15622: ["6.1 (LSRA: v_low 이하 자동 가속 금지)", "6.4"]
  source: ISO15622   # D-05 ②, C-4(경계 "이하"), D-24(금지 조건 주기부터 즉시)
  text: >
    mode가 ACTIVE이고 v_ego ≤ v_low 이면, 시스템은 target_accel ≤ 0.0 을 출력해야 한다.
  inputs: [mode, v_ego, v_low]
  outputs: [target_accel]

- id: REQ-ACC-012
  title: 속도 제어와 추종 제어 선택
  type: safety
  safety_goal: [SG-01]
  asil: C
  status: accepted
  verification: [test]
  iso15622: ["6.1 (더 낮은 속도로 자동 제어 — 이 식은 그 설계 구현, D-06 보강)", "6.2.1 (제어 모드 자동 전환)", "6.3.2 (선행 차량이 적응 제어에 사용됨)"]
  source: ISO15622   # D-06 ②. C-3(깜빡임): (a) 조치 없음 (결정 005)
  text: >
    mode가 ACTIVE이면(세부 모드 선택 전 활성 판정), 시스템은 다음과 같이 세부 모드를 출력해야 한다.
    imminent이면 ACTIVE_FOLLOW.
    그 밖에는 a_gap < a_speed 이면 ACTIVE_FOLLOW, 그렇지 않으면(같은 경우 포함) ACTIVE_SPEED.
    accel_override는 세부 모드 선택에 영향을 주지 않는다.
  inputs: [mode, imminent, a_speed, a_gap, v_ego, v_set, lead_detected, range_valid, c, dv, time_gap]
  outputs: [mode]

- id: REQ-ACC-013
  title: 고장 시 FAULT 전환
  type: safety
  safety_goal: [SG-01, SG-05]
  asil: C
  status: accepted
  verification: [test]
  iso15622: ["6.6 표 2 1~3행 (ACC 제어 정지)"]
  source: ISO15622   # D-14 ②, D-23 ①
  text: >
    prev.mode가 STANDBY 또는 ACTIVE이고 fault_condition이 성립하면, REQ-ACC-016에 따라 OFF 버튼이 없는 한,
    시스템은 같은 주기에 mode를 FAULT로 전환해야 한다.
  inputs: [prev.mode, fault_condition, sensor_valid, engine_fault, brake_fault, plausible]
  outputs: [mode]

- id: REQ-ACC-014
  title: 입력 타당성 검사
  type: safety
  safety_goal: [SG-01, SG-02]
  asil: C
  status: accepted
  verification: [test]
  iso15622: []
  source: design   # 센서 값 이상을 고장으로 취급 (ISO 15622 6.6 표 2 3행의 연장). R-001, C-1, D-16 보강
  text: >
    시스템은 매 주기 definitions.terms.plausible에 따라 입력 타당성을 판정해야 한다.
    c와 dv는 lead_detected ∧ range_valid 일 때만, v_set은 set_cycle이거나 prev.mode가 ACTIVE일 때만 판정에 사용하며,
    그 밖의 경우 이 값들이 NaN이거나 범위 밖이어도 plausible은 거짓이 되지 않는다.
  inputs: [prev.mode, set_cycle, v_ego, v_set, lead_detected, range_valid, c, dv]
  outputs: [mode]

- id: REQ-ACC-015
  title: FAULT 유지
  type: safety
  safety_goal: [SG-05]
  asil: C
  status: accepted
  verification: [test]
  iso15622: ["6.6 (고지는 시스템이 꺼질 때까지 유지, 자가 테스트 성공 전 재가동 금지)"]
  source: ISO15622   # D-23
  text: >
    prev.mode가 FAULT이고 btn_off가 false이면, 시스템은 다른 입력(고장 회복 포함)과 관계없이
    mode를 FAULT로 유지해야 한다.
  inputs: [prev.mode, btn_off, all]
  outputs: [mode]

- id: REQ-ACC-016
  title: 동시 조건 우선순위와 기본 유지
  type: safety
  safety_goal: [SG-03]
  asil: C
  status: accepted
  verification: [test]
  iso15622: []
  source: design
  text: >
    한 주기에 둘 이상의 모드 전환 조건이 성립하면, 시스템은 definitions.priority의 순서에서 가장 높은 조건
    하나만 적용해야 한다 (OFF 버튼 > 고장 조건 > 운전자 브레이크 > CANCEL > 저속 해제 > SET > ON).
    어떤 모드 전환 조건도 성립하지 않으면 시스템은 prev.mode의 상태를 유지해야 한다
    (prev.mode가 ACTIVE이면 ACTIVE를 유지하고 세부 모드는 REQ-ACC-012를 따른다).
  inputs: [prev.mode, btn_off, fault_condition, driver_brake, btn_cancel, v_ego, v_off, v_low, btn_set, v_set_in_range, a_prev, btn_on, self_test_ok]
  outputs: [mode]

# ===========================================================================
# B. 시간 간격
# ===========================================================================

- id: REQ-ACC-017
  title: 시간 간격 변경과 유지
  type: safety                  # R-023
  safety_goal: [SG-01]
  asil: C
  status: accepted
  verification: [test]
  iso15622: ["6.2.3.1"]
  source: ISO15622   # D-08 ②, R-011: ON과 GAP이 같은 주기이면 prev.mode = OFF 이므로 GAP 무시
  text: >
    REQ-ACC-035가 적용되지 않는 주기에, 시스템은 prev.mode가 STANDBY 또는 ACTIVE이고 btn_gap이 true이면
    time_gap = gap_next(prev.time_gap) 을, 그 밖에는 time_gap = prev.time_gap 을 출력해야 한다.
  inputs: [prev.mode, btn_gap, prev.time_gap, gap_next]
  outputs: [time_gap]

- id: REQ-ACC-035
  title: ON 시 시간 간격 초기화
  type: safety
  safety_goal: [SG-01]
  asil: C
  status: accepted
  verification: [test]
  iso15622: ["6.3.1.8 (꺼짐 후 시간 간격 기본값 1.5 s 이상)"]
  source: ISO15622   # R-012로 REQ-ACC-017에서 분리, D-08 보강
  text: >
    REQ-ACC-001에 따라 STANDBY로 전환하는 주기에, 시스템은 btn_gap과 관계없이 time_gap = 1.5 를 출력해야 한다.
  inputs: [prev.mode, btn_on, btn_off, self_test_ok, btn_gap]
  outputs: [time_gap]

# ===========================================================================
# C. 제어 법칙 (D-06 ②) — 018·019·021은 변화율·절대 한계가 걸리지 않는 비포화 시나리오로 검증 (R-014)
# ===========================================================================

- id: REQ-ACC-018
  title: 속도 제어 가속도
  type: safety                  # R-023
  safety_goal: [SG-02]
  asil: C
  status: accepted
  verification: [test]
  iso15622: ["3 용어(설정 속도는 최대 요구 속도)", "6.1"]
  source: design   # CK-h 예외 근거: D-06 ②(모드 판정 검증 가능성), ISO 26262-8 표 1 각주 d
  text: >
    mode가 ACTIVE이면, 시스템은 a_speed = K_v × (v_set − v_ego) 를 REQ-ACC-012와 REQ-ACC-021의 입력으로 사용해야 한다.
  inputs: [mode, v_set, v_ego, K_v]
  outputs: [target_accel, mode]

- id: REQ-ACC-019
  title: 간격 제어 가속도
  type: safety                  # R-023
  safety_goal: [SG-01]
  asil: C
  status: accepted
  verification: [test]
  iso15622: ["6.2.3.1", "6.4 (근거리 검지·거리 미상)"]
  source: design   # CK-h 예외 근거: D-06 ②. R-012: 거리 무효 시 0.0은 REQ-ACC-020에서 이동
  text: >
    mode가 ACTIVE이면, 시스템은 다음 a_gap을 REQ-ACC-012와 REQ-ACC-021의 입력으로 사용해야 한다.
    lead_detected가 false이면 a_gap = +∞.
    lead_detected가 true이고 range_valid가 false이면 a_gap = 0.0.
    lead_detected와 range_valid가 모두 true이면 a_gap = K_d × (c − d_des) + K_r × dv (d_des는 이번 주기 time_gap 사용).
  inputs: [mode, lead_detected, range_valid, c, dv, v_ego, time_gap, d_des, c_min, K_d, K_r]
  outputs: [target_accel, mode]

- id: REQ-ACC-020
  title: 거리를 모르는 선행차가 있으면 가속 금지
  type: safety
  safety_goal: [SG-02]
  asil: C
  status: accepted
  verification: [test]
  iso15622: ["6.4 (d₀~d₁에서 검지되고 거리를 모르면 자동 가속 금지)"]
  source: ISO15622   # D-17 ①, D-24
  text: >
    mode가 ACTIVE이고 lead_detected가 true이고 range_valid가 false이면, 시스템은 target_accel ≤ 0.0 을 출력해야 한다.
  inputs: [mode, lead_detected, range_valid]
  outputs: [target_accel]

- id: REQ-ACC-021
  title: 두 제어 중 낮은 쪽 선택
  type: safety
  safety_goal: [SG-01, SG-02]
  asil: C
  status: accepted
  verification: [test]
  iso15622: ["6.1 (더 낮은 속도로 자동 제어 — 이 식은 그 설계 구현, D-06 보강)"]
  source: ISO15622   # R-012: 저속 제한은 REQ-ACC-011로 이동. R-020: 차량 수준 행위 검증은 범위 밖, 위협 요인으로 기록 (결정 005)
  text: >
    mode가 ACTIVE이면, 시스템은 a_cmd = min(a_speed, a_gap) 를 REQ-ACC-022의 기본 계산값으로 사용해야 한다.
  inputs: [mode, a_speed, a_gap]
  outputs: [target_accel]

- id: REQ-ACC-022
  title: 활성 상태 출력 계산 순서
  type: safety
  safety_goal: [SG-02, SG-04]
  asil: C
  status: accepted
  verification: [test]
  iso15622: ["6.4"]
  source: design   # A1 공통 원칙 2: 기본 계산 → 가속 금지 → 변화율 제한 → 절대 한계
  text: >
    mode가 ACTIVE이고 accel_override가 false이고 imminent가 아니면, 시스템은 다음 a_k를 출력해야 한다.
    a_lim = accel_inhibit이면 min(a_cmd, 0.0), 아니면 a_cmd.
    a_k = clamp(clamp(a_lim, a_ref − da_max, a_ref + da_max), −D_max, A_max).
    즉 가속 금지를 먼저, 변화율 제한을 다음에, 절대 범위 제한을 마지막에 적용한다.
  inputs: [mode, accel_override, imminent, accel_inhibit, a_cmd, a_prev, a_ref, v_ego, da_max, D_max, A_max]
  outputs: [target_accel]

# ===========================================================================
# D. 가감속 한계 (ISO 15622 6.4) — 명령 수준 파생 한계 (R-019, D-10·D-22 보강)
# ===========================================================================

- id: REQ-ACC-023
  title: 최대 가속 한계
  type: safety
  safety_goal: [SG-02]
  asil: C
  status: accepted
  verification: [test, analysis]   # R-015, R-019
  iso15622: ["6.4 (평균 자동 가속도 2초 평균: 20 m/s 이상 2, 5 m/s 이하 4 — 명령 순간값으로 파생)"]
  source: ISO15622   # D-09 ②, D-10 ①, D-22 ①, R-002(무효 속도 상수), R-003(모든 경로의 마지막 단계)
  text: >
    시스템은 모든 모드와 모든 입력에서 target_accel ≤ A_max 를 만족해야 한다.
  inputs: [v_ego, v_ego_valid, A_max]
  outputs: [target_accel]

- id: REQ-ACC-024
  title: 최대 감속 한계
  type: safety
  safety_goal: [SG-04]
  asil: C
  status: accepted
  verification: [test, analysis]   # R-015, R-019
  iso15622: ["6.4 (평균 자동 감속도 2초 평균: 20 m/s 이상 3.5, 5 m/s 이하 5 — 명령 순간값으로 파생)"]
  source: ISO15622   # R-002, R-003
  text: >
    시스템은 모든 모드와 모든 입력에서 target_accel ≥ −D_max 를 만족해야 한다.
  inputs: [v_ego, v_ego_valid, D_max]
  outputs: [target_accel]

- id: REQ-ACC-025
  title: 주기당 가속도 변화의 허용 구간
  type: safety
  safety_goal: [SG-04]
  asil: C
  status: accepted
  verification: [test, analysis]   # R-016, R-019
  iso15622: ["6.4 (네거티브 저크 1초 평균: 20 m/s 이상 2.5, 5 m/s 이하 5 — 명령 순간값으로 파생)"]
  source: ISO15622   # 양의 방향은 D-11 ①(편의)로 같은 한계 적용. 기준점 a_ref는 D-24
  text: >
    mode가 ACTIVE이고 accel_override가 false이면, 시스템은 다음 허용 구간 I에 대해 target_accel을 정해야 한다.
    U = accel_inhibit이면 min(A_max, 0.0), 아니면 A_max.
    I = [a_ref − da_max, a_ref + da_max] ∩ [−D_max, U].
    I가 비어 있지 않으면 target_accel ∈ I (허용오차 tolerance).
    I가 비어 있으면 target_accel = clamp(a_ref, −D_max, U) (a_ref에 가장 가까운 한계값).
  inputs: [mode, accel_override, accel_inhibit, a_prev, a_ref, v_ego, da_max, D_max, A_max]
  outputs: [target_accel]

- id: REQ-ACC-036
  title: 선행차가 없을 때 의도하지 않은 감속 금지
  type: safety
  safety_goal: [SG-04]
  asil: C
  status: accepted
  verification: [test, analysis]
  iso15622: []
  source: design   # C-2: SG-04 "의도하지 않은 감속"을 다루는 요구사항
  text: >
    mode가 ACTIVE이고 lead_detected가 false이고 v_ego ≤ v_set 이면, 시스템은
    target_accel ≥ min(a_prev, 0.0) 을 만족해야 한다 (허용오차 tolerance).
    즉 감속을 키우지 않으며, 진행 중인 제동을 줄이는 것은 허용한다.
  inputs: [mode, lead_detected, v_ego, v_set, a_prev]
  outputs: [target_accel]

# ===========================================================================
# E. 비활성 상태와 제동 점진 해제
# ===========================================================================

- id: REQ-ACC-026
  title: 비활성 상태의 가속도
  type: safety
  safety_goal: [SG-02, SG-06]
  asil: C
  status: accepted
  verification: [test, analysis]
  iso15622: ["3 용어(ACC 대기: 종방향 제어 없음)"]
  source: ISO15622   # R-012: OFF이면 항상 0(OFF는 releasing이 될 수 없음). 001·002·003·004·007·008의 0 출력을 이 요구사항이 담당
  text: >
    mode가 OFF, STANDBY, FAULT 중 하나이고 releasing이 아니면, 시스템은 target_accel = 0.0 을 출력해야 한다.
  inputs: [mode, releasing, prev.mode, a_prev, system_exit]
  outputs: [target_accel]

- id: REQ-ACC-027
  title: 시스템 주도 종료 시 제동 점진 해제
  type: safety
  safety_goal: [SG-05, SG-02]
  asil: C
  status: accepted
  verification: [test]
  iso15622: ["6.6 표 2 1행(엔진 고장: 제동 유지 권고 — 의도적 차이, D-15 보강)", "6.6 표 2 3행(센서 고장: 마지막 유효 제동 명령에서 시작, 갑작스러운 해제 금지)"]
  source: ISO15622   # D-15 ①, R-003(절대 한계 마지막)
  text: >
    releasing이고 REQ-ACC-028, REQ-ACC-029가 적용되지 않으면, 시스템은 a_k = clamp(r, −D_max, A_max) 를 출력해야 한다.
    r = a_prev > 0 이면 0.0, a_prev ≤ 0 이면 min(0.0, a_prev + da_max).
  inputs: [releasing, system_exit, prev.mode, mode, a_prev, v_ego, da_max, D_max, A_max]
  outputs: [target_accel]

- id: REQ-ACC-028
  title: 운전자 개입 시 점진 해제 즉시 종료
  type: safety
  safety_goal: [SG-03]
  asil: C
  status: accepted
  verification: [test]
  iso15622: ["6.6 표 2 3행(제동 장치, 가속 페달, ACC 꺼짐 스위치 개입 후 즉시 종료)"]
  source: ISO15622   # R-021: btn_cancel은 운전자의 명시적 개입으로 프로젝트에서 추가. btn_off는 REQ-ACC-004 → 026
  text: >
    releasing이고 driver_brake, accel_override, btn_cancel 중 하나라도 true이면, 시스템은 같은 주기에
    target_accel = 0.0 을 출력해야 한다.
  inputs: [releasing, driver_brake, accel_override, btn_cancel]
  outputs: [target_accel]

- id: REQ-ACC-029
  title: 제동 시스템 고장 시 즉시 정지
  type: safety
  safety_goal: [SG-05]
  asil: C
  status: accepted
  verification: [test]
  iso15622: ["6.6 표 2 2행(제동 시스템 고장: ACC 제어 정지)"]
  source: ISO15622   # R-008: 전이 후 mode 기준이므로 ACTIVE에서 제동 고장이 난 첫 주기부터 적용
  text: >
    mode가 FAULT이고 brake_fault가 true이면, 시스템은 같은 주기에 target_accel = 0.0 을 출력해야 한다.
  inputs: [mode, brake_fault]
  outputs: [target_accel]

# ===========================================================================
# F. 운전자 표시
# ===========================================================================

- id: REQ-ACC-030
  title: 고장 고지
  type: safety
  safety_goal: [SG-05]
  asil: C
  status: accepted
  verification: [test, analysis]
  iso15622: ["6.3.2", "6.6 (즉시 고지, 시스템이 꺼질 때까지 유지)"]
  source: ISO15622   # D-18 ②
  text: >
    시스템은 mode가 FAULT인 모든 주기에서 fault_indicator를 true로, 그 밖의 모든 주기에서 false로 출력해야 한다.
  inputs: [mode]
  outputs: [fault_indicator]

- id: REQ-ACC-031
  title: 자동 비활성화 고지
  type: safety
  safety_goal: [SG-05]
  asil: C
  status: accepted
  verification: [test]
  iso15622: ["6.3.2 (자동 비활성화 시 고지)"]
  source: ISO15622   # R-017. 고장 고지는 REQ-ACC-030이 담당 (R-021)
  text: >
    REQ-ACC-010이 적용된 주기를 진입 주기라 한다. 주기 n에서, 가장 최근 진입 주기 k(k ≤ n)가 있고
    n − k < notice_cycles 이고 k+1 ~ n 사이에 mode가 OFF 또는 ACTIVE인 주기가 없으면,
    시스템은 deactivation_notice를 true로 출력해야 한다. 그 밖의 모든 주기에서는 false로 출력해야 한다.
    (예: 다른 일이 없으면 k ~ k+39 은 true, k+40 은 false. 창 안에서 REQ-ACC-010이 다시 적용되면 그 주기가 새 k가 된다.
    mode가 FAULT가 되어도 세기는 계속된다.)
  inputs: [mode, prev.mode, v_ego, v_off, notice_cycles, "진입 주기 이력"]
  outputs: [deactivation_notice]

- id: REQ-ACC-032
  title: 차량 검지 표시
  type: safety                  # R-023
  safety_goal: [SG-01]
  asil: C
  status: accepted
  verification: [test, analysis]
  iso15622: ["6.3.2 (선행 차량이 적응 제어에 사용되면 차량 검지 신호 활성화)"]
  source: ISO15622   # D-06 ②. C-3(깜빡임): (a) 조치 없음 (결정 005)
  text: >
    시스템은 mode가 ACTIVE_FOLLOW인 모든 주기에서 vehicle_detected를 true로, 그 밖의 모든 주기에서 false로 출력해야 한다.
  inputs: [mode]
  outputs: [vehicle_detected]

# ===========================================================================
# G. 확장 — ISO 15622 범위 밖 (D-19)
# ===========================================================================

- id: REQ-ACC-033
  title: 운전자 인수 요청
  type: safety
  safety_goal: [SG-01]
  asil: C
  status: accepted
  verification: [test, analysis]
  iso15622: []
  source: extension   # ISO 15622는 전방 장애물 경고로의 확장을 허용함 (개요). ttc_th는 [예시]
  text: >
    시스템은 mode가 ACTIVE이고 imminent인 주기에 takeover_request를 true로, 그 밖의 모든 주기에서 false로 출력해야 한다.
  inputs: [mode, imminent, lead_detected, range_valid, c, dv, ttc_th]
  outputs: [takeover_request]

- id: REQ-ACC-034
  title: 충돌 임박 시 감속 증가
  type: safety
  safety_goal: [SG-01]
  asil: C
  status: accepted
  verification: [test]
  iso15622: []
  source: extension   # D-19 보강(R-025: 033만으로는 운전자 반응 시간 동안 접근이 계속됨), R-004, D-24. 세부 모드는 REQ-ACC-012
  text: >
    mode가 ACTIVE이고 imminent이고 accel_override가 false이면, 시스템은
    a_k = clamp(min(a_prev, 0.0) − da_max, −D_max, A_max) 를 출력해야 한다.
  inputs: [mode, imminent, accel_override, a_prev, v_ego, da_max, D_max, A_max]
  outputs: [target_accel]

# ===========================================================================
# 설계 제약 (요구사항이 아님 — 코드 검토 항목, verification: review)
# ===========================================================================
design_constraints:
  - id: DC-01
    verification: [review]
    text: 핵심 로직은 순수 함수 acc_step(prev, in, next) 하나로 구현한다. 같은 prev와 in이면 항상 같은 출력과 next를 낸다.
  - id: DC-02
    verification: [review]
    text: 전역 변수와 동적 메모리를 쓰지 않는다.
  - id: DC-03
    verification: [review]
    text: >
      (결정 004) 요구사항 하나의 판단 로직(조건 판정, 계산)은 가능하면 독립된 static 함수 하나로 두고,
      함수 정의 바로 위에 /* @implements REQ-ACC-NNN */ 태그를 단다 (형식: docs/interfaces.md C2).
      안전 요구사항은 가능하면 함수와 1:1로 둔다. 1:N 함수는 결과 기록(C4)에 그 사실을 표시한다.
      acc_step은 이 함수들을 호출해 조합만 하며 특정 요구사항 태그를 달지 않는다.
      예외: 조합 순서 자체가 요구사항인 REQ-ACC-016(우선순위)과 REQ-ACC-022(출력 계산 순서)는 조합하는 함수에 태그를 단다.
      절대 한계(REQ-ACC-023, 024)는 모든 출력 경로가 마지막에 거치는 함수 하나에 구현하고 그 함수에 태그를 단다 (R-015).
      요구사항 판단 로직이 아닌 보조 함수(lin, clamp 등)에는 태그를 달지 않는다.
  - id: DC-04
    verification: [review]
    text: >
      상태(AccState)는 요구사항 판정에 필요한 직전 값을 가진다. 최소한 mode, target_accel(a_prev), time_gap,
      자동 비활성화 고지의 남은 주기 수를 가진다. 점진 해제 여부는 definitions.terms.releasing에 따라 mode와 a_prev로
      정해지므로 별도 필드는 선택이다 (가지면 releasing 정의와 항상 일치해야 한다).
  - id: DC-05
    verification: [review]
    text: >
      실수 범위 검사는 NaN이 거짓이 되는 형태(x >= lo && x <= hi)로 쓴다. 부정형 !(x < lo || x > hi)는 NaN을 통과시킨다.

# ===========================================================================
# 범위 밖 (가정으로 처리 — docs/hazard-analysis.md 2.4절)
# ===========================================================================
out_of_scope:
  - {iso15622: "6.1 FSRA 조항, 6.2.4", reason: "LSRA-2 선택 (D-01)"}
  - {iso15622: "6.2.2", reason: "정지 물체 비대응, 매뉴얼 고지 (D-03, HARA SL-01)"}
  - {iso15622: "6.2.3.2, 6.2.3.3, 6.2.3.4", reason: "센서 계층 책임 (A-03)"}
  - {iso15622: "6.3.1.1", reason: "설정 속도 선택은 HMI 책임 (D-04, A-07)"}
  - {iso15622: "6.3.1.3, 6.3.1.5, 6.3.1.6, 6.5", reason: "제동 시스템 책임 (A-06, D-20)"}
  - {iso15622: "6.3.1.7", reason: "시간 간격 자동 조정 기능 없음"}
  - {iso15622: "6.3.1.9", reason: "고정 속도 크루즈 기능 없음"}
  - {iso15622: "6.3.1.10, 6.3.1.11", reason: "선택 사항 / LSRA-1 전용"}
  - {iso15622: "6.3.2 활성 상태·설정 속도 표시", reason: "HMI가 mode 출력과 v_set으로 표시한다. 제어기는 새 출력을 만들지 않는다 (A-07, R-022)"}
  - {iso15622: "6.4 근거리 목표 소실 후 제동 유지 (권고)", reason: "필수 조항만 구현 (D-17 ①)"}
  - {iso15622: "6.6 표 2 4행 (ACC 제어기 고장)", reason: "제어기 자기 진단은 범위 밖 (D-14)"}
  - {iso15622: "7", reason: "차량 시험 절차. 차량 실제 가속도의 평균 한계 검증 포함 (R-019)"}
```

# 작업

대상 요구사항: **REQ-ACC-031** (위 요구사항 문서의 `id: REQ-ACC-031` 항목)

이 요구사항을 검증하는 시나리오를 **서로 다른 5개** 만든다.
- `target`은 `"acc"`, `origin`은 `"ai"`로 쓴다.
- `verifies`에는 REQ-ACC-031를 반드시 넣는다.
- 시나리오마다 다른 상황(경계값, 조건의 성립·불성립, 다른 진입 경로 등)을 다룬다.
- 응답은 `{"scenarios": [ ... ]}` 형태의 JSON 객체 하나이며, 배열 길이는 5이다.

