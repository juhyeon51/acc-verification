"""REQ-ACC-025 property checker (post-seal exploration U18).

Built from requirements/requirements.yaml text only (req-v1.0). It never reads src/ and
never calls the implementation: its only input is a trajectory, i.e. per cycle the
scenario inputs (in.*) and the produced outputs (out.*). The previous cycle's
out.target_accel is the a_prev of the current cycle.

Requirement lines used (requirements/requirements.yaml):
  600-616  REQ-ACC-025: "mode가 ACTIVE이고 accel_override가 false이면 ... 허용 구간 I"
           U = accel_inhibit이면 min(A_max, 0.0), 아니면 A_max
           I = [a_ref - da_max, a_ref + da_max] ∩ [-D_max, U]
           I non-empty -> target_accel ∈ I (tolerance); empty -> target_accel = clamp(a_ref, -D_max, U)
  61       cycle_time T = 0.05
  98       ACTIVE: mode가 ACTIVE_SPEED 또는 ACTIVE_FOLLOW
  99       a_prev: prev.target_accel (최초 호출 시 0.0)
  89       initial_state.target_accel: 0.0
  100      v_low = 8.33
  106-107  TTC = c / (-dv) (lead_detected ∧ range_valid ∧ dv < 0), ttc_th = 2.5
  110      v_ego_valid: v_ego가 NaN이 아니고 0 ≤ v_ego ≤ 70
  124      imminent: lead_detected ∧ range_valid ∧ dv < 0 ∧ TTC < ttc_th
  125-127  accel_inhibit: mode가 ACTIVE이고 v_ego ≤ v_low / lead_detected ∧ ¬range_valid / imminent
  128      a_ref: accel_inhibit이면 min(a_prev, 0.0), 아니면 a_prev
  142-146  lin, A_max, D_max, J_max, da_max = J_max × T
  161      tolerance 1.0e-6

"mode" in 025 and accel_inhibit is read as this cycle's output mode (out.mode); the
requirement says "mode", not "prev.mode" (prev.mode is used explicitly elsewhere, e.g. 010).
"""
from __future__ import annotations

import csv
import math
from dataclasses import asdict, dataclass
from pathlib import Path

T = 0.05            # line 61
V_LOW = 8.33        # line 100
TTC_TH = 2.5        # line 107
TOL = 1.0e-6        # line 161
A_PREV_FIRST_CALL = 0.0   # line 89 / 99
ACTIVE = ("ACTIVE_SPEED", "ACTIVE_FOLLOW")   # line 98


def lin(v: float, y5: float, y20: float) -> float:       # line 142
    if v <= 5:
        return y5
    if v >= 20:
        return y20
    return y5 + (y20 - y5) * (v - 5) / 15


def v_ego_valid(v: float) -> bool:                         # line 110
    return not math.isnan(v) and 0 <= v <= 70


def limits(v: float) -> tuple[float, float, float]:        # lines 143-146
    ok = v_ego_valid(v)
    a_max = lin(v, 4.0, 2.0) if ok else 2.0
    d_max = lin(v, 5.0, 3.5) if ok else 5.0
    j_max = lin(v, 5.0, 2.5) if ok else 2.5
    return a_max, d_max, j_max * T


def imminent(inp: dict) -> bool:                           # lines 106-107, 124
    if not (inp["lead_detected"] and inp["range_valid"] and inp["dv"] < 0):
        return False
    return inp["c"] / (-inp["dv"]) < TTC_TH


def accel_inhibit(mode: str, inp: dict) -> bool:           # lines 125-127
    if mode not in ACTIVE:
        return False
    return (inp["v_ego"] <= V_LOW
            or (inp["lead_detected"] and not inp["range_valid"])
            or imminent(inp))


def clamp(x: float, lo: float, hi: float) -> float:
    return min(max(x, lo), hi)


@dataclass
class CycleCheck:
    cycle: int
    step: int
    mode: str
    a_prev: float
    inhibit: bool
    a_ref: float
    a_max: float
    d_max: float
    da_max: float
    U: float
    lo: float          # max(a_ref - da_max, -D_max)
    hi: float          # min(a_ref + da_max, U)
    empty: bool
    expected: str      # "in [lo, hi]" or "= clamp"
    target_accel: float
    ok: bool


def _val(s: str):
    if s in ("True", "False"):
        return s == "True"
    if s == "NaN":
        return float("nan")
    try:
        return float(s)
    except ValueError:
        return s


def load_rows(inputs_csv: Path, outputs_csv: Path | None = None) -> list[dict]:
    """Rows as dicts with 'cycle', 'step', 'in': {...}, 'out': {...}.
    Either one combined trace CSV, or U8-style split inputs/outputs CSVs joined on cycle."""
    with inputs_csv.open(encoding="utf-8") as f:
        rin = list(csv.DictReader(f))
    if outputs_csv is not None:
        with outputs_csv.open(encoding="utf-8") as f:
            rout = list(csv.DictReader(f))
        if [r["cycle"] for r in rin] != [r["cycle"] for r in rout]:
            raise ValueError(f"cycle columns differ: {inputs_csv} / {outputs_csv}")
        rin = [{**a, **b} for a, b in zip(rin, rout)]
    rows = []
    for r in rin:
        rows.append({
            "cycle": int(r["cycle"]), "step": int(r["step"]),
            "in": {k[3:]: _val(v) for k, v in r.items() if k.startswith("in.")},
            "out": {k[4:]: _val(v) for k, v in r.items() if k.startswith("out.")},
        })
    return rows


def check_trajectory(rows: list[dict]) -> list[CycleCheck]:
    """One CycleCheck per cycle where REQ-ACC-025 applies (out.mode ACTIVE and ¬accel_override)."""
    res = []
    a_prev = A_PREV_FIRST_CALL
    for r in rows:
        inp, out = r["in"], r["out"]
        mode, x = out["mode"], out["target_accel"]
        if mode in ACTIVE and not inp["accel_override"]:
            inh = accel_inhibit(mode, inp)
            a_ref = min(a_prev, 0.0) if inh else a_prev
            a_max, d_max, da = limits(inp["v_ego"])
            U = min(a_max, 0.0) if inh else a_max
            lo, hi = max(a_ref - da, -d_max), min(a_ref + da, U)
            empty = lo > hi
            if isinstance(x, float) and math.isnan(x):
                ok = False
            elif not empty:
                ok = lo - TOL <= x <= hi + TOL
            else:
                ok = abs(x - clamp(a_ref, -d_max, U)) <= TOL
            res.append(CycleCheck(r["cycle"], r["step"], mode, a_prev, inh, a_ref, a_max, d_max, da, U,
                                  lo, hi, empty, "= clamp(a_ref, -D_max, U)" if empty else "in [lo, hi]",
                                  x, ok))
        a_prev = x
    return res


def summarize(checks: list[CycleCheck]) -> dict:
    bad = [c for c in checks if not c.ok]
    return {
        "applicable_cycles": len(checks),
        "empty_interval_cycles": sum(c.empty for c in checks),
        "inhibit_cycles": sum(c.inhibit for c in checks),
        "violations": len(bad),
        "violation_cycles": [asdict(c) for c in bad],
    }
