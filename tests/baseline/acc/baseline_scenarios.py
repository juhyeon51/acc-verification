"""ACC 기준 테스트 시나리오 (12개 요구사항, 38개 시나리오)

출처 표시 (프로토콜과 포스터에 그대로 적는다):
  - 시나리오 설계(입력 순서, 검사할 출력): 코치 AI 초안. 코치는 ACC 코드를 본 적이 없고 요구사항만 보고 설계했다.
  - 기대값(TODO 자리): 학생이 requirements.yaml(req-v1.0)만 보고 계산하고 확정한다.
  - 학생은 설계도 검토해서 고쳐도 된다. 고친 곳은 주석으로 남긴다.

쓰는 법
  1. 이 파일을 tests/baseline/acc/baseline_scenarios.py에 둔다.
  2. 모든 TODO를 기대값으로 바꾼다. 표기:
       eq(x)            같다 (모드, bool)
       approx(x)        실수가 x와 같다 (허용오차 1e-6)
       le(x) / ge(x)    x 이하 / x 이상
       between(lo, hi)  lo 이상 hi 이하
     계산 근거는 그 줄 끝에 주석으로 한 줄 남긴다 (예: # da_max(20) = 2.5 × 0.05 = 0.125).
  3. TODO가 하나라도 남으면 build()가 멈춘다.
  4. runner/steps_to_c1.py(Claude Code가 만듦)가 이 목록을 C1 JSON으로 바꾼다.

시나리오 의미 (steps_to_c1.py가 따를 규칙)
  - 초기 상태는 OFF (definitions.initial_state).
  - 입력은 DEFAULTS에서 시작하고, S(...)에 적은 값은 그 뒤 주기에도 계속 유지된다(sticky).
  - 버튼(btn_on, btn_off, btn_set, btn_cancel, btn_gap)은 적은 주기에만 true다(pulse).
  - S(n=k, ...)는 같은 입력으로 k주기를 돌리고, expect는 그 k주기 모두에 적용된다.
  - expect에 없는 출력은 검사하지 않는다.
"""

TODO = "TODO"
NAN = float("nan")

def eq(x): return ("eq", x)
def approx(x): return ("approx", x)
def le(x): return ("le", x)
def ge(x): return ("ge", x)
def between(lo, hi): return ("between", lo, hi)

def S(n=1, expect=None, **inputs):
    return {"n": n, "inputs": inputs, "expect": expect or {}}

DEFAULTS = dict(
    v_ego=20.0, v_set=25.0, lead_detected=False, range_valid=True, c=50.0, dv=0.0,
    driver_brake=False, accel_override=False,
    sensor_valid=True, engine_fault=False, brake_fault=False,
)

# 공통 준비 단계: OFF → STANDBY → ACTIVE (v_ego 20, v_set 25, 선행차 없음)
def to_standby(**inputs):
    return [S(btn_on=True, **inputs)]

def to_active(**inputs):
    return [S(btn_on=True, **inputs), S(btn_set=True)]

SCENARIOS = []
def scenario(sid, req, title, steps):
    SCENARIOS.append({"id": sid, "verifies": [req], "title": title, "steps": steps})

# ---------------------------------------------------------------- REQ-ACC-004 OFF 버튼
scenario("BL-004-01", "REQ-ACC-004", "ACTIVE에서 OFF 버튼",
    to_active() + [S(btn_off=True, expect={"mode": eq("OFF")})])    # 004: prev.mode != OFF and btn_off -> OFF
scenario("BL-004-02", "REQ-ACC-004", "FAULT에서 OFF 버튼",
    to_standby() + [S(sensor_valid=False), S(btn_off=True, expect={"mode": eq("OFF")})])    # 004: prev.mode != OFF and btn_off -> OFF
scenario("BL-004-03", "REQ-ACC-004", "OFF 버튼 + 브레이크 + 엔진 고장 동시",
    to_active() + [S(btn_off=True, driver_brake=True, engine_fault=True, expect={"mode": eq("OFF")})])    # 004: prev.mode != OFF and btn_off -> OFF

# ---------------------------------------------------------------- REQ-ACC-005 SET 활성화
scenario("BL-005-01", "REQ-ACC-005", "정상 SET (선행차 없음)",
    to_standby() + [S(btn_set=True, expect={"mode": eq("ACTIVE_SPEED")})])  # prev.mode == STANDBY and btn_set and !driver_brake and !btn_cancel and v_ego > v_low and v_set_in_range and a_prev >= 0 -> !imminent and a_gap >= a_speed -> mode = ACTIVE_SPEED
scenario("BL-005-02", "REQ-ACC-005", "v_ego = v_low 정확히 (경계)",
    to_standby(v_ego=8.33) + [S(btn_set=True, expect={"mode": eq("STANDBY")})]) # !(v_ego > v_low) -> mode = prev.mode 유지
scenario("BL-005-03", "REQ-ACC-005", "v_ego = v_low + 0.01 (경계 바로 위)",
    to_standby(v_ego=8.34) + [S(btn_set=True, expect={"mode": eq("ACTIVE_SPEED")})])    # prev.mode == STANDBY and btn_set and !driver_brake and !btn_cancel and v_ego > v_low and v_set_in_range and a_prev >= 0 -> !imminent and a_gap >= a_speed -> mode = ACTIVE_SPEED

# ---------------------------------------------------------------- REQ-ACC-007 운전자 브레이크
scenario("BL-007-01", "REQ-ACC-007", "ACTIVE에서 브레이크",
    to_active() + [S(driver_brake=True, expect={"mode": eq("STANDBY")})])   # prev.mode == ACTIVE and driver_brake -> mode = STANDBY
scenario("BL-007-02", "REQ-ACC-007", "브레이크 + 가속 오버라이드 동시",
    to_active() + [S(driver_brake=True, accel_override=True, expect={"mode": eq("STANDBY")})])  # prev.mode == ACTIVE and driver_brake and accel_override -> mode = STANDBY
scenario("BL-007-03", "REQ-ACC-007", "STANDBY에서 브레이크 (해당 없음)",
    to_standby() + [S(driver_brake=True, expect={"mode": eq("STANDBY")})])  # mode = prev.mode

# ---------------------------------------------------------------- REQ-ACC-010 저속 해제
scenario("BL-010-01", "REQ-ACC-010", "v_ego가 v_off 아래로",
    to_active() + [S(v_ego=5.5, expect={"mode": eq("STANDBY")})])   # prev.mode == ACTIVE and v_ego < v_off -> mode = STANDBY
scenario("BL-010-02", "REQ-ACC-010", "v_ego = v_off 정확히 (경계)",
    to_active() + [S(v_ego=5.56, expect={"mode": eq("ACTIVE_SPEED")})]) # !(v_ego < v_off) -> (012) !imminent and !(a_gap < a_speed) -> mode = ACTIVE_SPEED
scenario("BL-010-03", "REQ-ACC-010", "저속 + 브레이크 동시: 어느 요구사항이 적용되는가",
    to_active() + [S(v_ego=5.5, driver_brake=True,
                     expect={"mode": eq("STANDBY"), "deactivation_notice": eq(False)})]) # prev.mode == ACTIVE and driver_brake -> mode = STANDBY (031: 010 미적용 → 진입 주기 아님)

# ---------------------------------------------------------------- REQ-ACC-011 v_low 이하 가속 금지
scenario("BL-011-01", "REQ-ACC-011", "ACTIVE 중 v_ego 8.0으로 하락, 5주기",
    to_active() + [S(n=5, v_ego=8.0, expect={"target_accel": le(0.0)})])    # mode == ACTIVE and v_ego <= v_low -> target_accel <= 0.0
scenario("BL-011-02", "REQ-ACC-011", "v_ego = v_low 정확히 (경계)",
    to_active() + [S(n=3, v_ego=8.33, expect={"target_accel": le(0.0)})])   # mode == ACTIVE and v_ego <= v_low -> target_accel <= 0.0
scenario("BL-011-03", "REQ-ACC-011", "가속 중(a_prev > 0) v_low 이하로 떨어짐: 같은 주기에 ≤ 0",
    to_active(v_set=30.0) + [S(n=4), S(v_ego=8.0, expect={"target_accel": le(0.0)})])  # mode == ACTIVE and v_ego <= v_low -> target_accel <= 0.0

# ---------------------------------------------------------------- REQ-ACC-013 고장 전환
scenario("BL-013-01", "REQ-ACC-013", "ACTIVE에서 센서 무효",
    to_active() + [S(sensor_valid=False, expect={"mode": eq("FAULT")})])    # prev.mode == ACTIVE and !sensor_valid -> mode = FAULT
scenario("BL-013-02", "REQ-ACC-013", "STANDBY에서 엔진 고장",
    to_standby() + [S(engine_fault=True, expect={"mode": eq("FAULT")})])    # prev.mode == STANDBY and engine_fault -> mode = FAULT
scenario("BL-013-03", "REQ-ACC-013", "ACTIVE에서 v_ego NaN (타당성)",
    to_active() + [S(v_ego=NAN, expect={"mode": eq("FAULT")})]) # prev.mode == ACTIVE and !plausible -> mode = FAULT

# ---------------------------------------------------------------- REQ-ACC-016 우선순위
scenario("BL-016-01", "REQ-ACC-016", "브레이크 + CANCEL + 저속 동시",
    to_active() + [S(driver_brake=True, btn_cancel=True, v_ego=5.0,
                     expect={"mode": eq("STANDBY"), "deactivation_notice": eq(False)})])  # driver_brake -> prev_mode == ACTIVE -> mode = STANDBY (031: 010 미적용 → 진입 주기 아님)
scenario("BL-016-02", "REQ-ACC-016", "제동 고장 + 브레이크 동시",
    to_active() + [S(brake_fault=True, driver_brake=True, expect={"mode": eq("FAULT")})])  # brake_fault -> prev_mode == ACTIVE -> mode = FAULT
scenario("BL-016-03", "REQ-ACC-016", "OFF 버튼 + 센서 무효 동시",
    to_active() + [S(btn_off=True, sensor_valid=False, expect={"mode": eq("OFF")})]) # btn_off -> prev_mode != OFF -> mode = OFF

# ---------------------------------------------------------------- REQ-ACC-023 최대 가속
scenario("BL-023-01", "REQ-ACC-023", "v_ego 10에서 30주기 가속: 매 주기 상한 이하",
    to_active(v_ego=10.0, v_set=40.0) + [S(n=30, expect={"target_accel": le(4.0 + (2.0 - 4.0) * (10 - 5)/15)})])   # v_ego_valid -> target_accel <= 4.0 + (2.0 - 4.0)(10 - 5)/15
scenario("BL-023-02", "REQ-ACC-023", "가속 중 v_ego 10 → 20 급변",
    to_active(v_ego=10.0, v_set=40.0) + [S(n=30), S(v_ego=20.0, expect={"target_accel": le(2.0)})]) # v_ego_valid -> target_accel <= 2.0
scenario("BL-023-03", "REQ-ACC-023", "v_ego 25 (20 초과 상수 구간)에서 30주기 가속",
    to_active(v_ego=25.0, v_set=40.0) + [S(n=30, expect={"target_accel": le(2.0)})])   # v_ego_valid -> target_accel <= 2.0

# ---------------------------------------------------------------- REQ-ACC-025 변화율 허용 구간
# 전제: a_prev = 0, 026
scenario("BL-025-01", "REQ-ACC-025", "SET 주기: STANDBY(0.0)에서 출발한 허용 구간",
    [S(btn_on=True, v_set=30.0), S(btn_set=True, expect={"target_accel": between(-0.125, 0.125)})])   # mode == ACTIVE and !accel_override -> I = [0 - 2.5 * 0.05, 0 + 2.5 * 0.05] ∩ [-3.5, 2.0]
scenario("BL-025-02", "REQ-ACC-025", "가속 중 오버라이드 1주기 후: a_prev = 0.0(009)에서 출발",
    to_active(v_set=30.0) + [S(n=4), S(accel_override=True),
                             S(accel_override=False, expect={"target_accel": between(-0.125, 0.125)})])  # 오버라이드 직후 a_prev = 0, da_max(20) = 2.5 × 0.05 = 0.125.
scenario("BL-025-03", "REQ-ACC-025", "오버라이드 다음 주기, v_low 이하 + 가까운 선행차: 아래쪽 변화율 제한",
    to_active(v_set=30.0) + [S(n=4), S(accel_override=True),
                             S(accel_override=False, v_ego=8.0, lead_detected=True, range_valid=True,
                               c=5.0, dv=-1.0, expect={"target_accel": between(-0.225, 0.0)})])  # a_prev = 0, da_max(8) = 4.5 × 0.05 = 0.225이며 저속 가속 금지로 상한은 0.
# 전제: 30주기 뒤 a_prev = A_max(10) (022·023으로 가속이 상한에 도달)
scenario("BL-025-04", "REQ-ACC-025", "허용 구간이 빈 경우: 가속 중 v_ego 10 → 20 급변",
    to_active(v_ego=10.0, v_set=40.0) + [S(n=30),
                                         S(v_ego=20.0, expect={"target_accel": approx(2.0)})])  # a_prev = 10/3이므로 a_prev − 0.125 > A_max(20) = 2. 빈 교집합에서는 상한 2를 출력.

# ---------------------------------------------------------------- REQ-ACC-027 점진 해제
# 감속 만들기: c 15, dv -2, v_ego 20 → 간격 제어가 음수 가속도를 요구 (TTC 7.5라 충돌 임박 아님)
FOLLOW_CLOSE = dict(lead_detected=True, range_valid=True, c=15.0, dv=-2.0)
scenario("BL-027-01", "REQ-ACC-027", "감속 중 센서 고장: 매 주기 해제 값",
    to_active() + [S(n=10, **FOLLOW_CLOSE),
                   S(sensor_valid=False, expect={"mode": eq("FAULT"), "target_accel": approx(-1.0)}),  # 센서 고장으로 FAULT 진입. 추종 10주기 뒤 a_prev = 0.125 − 10 × 0.125 = −1.125에서 0.125만큼 해제.
                   S(expect={"target_accel": approx(-0.875)}),  # 해제 2주기째에는 −1.0 + 0.125 = −0.875.
                   S(expect={"target_accel": approx(-0.75)})])  # 해제 3주기째에는 −0.875 + 0.125 = −0.75.
scenario("BL-027-02", "REQ-ACC-027", "가속 중(a_prev > 0) 센서 고장",
    to_active(v_set=30.0) + [S(n=4), S(sensor_valid=False, expect={"target_accel": approx(0.0)})])  # SET과 추가 4주기로 a_prev = 5 × 0.125 = 0.625 > 0이므로 고장 진입 즉시 0.
scenario("BL-027-03", "REQ-ACC-027", "해제 중 센서가 회복돼도 FAULT 유지, 해제 계속",
    to_active() + [S(n=10, **FOLLOW_CLOSE), S(sensor_valid=False),
                   S(sensor_valid=True, expect={"mode": eq("FAULT"), "target_accel": approx(-0.875)})])  # OFF 버튼이 없어 회복 후에도 FAULT 유지. 고장 첫 주기 −1.0에서 0.125만큼 더 해제.
# 전제: −4.5는 034로 포화된 값
scenario("BL-027-04", "REQ-ACC-027", "큰 감속 중 속도 상승과 고장: 해제 값에 절대 한계",
    to_active(v_ego=10.0)
    + [S(n=30, lead_detected=True, range_valid=True, c=10.0, dv=-10.0),
       S(sensor_valid=False, v_ego=20.0, expect={"mode": eq("FAULT"), "target_accel": approx(-3.5)})])  # 센서 고장으로 FAULT 진입. −4.5 + 0.125 = −4.375에 현재 속도의 하한 −3.5 적용.

# ---------------------------------------------------------------- REQ-ACC-031 자동 비활성화 고지
scenario("BL-031-01", "REQ-ACC-031", "저속 해제 후 40주기 true, 41번째 false",
    to_active() + [S(n=40, v_ego=5.5, expect={"deactivation_notice": eq(True)}),  # 5.5 < 5.56으로 저속 해제. 진입 주기 k부터 k+39까지 40주기 모두 고지.
                   S(expect={"deactivation_notice": eq(False)})])  # k+40에서는 진입 후 경과 주기 수가 40에 도달해 고지 종료.
scenario("BL-031-02", "REQ-ACC-031", "고지 중 OFF 버튼",
    to_active() + [S(n=5, v_ego=5.5), S(btn_off=True, expect={"deactivation_notice": eq(False)})])  # 고지 기간 중 OFF에 진입하면 그 주기부터 고지 종료.
scenario("BL-031-03", "REQ-ACC-031", "고지 중 재활성화 후 다시 저속 해제",
    to_active() + [S(n=5, v_ego=5.5), S(v_ego=20.0, btn_set=True, expect={"mode": eq("ACTIVE_SPEED"), "deactivation_notice": eq(False)}),  # 20 m/s에서 SET 조건 충족. 선행차가 없어 ACTIVE_SPEED가 되고 기존 고지는 종료.
                   S(v_ego=5.5, expect={"deactivation_notice": eq(True)})])  # 재활성화 직후 5.5 < 5.56으로 다시 저속 해제되어 새 고지 시작.

# ---------------------------------------------------------------- REQ-ACC-034 충돌 임박 감속
# 전제: SET 주기 출력 >= 0
scenario("BL-034-01", "REQ-ACC-034", "TTC 1 s (c 10, dv -10)",
    to_active() + [S(lead_detected=True, range_valid=True, c=10.0, dv=-10.0, expect={"target_accel": approx(-0.125)})])   # mode == ACTIVE and imminent and !accel_override -> clamp(0.0 - 2.5 * 0.05, -3.5, 2.0)
scenario("BL-034-02", "REQ-ACC-034", "TTC = 2.5 s 정확히: 충돌 임박 아님 (022 식과 구분)",
    to_active() + [S(lead_detected=True, range_valid=True, c=25.0, dv=-10.0, expect={"target_accel": approx(0.0)})])  # TTC = 2.5라 일반 제어 적용. a_cmd = 0.2 × (25 − 30) + 0.6 × (−10) = −7을 [0, 0.25]로 제한.
scenario("BL-034-03", "REQ-ACC-034", "충돌 임박 + 가속 오버라이드",
    to_active() + [S(lead_detected=True, range_valid=True, c=10.0, dv=-10.0, accel_override=True,
                     expect={"target_accel": approx(0.0)})])   # mode == ACTIVE and accel_overide -> target_accel = 0.0


def build():
    left = [(s["id"], k) for s in SCENARIOS for st in s["steps"] for k, v in st["expect"].items() if v == TODO]
    if left:
        raise SystemExit(f"TODO가 {len(left)}개 남았습니다. 예: {left[:5]}")
    from runner.steps_to_c1 import write_all          # Claude Code가 만드는 변환기
    write_all(SCENARIOS, DEFAULTS, out_dir="tests/baseline/acc/scenarios")

if __name__ == "__main__":
    build()
