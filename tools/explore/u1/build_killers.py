"""Write the U1 gap-candidate scenarios (C1 scenario/1) to tests/explore/u1_killers/.

Post-seal exploration (docs/protocol.md 7). Not used for RQ1.
Every expected value below is computed from requirements/requirements.yaml (req-v1.0);
nothing is copied from an implementation run. Derivations are in the comments.

Limits used (definitions.limits, lin(v, y5, y20)):
  v_ego = 20.0 (>= 20): A_max = 2.0, D_max = 3.5, J_max = 2.5, da_max = J_max * T = 0.125
  v_ego =  5.0 (<= 5) : A_max = 4.0, D_max = 5.0, J_max = 5.0, da_max = 0.25
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import KILLERS  # noqa: E402

DEFAULTS = {
    "v_ego": 20.0, "v_set": 25.0, "lead_detected": False, "range_valid": True,
    "c": 50.0, "dv": 0.0, "driver_brake": False, "accel_override": False,
    "btn_on": False, "btn_off": False, "btn_set": False, "btn_cancel": False,
    "btn_gap": False, "sensor_valid": True, "engine_fault": False, "brake_fault": False,
}


def mode(name, req, note=None):
    c = {"out": "mode", "eq": name, "req": req}
    if note:
        c["note"] = note
    return c


def accel(op, value, req, note=None):
    c = {"out": "target_accel", op: value, "req": req}
    if note:
        c["note"] = note
    return c


def scenario(sid, title, verifies, mutant, kills, steps, defaults=None):
    return {
        "format": "scenario/1",
        "id": sid,
        "title": title,
        "target": "acc",
        "verifies": verifies,
        "origin": "human",
        "meta": {
            "mutant": mutant,
            "purpose": "post-seal exploration U1 (results/explore/u1/); not used for RQ1",
            "author": "Claude Code; expectations computed from requirements text "
                      "(tools/explore/u1/build_killers.py comments); student review pending",
            "kills": kills,
        },
        "defaults": {**DEFAULTS, **(defaults or {})},
        "steps": steps,
    }


# Common preparation: OFF -> STANDBY -> ACTIVE_SPEED at v_ego 20, v_set 25, no lead.
#  c0 ON : prev OFF, btn_on, !btn_off, self_test_ok (sensor ok, no faults, v_ego valid,
#          lead false) -> STANDBY (001).
#  c1 SET: prev STANDBY, btn_set, no brake/cancel, 20 > v_low, v_set 25 in range,
#          a_prev = 0 >= 0 -> ACTIVE (005). Sub-mode (012): not imminent, a_gap = +inf
#          (019, no lead), a_speed = 0.4*(25-20) = 2.0, a_gap < a_speed false -> ACTIVE_SPEED.
#  hold  : no transition condition (no off, no fault: prev ACTIVE needs v_set in range = yes,
#          no brake/cancel, 20 >= v_off) -> ACTIVE held (016), ACTIVE_SPEED (012).
def prep_active(hold=3):
    return [
        {"note": "ON (precondition, 001)", "pulse": {"btn_on": True},
         "expect": [mode("STANDBY", "REQ-ACC-001", "precondition")]},
        {"note": "SET (precondition, 005/012)", "pulse": {"btn_set": True},
         "expect": [mode("ACTIVE_SPEED", "REQ-ACC-005", "precondition; sub-mode by 012")]},
        {"note": "ACTIVE held, no condition (016)", "repeat": hold,
         "expect": [mode("ACTIVE_SPEED", "REQ-ACC-016", "no transition condition -> hold; sub-mode by 012")]},
    ]


def m0087_brake_only():
    # Target cycle: prev ACTIVE, driver_brake = true and nothing else.
    # Higher-priority conditions absent: btn_off false; fault_condition false (sensor ok,
    # no faults, plausible: v_ego 20 valid, no lead, prev ACTIVE -> v_set 25 in range).
    # Lower ones (CANCEL false, 20 >= v_off) are irrelevant: brake is the highest -> 016
    # applies it alone -> STANDBY in the same cycle (via 007).
    # Next cycles: prev STANDBY, brake released, no condition -> STANDBY held (016).
    steps = prep_active() + [
        {"note": "driver_brake only, from ACTIVE", "in": {"driver_brake": True},
         "expect": [mode("STANDBY", "REQ-ACC-016", "highest condition = driver brake -> STANDBY same cycle")]},
        {"note": "brake released, STANDBY held", "in": {"driver_brake": False}, "repeat": 2,
         "expect": [mode("STANDBY", "REQ-ACC-016", "no condition -> hold prev.mode")]},
    ]
    return scenario("U1-M0087-01", "[U1] ACTIVE에서 driver_brake만 true -> 같은 주기 STANDBY",
                    ["REQ-ACC-016"], "M0087",
                    "fault_hold || brake -> &&: brake rule skipped unless FAULT hold, ACTIVE kept", steps)


def m0088_cancel_only():
    # Target cycle: prev ACTIVE, btn_cancel pulse only. No off, no fault (as above),
    # no brake -> highest = CANCEL -> STANDBY same cycle (016, via 008).
    steps = prep_active() + [
        {"note": "btn_cancel only, from ACTIVE", "pulse": {"btn_cancel": True},
         "expect": [mode("STANDBY", "REQ-ACC-016", "highest condition = CANCEL -> STANDBY same cycle")]},
        {"note": "STANDBY held", "repeat": 2,
         "expect": [mode("STANDBY", "REQ-ACC-016", "no condition -> hold prev.mode")]},
    ]
    return scenario("U1-M0088-01", "[U1] ACTIVE에서 btn_cancel만 true -> 같은 주기 STANDBY",
                    ["REQ-ACC-016"], "M0088",
                    "brake || cancel -> &&: brake-only or cancel-only ignored, ACTIVE kept", steps)


def m0088_brake_only():
    # Same target cycle as m0087_brake_only, but the pedal stays pressed for 3 cycles:
    #  1st: prev ACTIVE, brake highest -> STANDBY (016).
    #  2nd, 3rd: prev STANDBY, brake (no SET) -> no transition -> STANDBY held (016; the
    #  state table lists driver_brake under STANDBY "그 밖" -> STANDBY).
    steps = prep_active() + [
        {"note": "driver_brake only, from ACTIVE (first cycle)", "in": {"driver_brake": True},
         "expect": [mode("STANDBY", "REQ-ACC-016", "highest condition = driver brake -> STANDBY same cycle")]},
        {"note": "brake kept, STANDBY held", "repeat": 2,
         "expect": [mode("STANDBY", "REQ-ACC-016", "prev STANDBY, no SET -> hold")]},
    ]
    return scenario("U1-M0088-02", "[U1] ACTIVE에서 driver_brake만 true(유지) -> 같은 주기 STANDBY",
                    ["REQ-ACC-016"], "M0088",
                    "brake || cancel -> &&: brake-only ignored, ACTIVE kept", steps)


def m0144_inhibit_from_accel():
    # v_set 40 (in range), v_ego 20: a_speed = 0.4*(40-20) = 8.0, a_gap = +inf, a_cmd = 8.0.
    # Preparation (precondition from 022, not judged as 025):
    #  SET cycle: a_ref = a_prev = 0 (no inhibit), a_k = clamp(clamp(8, -0.125, 0.125), -3.5, 2.0)
    #  = 0.125; every following cycle +0.125 (still far below a_cmd and A_max 2.0).
    #  After SET + 7 cycles: 8 * 0.125 = 1.0  (> da_max = 0.125).
    # Target cycle: lead_detected = true, range_valid = false.
    #  Mode: no fault (plausible (2) only when range_valid), no other condition -> ACTIVE (016);
    #  012: not imminent (needs range_valid), a_gap = 0.0 (019) < a_speed 8.0 -> ACTIVE_FOLLOW.
    #  025 applies (ACTIVE, no override): accel_inhibit (lead and not range_valid) ->
    #  U = min(A_max, 0) = min(2.0, 0) = 0.0; a_ref = min(a_prev, 0) = min(1.0, 0) = 0.0;
    #  I = [0 - 0.125, 0 + 0.125] ∩ [-3.5, 0.0] = [-0.125, 0.0] (non-empty) -> target_accel ∈ I.
    steps = [
        {"note": "ON (precondition, 001)", "pulse": {"btn_on": True},
         "expect": [mode("STANDBY", "REQ-ACC-001", "precondition")]},
        {"note": "SET (precondition, 005/012/022)", "pulse": {"btn_set": True},
         "expect": [mode("ACTIVE_SPEED", "REQ-ACC-005", "precondition; a_gap=+inf >= a_speed=8 -> SPEED (012)"),
                    accel("eq", 0.125, "REQ-ACC-022", "precondition: clamp(8, 0-0.125, 0+0.125) = 0.125")]},
        {"note": "accelerate to a_prev = 1.0 (precondition, 022)", "repeat": 7,
         "expect": [mode("ACTIVE_SPEED", "REQ-ACC-016", "hold; sub-mode by 012")],
         "expect_last": [accel("eq", 1.0, "REQ-ACC-022", "precondition: 8 cycles of +0.125 from 0")]},
        {"note": "first cycle with lead_detected and not range_valid",
         "in": {"lead_detected": True, "range_valid": False},
         "expect": [mode("ACTIVE_FOLLOW", "REQ-ACC-012", "precondition: ACTIVE kept (016), a_gap 0 < a_speed 8"),
                    accel("in", [-0.125, 0.0], "REQ-ACC-025",
                          "accel_inhibit: U = min(2.0, 0) = 0, a_ref = min(1.0, 0) = 0, I = [-0.125, 0]")]},
    ]
    return scenario("U1-M0144-01", "[U1] a_prev 1.0 가속 중 거리 불명 선행차 첫 주기 -> 025 구간 [-0.125, 0]",
                    ["REQ-ACC-025"], "M0144",
                    "a_ref = min(a_prev, 0.0) -> min(a_prev, 1.0): positive lower bound under inhibit", steps,
                    defaults={"v_set": 40.0})


def m0165_off_during_release():
    # v_set 10 (in range), v_ego 20: a_speed = 0.4*(10-20) = -4.0, a_gap = +inf, a_cmd = -4.0.
    # Preparation (022): SET cycle clamp(-4, -0.125, 0.125) = -0.125, then -0.125 per cycle;
    #  after SET + 7 cycles a_prev = -1.0 (> -D_max = -3.5). Sub-mode: a_gap >= a_speed -> SPEED.
    # Exit cycle: v_ego = 5.0 < v_off 5.56, no higher condition (v_ego 5.0 valid, v_set 10
    #  in range, no brake/cancel) -> STANDBY (010). system_exit -> releasing (mode STANDBY).
    #  028 no (no brake/override/cancel); 029 n/a (STANDBY). 027: a_prev = -1.0 <= 0 ->
    #  r = min(0, -1.0 + 0.25) = -0.75; clamp(-0.75, -5.0, 4.0) = -0.75.
    # Next cycle (release in progress: prev STANDBY, a_prev -0.75 < 0): btn_off pulse.
    #  004: prev not OFF, btn_off -> OFF. releasing requires mode STANDBY or FAULT, so with
    #  mode OFF releasing is false -> 027 does not apply; 026 (OFF, not releasing) -> 0.0.
    # Tail: OFF held (003), 0.0 (026).
    steps = [
        {"note": "ON (precondition, 001)", "pulse": {"btn_on": True},
         "expect": [mode("STANDBY", "REQ-ACC-001", "precondition")]},
        {"note": "SET (precondition, 005/012/022)", "pulse": {"btn_set": True},
         "expect": [mode("ACTIVE_SPEED", "REQ-ACC-005", "precondition"),
                    accel("eq", -0.125, "REQ-ACC-022", "precondition: clamp(-4, -0.125, 0.125)")]},
        {"note": "decelerate to a_prev = -1.0 (precondition, 022)", "repeat": 7,
         "expect": [mode("ACTIVE_SPEED", "REQ-ACC-016", "hold; sub-mode by 012")],
         "expect_last": [accel("eq", -1.0, "REQ-ACC-022", "precondition: 8 cycles of -0.125 from 0")]},
        {"note": "low-speed exit: v_ego 5.0 < v_off", "in": {"v_ego": 5.0},
         "expect": [mode("STANDBY", "REQ-ACC-010", "precondition"),
                    accel("eq", -0.75, "REQ-ACC-027", "releasing (system_exit): min(0, -1.0 + 0.25)")]},
        {"note": "btn_off while releasing", "pulse": {"btn_off": True},
         "expect": [mode("OFF", "REQ-ACC-004", "precondition"),
                    accel("eq", 0.0, "REQ-ACC-026",
                          "mode OFF is never releasing -> 027 not applicable, 026 gives 0.0")]},
        {"note": "OFF held", "repeat": 2,
         "expect": [mode("OFF", "REQ-ACC-003"), accel("eq", 0.0, "REQ-ACC-026")]},
    ]
    return scenario("U1-M0165-01", "[U1] 저속 해제 후 점진 해제 중 OFF 버튼 -> 그 주기 0.0",
                    ["REQ-ACC-027"], "M0165",
                    "inactive_now && (...) -> ||: OFF treated as releasing, ramp continues", steps,
                    defaults={"v_set": 10.0})


BUILDERS = [m0087_brake_only, m0088_cancel_only, m0088_brake_only, m0144_inhibit_from_accel,
            m0165_off_during_release]


def main() -> int:
    KILLERS.mkdir(parents=True, exist_ok=True)
    for b in BUILDERS:
        s = b()
        p = KILLERS / f"{s['id']}.json"
        p.write_text(json.dumps(s, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(p.relative_to(KILLERS.parents[2]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
