"""Exploratory (post-seal): differential search on the 12 mutants missed by both baseline and AI.

Not used for RQ1. Builds the original and each mutant the same way as gate 2
(traceability.gates.build_lib + mutation.mutants.generate), loads them side by side,
feeds the same input sequences from acc_init (no initial_state: reachable states only,
same restriction as AI scenarios, C1-6) and compares every output field each cycle.
Next-state differences are recorded separately (C1 checks can only see outputs).

    python3 tests/explore/diff_both_missed.py [--random N] [--cycles K] [--seed S] [--work DIR]

Writes a JSON report to stdout; also verifies tests/explore/killers/*.json
(original must pass, its mutant must fail).
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from mutation.mutants import generate  # noqa: E402
from runner.scenario_runner import load_scenario, load_target, run_scenario  # noqa: E402
from traceability.gates import TargetBuild, build_lib  # noqa: E402
from traceability.requirements_loader import load_requirements  # noqa: E402
from traceability.tags import parse_files  # noqa: E402

IDS = ["M0087", "M0088", "M0144", "M0154", "M0161", "M0162", "M0164", "M0165",
       "M0177", "M0179", "M0197", "M0199"]
OUT_FIELDS = ["mode", "target_accel", "time_gap", "fault_indicator", "deactivation_notice",
              "vehicle_detected", "takeover_request"]
STATE_FIELDS = ["mode", "target_accel", "time_gap", "notice_remaining"]
KILLERS = ROOT / "tests" / "explore" / "killers"

BASE = {"v_ego": 20.0, "v_set": 25.0, "lead_detected": False, "range_valid": True, "c": 50.0,
        "dv": 0.0, "driver_brake": False, "accel_override": False, "btn_on": False,
        "btn_off": False, "btn_set": False, "btn_cancel": False, "btn_gap": False,
        "sensor_valid": True, "engine_fault": False, "brake_fault": False}
BUTTONS = ["btn_on", "btn_off", "btn_set", "btn_cancel", "btn_gap"]


# ---- build -------------------------------------------------------------------

def build_all(work: Path):
    tb = TargetBuild.load("acc", None)
    known = {r.id for r in load_requirements(tb.requirements, root=ROOT).items}
    tags = parse_files(tb.tag_files, known, root=tb.src_root)
    by_id = {m.id: m for m in generate(tags, tb.src_root)}
    rows = {r["id"]: r for r in csv.DictReader(open(ROOT / "results" / "mutants.csv", encoding="utf-8"))}
    src = (ROOT / "src/acc.c").read_text(encoding="utf-8")
    lib, err = build_lib(tb, work / "orig")
    if lib is None:
        raise SystemExit(err)
    libs, info = {"orig": lib}, {}
    for mid in IDS:
        m, r = by_id[mid], rows[mid]
        # Same mutant as gate 2 (results/mutants.csv): fail loudly on any drift.
        assert (m.function, m.operator, str(m.line), str(m.col), m.original, m.replacement) == \
            (r["function"], r["operator"], r["line"], r["col"], r["original"], r["replacement"]), mid
        mlib, err = build_lib(tb, work / mid, override=("src/acc.c", m.apply(src)))
        if mlib is None:
            raise SystemExit(f"{mid}: {err}")
        libs[mid] = mlib
        info[mid] = {"function": m.function.split("::")[-1], "targets": list(m.targets),
                     "change": f"L{m.line}:{m.col} {m.original} -> {m.replacement}"}
    return {k: load_target("acc", v) for k, v in libs.items()}, info


# ---- run / compare -----------------------------------------------------------

def run_seq(t, seq):
    s = t.init()
    trace = []
    for inp in seq:
        out, s = t.step(s, t.Input(**inp))
        trace.append(({f: getattr(out, f) for f in OUT_FIELDS}, {f: getattr(s, f) for f in STATE_FIELDS}))
    return trace


def same(a, b):
    if isinstance(a, float):
        return (math.isnan(a) and math.isnan(b)) or a == b   # exact: any difference counts
    return a == b


def first_diff(ta, tb):
    """(cycle, out-diff fields, state-diff fields) of the first differing cycle, or None each."""
    out_hit = state_hit = None
    for k, ((oa, sa), (ob, sb)) in enumerate(zip(ta, tb)):
        if out_hit is None:
            d = [f for f in OUT_FIELDS if not same(oa[f], ob[f])]
            if d:
                out_hit = (k, {f: (oa[f], ob[f]) for f in d})
        if state_hit is None:
            d = [f for f in STATE_FIELDS if not same(sa[f], sb[f])]
            if d:
                state_hit = (k, {f: (sa[f], sb[f]) for f in d})
        if out_hit and state_hit:
            break
    return out_hit, state_hit


# ---- (a) random scenarios ----------------------------------------------------

def random_seq(rng: random.Random, n: int):
    """Driver-like random sequence: power on and SET early (so ACTIVE is reached),
    then random walk of speed with jumps across thresholds, lead, buttons and faults."""
    held = dict(BASE)
    held["v_ego"] = rng.choice([rng.uniform(0, 40), 20.0, 8.33, 8.34, 5.56, 5.0])
    held["v_set"] = rng.choice([rng.uniform(5, 45), 25.0, 10.0, 41.67, 8.33])
    seq = []
    for k in range(n):
        inp = dict(held)
        if k == 0 or rng.random() < 0.03:
            inp["btn_on"] = True
        if k in (1, 2) or rng.random() < 0.06:
            inp["btn_set"] = True
        for b, p in (("btn_off", 0.008), ("btn_cancel", 0.02), ("btn_gap", 0.03)):
            if rng.random() < p:
                inp[b] = True
        r = rng.random()
        if r < 0.03:   # speed jump (limits change, thresholds crossed)
            held["v_ego"] = rng.choice([rng.uniform(0, 45), 4.9, 5.0, 5.1, 5.55, 5.56, 5.57,
                                        8.32, 8.33, 8.34, 19.9, 20.0, 20.1, 0.0, 70.0, 70.1])
        elif r < 0.6:
            held["v_ego"] = min(75.0, max(0.0, held["v_ego"] + rng.gauss(0, 0.3)))
        if rng.random() < 0.02:
            held["v_set"] = rng.choice([rng.uniform(5, 45), 8.33, 41.67, 8.32, 41.68, 0.0])
        if rng.random() < 0.03:
            held["lead_detected"] = not held["lead_detected"]
        if rng.random() < 0.02:
            held["range_valid"] = not held["range_valid"]
        if rng.random() < 0.2:
            held["c"] = max(0.0, held["c"] + rng.gauss(0, 3))
        if rng.random() < 0.05:
            held["c"] = rng.uniform(0, 120)
        if rng.random() < 0.1:
            held["dv"] = rng.choice([rng.gauss(0, 4), -10.0, -2.0, 0.0, 3.0])
        for f, p_on, p_off in (("driver_brake", 0.01, 0.2), ("accel_override", 0.01, 0.2),
                               ("engine_fault", 0.004, 0.05), ("brake_fault", 0.004, 0.05)):
            held[f] = (rng.random() < p_on) if not held[f] else (rng.random() >= p_off)
        if held["sensor_valid"]:
            held["sensor_valid"] = rng.random() >= 0.006
        else:
            held["sensor_valid"] = rng.random() < 0.1
        inp.update({f: held[f] for f in held if f not in BUTTONS})
        seq.append(inp)
    return seq


# ---- (b) directed cases ------------------------------------------------------

def steps(*parts):
    """parts: (inputs_dict, repeat, pulse_dict). Held inputs accumulate; pulses last one cycle."""
    held, seq = dict(BASE), []
    for held_upd, rep, pulse in parts:
        held.update(held_upd)
        for r in range(rep):
            seq.append({**held, **(pulse if r == 0 else {})})
    return seq


ON = ({}, 1, {"btn_on": True})
SET = ({}, 1, {"btn_set": True})


def H(rep=1, **kv):
    return (kv, rep, {})


def P(**kv):
    return ({}, 1, kv)


def directed():
    cases = {}
    # ACTIVE with each single mode-transition condition and combinations (REQ-016 boundaries).
    for name, ev in [("brake", {"driver_brake": True}), ("cancel", {"btn_cancel": True}),
                     ("brake+cancel", {"driver_brake": True, "btn_cancel": True}),
                     ("brake+override", {"driver_brake": True, "accel_override": True}),
                     ("cancel+lowspeed", {"btn_cancel": True, "v_ego": 5.0}),
                     ("brake+lowspeed", {"driver_brake": True, "v_ego": 5.0}),
                     ("lowspeed", {"v_ego": 5.55}), ("v_off_edge", {"v_ego": 5.56}),
                     ("fault+brake", {"sensor_valid": False, "driver_brake": True}),
                     ("off+brake", {"btn_off": True, "driver_brake": True}),
                     ("set_in_active", {"btn_set": True}), ("on_in_active", {"btn_on": True})]:
        cases[f"active_{name}"] = steps(ON, SET, H(3), (ev, 1, {}), H(3, **{k: BASE[k] for k in ev}))
        cases[f"active_{name}_pulse"] = steps(ON, SET, H(3), P(**ev), H(3))
    # FAULT / STANDBY with brake, cancel, off (fault hold vs later rules).
    for name, ev in [("brake", {"driver_brake": True}), ("cancel", {"btn_cancel": True}),
                     ("set", {"btn_set": True}), ("on", {"btn_on": True}), ("off", {"btn_off": True})]:
        cases[f"fault_{name}"] = steps(ON, SET, H(2), H(1, sensor_valid=False), H(2), P(**ev), H(3))
        cases[f"standby_{name}"] = steps(ON, H(2), P(**ev), H(3))
    # Accel inhibit while a_prev > 0 (limits / a_ref boundary), several speeds.
    for v in (20.0, 12.0, 8.34, 30.0):
        for up in (1, 2, 4, 8, 20):
            cases[f"inhibit_range_v{v}_up{up}"] = steps(H(v_ego=v), ON, SET, H(up),
                                                        H(4, lead_detected=True, range_valid=False))
    for up in (1, 3, 10):
        cases[f"inhibit_lowspeed_up{up}"] = steps(H(v_ego=12.0), ON, SET, H(up), H(4, v_ego=8.33))
        cases[f"inhibit_lowspeed_jump_up{up}"] = steps(H(v_ego=25.0, v_set=40.0), ON, SET, H(up),
                                                       H(4, v_ego=7.0))
    # Big decel, then system exit (fault / low speed) and each later event during the ramp.
    for decel_cycles in (2, 8, 30):
        for exit_name, ex in [("sensor", {"sensor_valid": False}), ("engine", {"engine_fault": True}),
                              ("brake_fault", {"brake_fault": True}), ("lowspeed", {"v_ego": 5.0}),
                              ("lowspeed_jump", {"v_ego": 0.0}), ("implausible", {"v_ego": 80.0})]:
            pre = [H(v_ego=20.0, v_set=10.0), ON, SET, H(decel_cycles)]
            cases[f"decel{decel_cycles}_{exit_name}"] = steps(*pre, (ex, 1, {}), H(40))
            for ev_name, ev in [("off", {"btn_off": True}), ("brake", {"driver_brake": True}),
                                ("override", {"accel_override": True}), ("cancel", {"btn_cancel": True}),
                                ("on", {"btn_on": True}), ("set", {"btn_set": True})]:
                for after in (1, 3):
                    cases[f"decel{decel_cycles}_{exit_name}_{ev_name}{after}"] = steps(
                        *pre, (ex, 1, {}), H(after - 1), P(**ev), H(10))
            # fault and big speed jump in the same cycle (limits change on the exit cycle)
            cases[f"decel{decel_cycles}_{exit_name}_vjump"] = steps(*pre, ({**ex, "v_ego": 4.0}, 1, {}), H(10))
    # Exit with a_prev > 0 or == 0 (ramp branch boundary a_prev > 0).
    for up in (0, 1, 3, 10):
        for ex in ({"sensor_valid": False}, {"v_ego": 5.0}):
            cases[f"accel{up}_exit_{list(ex)[0]}"] = steps(H(v_ego=20.0, v_set=40.0), ON, SET, H(up), (ex, 1, {}), H(5))
    cases["steady_exit"] = steps(H(v_ego=20.0, v_set=20.0), ON, SET, H(5), H(1, sensor_valid=False), H(5))
    # Imminent decel then exit (large negative a_prev).
    cases["imminent_then_fault"] = steps(ON, SET, H(10, lead_detected=True, c=10.0, dv=-8.0),
                                         H(1, sensor_valid=False), H(40))
    # Notice window: count to 0 / 1, re-entry, FAULT during window, OFF / ACTIVE in window.
    for n in (38, 39, 40, 41, 45):
        cases[f"notice_len{n}"] = steps(H(v_ego=10.0), ON, SET, H(2), H(n, v_ego=5.0))
    cases["notice_fault_inside"] = steps(H(v_ego=10.0), ON, SET, H(2), H(10, v_ego=5.0), H(40, sensor_valid=False))
    cases["notice_reactivate"] = steps(H(v_ego=10.0), ON, SET, H(2), H(10, v_ego=5.0), H(1, v_ego=10.0),
                                       P(btn_set=True), H(5), H(45, v_ego=5.0))
    cases["notice_off_inside"] = steps(H(v_ego=10.0), ON, SET, H(2), H(10, v_ego=5.0), P(btn_off=True), H(40))
    cases["notice_reentry_at_39"] = steps(H(v_ego=10.0), ON, SET, H(2), H(39, v_ego=5.0), H(1, v_ego=10.0),
                                          P(btn_set=True), H(1), H(45, v_ego=5.0))
    return cases


# ---- main --------------------------------------------------------------------

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--random", type=int, default=2000)
    ap.add_argument("--cycles", type=int, default=300)
    ap.add_argument("--seed", type=int, default=20261130)
    ap.add_argument("--work", default=None)
    args = ap.parse_args()
    work = Path(args.work) if args.work else Path(tempfile.mkdtemp(prefix="diff_both_missed_"))
    targets, info = build_all(work)
    orig = targets["orig"]
    report = {mid: {**info[mid], "random_out_diff": 0, "random_state_only_diff": 0,
                    "directed_out_diff": [], "directed_state_only_diff": [], "first_example": None}
              for mid in IDS}

    rng = random.Random(args.seed)
    for i in range(args.random):
        seq = random_seq(rng, args.cycles)
        to = run_seq(orig, seq)
        for mid in IDS:
            o, s = first_diff(to, run_seq(targets[mid], seq))
            if o:
                report[mid]["random_out_diff"] += 1
                if report[mid]["first_example"] is None:
                    report[mid]["first_example"] = {"source": f"random#{i}", "cycle": o[0], "diff": repr(o[1])}
            elif s:
                report[mid]["random_state_only_diff"] += 1

    cases = directed()
    for name, seq in cases.items():
        to = run_seq(orig, seq)
        for mid in IDS:
            o, s = first_diff(to, run_seq(targets[mid], seq))
            if o:
                report[mid]["directed_out_diff"].append(name)
                if report[mid]["first_example"] is None or report[mid]["first_example"]["source"].startswith("random"):
                    report[mid]["first_example"] = {"source": name, "cycle": o[0], "diff": repr(o[1])}
            elif s:
                report[mid]["directed_state_only_diff"].append(name)

    killers = {}
    for path in sorted(KILLERS.glob("*.json")):
        scn = load_scenario(path)
        mid = scn["meta"]["mutant"]
        killers[path.name] = {"mutant": mid,
                              "orig": run_scenario(scn, library=orig.lib_path).outcome,
                              "mutant_outcome": run_scenario(scn, library=targets[mid].lib_path).outcome}
    for mid in IDS:
        r = report[mid]
        r["directed_cases"] = len(cases)
        r["directed_out_diff_n"] = len(r.pop("directed_out_diff"))
        r["directed_state_only_diff_n"] = len(r["directed_state_only_diff"])
        r["directed_state_only_diff"] = r["directed_state_only_diff"][:5]
    json.dump({"random": args.random, "cycles": args.cycles, "seed": args.seed,
               "mutants": report, "killers": killers}, sys.stdout, ensure_ascii=False, indent=1)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
