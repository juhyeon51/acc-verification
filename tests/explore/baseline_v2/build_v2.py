"""탐색적 분석: 기준 테스트 v2 (004·007 보완본) — 봉인 후, RQ1 비교에 쓰지 않음

목적: "이벤트 전 상태도 검사하라"는 교훈을 적용하면 004·007의 검출력이 오르는지 확인한다.
원본: tests/baseline/acc/baseline_scenarios.py (봉인, 수정하지 않음)
바꾼 것 (원본 시나리오의 입력 순서와 기존 기대값은 그대로):
  - 준비 단계에 mode 검사 추가: ON 뒤 STANDBY, SET 뒤 ACTIVE_SPEED, 고장 입력 뒤 FAULT
    (값의 근거는 원본에서 학생이 확정한 004·005-01·013-01)
  - 007-01, 007-02: 브레이크 전에 "아무 입력 없이 1주기, ACTIVE_SPEED 유지" 단계 추가 (M0030 대응)
ID는 원본과 겹치지 않게 BL2- 접두어를 쓴다.
"""
import importlib.util
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, ROOT)

# 봉인된 원본에서 표기 도우미와 DEFAULTS만 가져온다 (원본 파일은 읽기만 함)
spec = importlib.util.spec_from_file_location(
    "baseline_sealed", os.path.join(ROOT, "tests", "baseline", "acc", "baseline_scenarios.py"))
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
S, eq, DEFAULTS = base.S, base.eq, base.DEFAULTS

STANDBY, ACTIVE, OFF, FAULT = eq("STANDBY"), eq("ACTIVE_SPEED"), eq("OFF"), eq("FAULT")


def to_standby_checked(**inputs):
    return [S(btn_on=True, expect={"mode": STANDBY}, **inputs)]


def to_active_checked(**inputs):
    return [S(btn_on=True, expect={"mode": STANDBY}, **inputs),
            S(btn_set=True, expect={"mode": ACTIVE})]


HOLD = S(expect={"mode": ACTIVE})          # 이벤트 없이 1주기: ACTIVE 유지 (016)

SCENARIOS = []


def scenario(sid, req, title, steps):
    SCENARIOS.append({"id": sid, "verifies": [req], "title": title, "steps": steps})


# ---------------------------------------------------------------- REQ-ACC-004 (원본 BL-004-01~03)
scenario("BL2-004-01", "REQ-ACC-004", "[v2] ACTIVE에서 OFF 버튼 (준비 단계 검사)",
    to_active_checked() + [S(btn_off=True, expect={"mode": OFF})])
scenario("BL2-004-02", "REQ-ACC-004", "[v2] FAULT에서 OFF 버튼 (준비 단계 검사)",
    to_standby_checked() + [S(sensor_valid=False, expect={"mode": FAULT}),
                            S(btn_off=True, expect={"mode": OFF})])
scenario("BL2-004-03", "REQ-ACC-004", "[v2] OFF 버튼 + 브레이크 + 엔진 고장 동시 (준비 단계 검사)",
    to_active_checked() + [S(btn_off=True, driver_brake=True, engine_fault=True, expect={"mode": OFF})])

# ---------------------------------------------------------------- REQ-ACC-007 (원본 BL-007-01~03)
scenario("BL2-007-01", "REQ-ACC-007", "[v2] ACTIVE에서 브레이크 (준비 단계 + 유지 주기 검사)",
    to_active_checked() + [HOLD, S(driver_brake=True, expect={"mode": STANDBY})])
scenario("BL2-007-02", "REQ-ACC-007", "[v2] 브레이크 + 가속 오버라이드 동시 (준비 단계 + 유지 주기 검사)",
    to_active_checked() + [HOLD, S(driver_brake=True, accel_override=True, expect={"mode": STANDBY})])
scenario("BL2-007-03", "REQ-ACC-007", "[v2] STANDBY에서 브레이크 (준비 단계 검사)",
    to_standby_checked() + [S(driver_brake=True, expect={"mode": STANDBY})])


if __name__ == "__main__":
    from runner.steps_to_c1 import write_all
    out = os.path.join("tests", "explore", "baseline_v2", "scenarios")
    write_all(SCENARIOS, DEFAULTS, out_dir=out)
    print(f"{len(SCENARIOS)}개 시나리오 → {out}")
