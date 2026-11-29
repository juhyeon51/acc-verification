"""Task 2: differential test of the 8 equivalent-mutant candidates against the original.

    python tools/explore/u1/diff_equivalence.py [--random 3000] [--seed 20261130] [--jobs 8]

Same input sequence -> original and mutant, both from acc_init. Every cycle all 7 outputs
and the 4 next-state fields are compared (doubles with ==, NaN equal to NaN; -0.0 == 0.0,
which no C1 check can tell apart).
  output diff     : at least one output field differs in that cycle
  state-only diff : outputs equal but next state differs
Inputs:
  (a) random scenarios, closed-loop on the ORIGINAL's previous output (the policy picks
      button presses etc. from the original's mode so that mode transitions are frequent);
      the resulting input sequence is fixed and fed unchanged to every library.
  (b) designated cases (enumerated families, open-loop), see designated().
Supplementary (not part of the verdict): one-step probe from arbitrary states, including
states unreachable from acc_init.
Any reachable output difference -> minimal scenario saved to tests/explore/u1_killers/
(inputs only; expected values still to be derived from requirements).
Writes results/explore/u1/equivalence.csv and equivalence_run.json.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import EQUIV_IDS, KILLERS, OUT, build_mutant, build_original, mutants_by_id  # noqa: E402

from runner.scenario_runner import Target, load_target  # noqa: E402

IN_FIELDS = ["v_ego", "v_set", "lead_detected", "range_valid", "c", "dv", "driver_brake",
             "accel_override", "btn_on", "btn_off", "btn_set", "btn_cancel", "btn_gap",
             "sensor_valid", "engine_fault", "brake_fault"]
OUT_FIELDS = ["mode", "target_accel", "time_gap", "fault_indicator", "deactivation_notice",
              "vehicle_detected", "takeover_request"]
ST_FIELDS = ["mode", "target_accel", "time_gap", "notice_remaining"]
BUTTONS = ["btn_on", "btn_off", "btn_set", "btn_cancel", "btn_gap"]
OFF, STANDBY, SPEED, FOLLOW, FAULT = 0, 1, 2, 3, 4
V_OFF, V_LOW = 5.56, 8.33

BASE = {"v_ego": 20.0, "v_set": 25.0, "lead_detected": False, "range_valid": True, "c": 50.0,
        "dv": 0.0, "driver_brake": False, "accel_override": False, "btn_on": False,
        "btn_off": False, "btn_set": False, "btn_cancel": False, "btn_gap": False,
        "sensor_valid": True, "engine_fault": False, "brake_fault": False}


def same(a, b) -> bool:
    return a == b or (isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b))


def tup(struct, names):
    return tuple(getattr(struct, n) for n in names)


def as_tuple(d: dict) -> tuple:
    return tuple(d[k] for k in IN_FIELDS)


# ---- (a) random, closed loop on the original ------------------------------------

class Policy:
    """Random driver; reads only the original's previous output (mode, target_accel)."""

    def __init__(self, rng: random.Random):
        self.r = rng
        self.h = dict(BASE)
        self.h["v_ego"] = rng.uniform(9.0, 35.0)
        self.h["v_set"] = rng.uniform(8.33, 41.67)
        self.timers = {}                       # held input -> cycles left
        self.style = {k: rng.uniform(0.5, 2.0) for k in ("btn", "fault", "pedal", "speed", "lead")}

    def _hold(self, name, value, lo, hi):
        self.h[name] = value
        self.timers[name] = self.r.randint(lo, hi)

    def _tick(self):
        for name in list(self.timers):
            self.timers[name] -= 1
            if self.timers[name] <= 0:
                del self.timers[name]
                self.h[name] = BASE[name]

    def next(self, mode: int, a_prev: float) -> dict:
        r, h, st = self.r, self.h, self.style
        self._tick()
        releasing = mode in (STANDBY, FAULT) and a_prev < 0
        active = mode in (SPEED, FOLLOW)
        # speed
        if r.random() < 0.03 * st["speed"] or (active and a_prev < -0.2 and r.random() < 0.08 * st["speed"]):
            h["v_ego"] = r.choice([r.uniform(0.0, V_OFF), r.uniform(V_OFF, V_LOW), r.uniform(V_LOW, 40.0),
                                   5.0, 5.5, 5.56, 5.559999, 8.33, 8.330001, 0.0, 20.0, 25.0])
        elif r.random() < 0.004:
            h["v_ego"] = r.choice([math.nan, -1.0, 75.0, 70.0])
        else:
            v = h["v_ego"]
            v = 20.0 if (isinstance(v, float) and (math.isnan(v) or v < 0 or v > 70)) else v
            h["v_ego"] = min(45.0, max(0.0, v + r.gauss(0.0, 0.3)))
        if r.random() < 0.04 * st["speed"] or (mode == STANDBY and r.random() < 0.1):
            v = h["v_ego"] if math.isfinite(h["v_ego"]) else 20.0
            h["v_set"] = min(41.67, max(8.33, v + r.uniform(-15.0, 10.0)))
        elif r.random() < 0.006:
            h["v_set"] = r.choice([math.nan, 5.0, 50.0, 8.33, 41.67])
        # lead
        if r.random() < 0.05 * st["lead"]:
            h["lead_detected"] = not h["lead_detected"]
        if r.random() < 0.04 * st["lead"]:
            h["range_valid"] = not h["range_valid"] if r.random() < 0.7 else True
        c = h["c"] if math.isfinite(h["c"]) else 50.0
        h["c"] = min(200.0, max(0.5, c + r.gauss(0.0, 2.0)))
        if r.random() < 0.05:
            h["c"] = r.uniform(1.0, 120.0)
        dv = h["dv"] if math.isfinite(h["dv"]) else 0.0
        h["dv"] = min(15.0, max(-25.0, dv + r.gauss(0.0, 0.5)))
        if r.random() < 0.003:
            h[r.choice(["c", "dv"])] = r.choice([math.nan, -5.0, 300.0, 80.0, -80.0])
        # pedals (held segments)
        pb = (0.03 if active else 0.01) * st["pedal"] + (0.06 if releasing else 0.0)
        if "driver_brake" not in self.timers and r.random() < pb:
            self._hold("driver_brake", True, 1, 8)
        if "accel_override" not in self.timers and r.random() < pb:
            self._hold("accel_override", True, 1, 8)
        # faults (held segments, recover afterwards)
        pf = 0.004 * st["fault"] + (0.04 if releasing else 0.0) + (0.01 if mode == STANDBY else 0.0)
        for name in ("sensor_valid", "engine_fault", "brake_fault"):
            if name not in self.timers and r.random() < pf / 3:
                self._hold(name, not BASE[name], 1, 25)
        # buttons (pulses)
        p = {"btn_on": 0.25 if mode == OFF else 0.01,
             "btn_off": 0.008 + (0.06 if releasing else 0.0) + (0.05 if mode == FAULT else 0.0),
             "btn_set": 0.3 if mode == STANDBY else 0.02,
             "btn_cancel": 0.02 + (0.06 if releasing else 0.0),
             "btn_gap": 0.03}
        out = dict(h)
        for b in BUTTONS:
            out[b] = r.random() < p[b] * st["btn"]
        return out


def random_scenarios(orig_lib: Path, n: int, seed: int):
    """Yield (name, cycles); deterministic for a given seed and original library."""
    t = load_target("acc", orig_lib)
    rng = random.Random(seed)
    for k in range(n):
        pol = Policy(random.Random(rng.getrandbits(64)))
        length = rng.randint(100, 300)
        state = t.init()
        mode, a_prev = OFF, 0.0
        seq = []
        for _ in range(length):
            d = pol.next(mode, a_prev)
            seq.append(as_tuple(d))
            out, state = t.step(state, t.Input(*seq[-1]))
            mode, a_prev = out.mode, out.target_accel
        yield f"random#{k}", seq


# ---- (b) designated cases -------------------------------------------------------

A_TARGETS = [-2.0, -1.0, -0.3, -0.126, -0.001, -1e-9, 0.0, 1e-9, 0.001, 0.3, 1.0]
# exit event at relative cycle 0: (name, held changes, duration of held changes or None=persist, pulses)
EXITS = {
    "low_5.5": ({"v_ego": 5.5}, None, {}),
    "low_5.0": ({"v_ego": 5.0}, None, {}),
    "low_0.0": ({"v_ego": 0.0}, None, {}),
    "low_5.559999": ({"v_ego": 5.559999}, None, {}),
    "v_5.56_inhibit": ({"v_ego": 5.56}, None, {}),          # not < v_off: stays ACTIVE (inhibit)
    "sensor": ({"sensor_valid": False}, 10, {}),
    "engine": ({"engine_fault": True}, 10, {}),
    "brake_fault": ({"brake_fault": True}, 10, {}),
    "v_ego_nan": ({"v_ego": math.nan}, 3, {}),
    "v_ego_80": ({"v_ego": 80.0}, 3, {}),
    "v_set_50": ({"v_set": 50.0}, None, {}),
    "c_nan": ({"lead_detected": True, "range_valid": True, "c": math.nan}, 3, {}),
    "brake": ({"driver_brake": True}, 1, {}),
    "cancel": ({}, None, {"btn_cancel": True}),
    "off": ({}, None, {"btn_off": True}),
}
EVENTS = {
    "none": ({}, None, {}),
    "brake3": ({"driver_brake": True}, 3, {}),
    "override3": ({"accel_override": True}, 3, {}),
    "override_brake": ({"accel_override": True, "driver_brake": True}, 1, {}),
    "cancel": ({}, None, {"btn_cancel": True}),
    "off": ({}, None, {"btn_off": True}),
    "sensor10": ({"sensor_valid": False}, 10, {}),
    "engine10": ({"engine_fault": True}, 10, {}),
    "brakef10": ({"brake_fault": True}, 10, {}),
    "set": ({}, None, {"btn_set": True}),
    "on": ({}, None, {"btn_on": True}),
    "gap": ({}, None, {"btn_gap": True}),
    "speedup": ({"v_ego": 20.0}, None, {}),
    "lowspeed": ({"v_ego": 5.0}, None, {}),
}
OFFSETS = [0, 1, 2, 5]


class Seq:
    def __init__(self):
        self.held = dict(BASE)
        self.cycles: list[tuple] = []
        self.restore: dict[int, dict] = {}     # absolute cycle -> held values to restore

    def run(self, pulse=None, repeat=1, **held):
        for k in range(repeat):
            c = len(self.cycles)
            self.held.update(self.restore.pop(c, {}))
            if k == 0:
                self.held.update(held)
            self.cycles.append(as_tuple({**self.held, **((pulse or {}) if k == 0 else {})}))

    def apply(self, spec):
        """Apply (held, duration, pulses) at the next cycle; returns pulses for that cycle."""
        held, dur, pulses = spec
        c = len(self.cycles)
        if dur is not None:   # restore to BASE (not the current value) so overlapping specs end
            self.restore.setdefault(c + dur, {}).update({k: BASE[k] for k in held})
        self.held.update(held)
        return pulses


def designated():
    """Yield (name, cycles) for every designated case (deterministic)."""
    for a in A_TARGETS:
        ramp = math.ceil(abs(a) / 0.125) + 3
        for en, exit_spec in EXITS.items():
            for j in OFFSETS:
                for ev, ev_spec in EVENTS.items():
                    s = Seq()
                    s.run(pulse={"btn_on": True})
                    s.run(pulse={"btn_set": True}, v_set=20.0 + a / 0.4)
                    s.run(repeat=ramp)
                    for r in range(j + 50):
                        pulses = {}
                        if r == 0:
                            pulses.update(s.apply(exit_spec))
                        if r == j:
                            pulses.update(s.apply(ev_spec))
                        s.run(pulse=pulses)
                    # epilogue: re-activation attempts, a second low-speed exit with notice
                    # countdown, STANDBY -> FAULT while the notice runs, OFF.
                    s.run(repeat=3, v_ego=20.0, v_set=25.0, lead_detected=False)
                    s.run(pulse={"btn_set": True})
                    s.run(repeat=5)
                    s.run(pulse={"btn_off": True})
                    s.run(pulse={"btn_on": True})
                    s.run(pulse={"btn_set": True}, v_set=15.0)
                    s.run(repeat=12)
                    s.run(repeat=20, v_ego=5.0)
                    s.run(repeat=5, sensor_valid=False)
                    s.run(repeat=25, sensor_valid=True)
                    s.run(pulse={"btn_off": True})
                    s.run(repeat=2)
                    yield f"a={a:g}|exit={en}|j={j}|event={ev}", s.cycles


# ---- comparison -----------------------------------------------------------------

def compare(orig: Target, mut: Target, seq: list[tuple]) -> tuple[list[int], list[int], list[dict]]:
    """Return (output-diff cycles, state-only-diff cycles, first few diff records)."""
    so, sm = orig.init(), mut.init()
    od, sd, rec = [], [], []
    for i, x in enumerate(seq):
        oo, so2 = orig.step(so, orig.Input(*x))
        om, sm2 = mut.step(sm, mut.Input(*x))
        to, tm = tup(oo, OUT_FIELDS), tup(om, OUT_FIELDS)
        no, nm = tup(so2, ST_FIELDS), tup(sm2, ST_FIELDS)
        out_diff = [f for f, a, b in zip(OUT_FIELDS, to, tm) if not same(a, b)]
        st_diff = [f for f, a, b in zip(ST_FIELDS, no, nm) if not same(a, b)]
        if out_diff:
            od.append(i)
        elif st_diff:
            sd.append(i)
        if (out_diff or st_diff) and len(rec) < 3:
            rec.append({"cycle": i, "out_diff": out_diff, "state_diff": st_diff,
                        "orig_out": dict(zip(OUT_FIELDS, to)), "mut_out": dict(zip(OUT_FIELDS, tm)),
                        "orig_next": dict(zip(ST_FIELDS, no)), "mut_next": dict(zip(ST_FIELDS, nm)),
                        "prev_orig": dict(zip(ST_FIELDS, tup(so, ST_FIELDS))),
                        "input": dict(zip(IN_FIELDS, x))})
        so, sm = so2, sm2
    return od, sd, rec


def minimize(orig: Target, mut: Target, seq: list[tuple]) -> list[tuple]:
    """Greedy cycle removal keeping at least one output difference."""
    def diff(s):
        return bool(s) and bool(compare(orig, mut, s)[0])
    od = compare(orig, mut, seq)[0]
    cur = seq[:od[0] + 1]
    chunk = max(1, len(cur) // 2)
    while chunk >= 1:
        i, changed = 0, False
        while i < len(cur):
            cand = cur[:i] + cur[i + chunk:]
            if diff(cand):
                cur, changed = cand, True
                cur = cur[:compare(orig, mut, cur)[0][0] + 1]
            else:
                i += chunk
        if not changed:
            chunk //= 2
    return cur


def probe_arbitrary(orig: Target, mut: Target, n: int, seed: int) -> dict:
    """One step from arbitrary states (reachable or not). Supplementary only."""
    r = random.Random(seed)
    specials = [0.0, -0.0, 1e-9, -1e-9, 0.001, -0.001, 0.125, -0.125, 0.5, 1.0, 1.5, -0.2, -1.0, -3.0]
    diffs, ex = 0, []
    for _ in range(n):
        st = (r.randint(0, 4), r.choice(specials) if r.random() < 0.6 else r.uniform(-6.0, 5.0),
              r.choice([1.0, 1.5, 2.0]), r.choice([-1, 0, 1, 2, 39, 40, 41, r.randint(0, 40)]))
        pol = Policy(r)
        pol.h["v_ego"] = r.choice([r.uniform(0, 40), 5.0, 5.5, 8.33, 20.0])
        mode_hint = st[0]
        x = as_tuple(pol.next(mode_hint, st[1]))
        so, sm = orig.State(*st), mut.State(*st)
        oo, no = orig.step(so, orig.Input(*x))
        om, nm = mut.step(sm, mut.Input(*x))
        to, tm = tup(oo, OUT_FIELDS), tup(om, OUT_FIELDS)
        if any(not same(a, b) for a, b in zip(to, tm)):
            diffs += 1
            if len(ex) < 3:
                ex.append({"state": dict(zip(ST_FIELDS, st)), "input": dict(zip(IN_FIELDS, x)),
                           "orig_out": dict(zip(OUT_FIELDS, to)), "mut_out": dict(zip(OUT_FIELDS, tm))})
    return {"steps": n, "output_diffs": diffs, "examples": ex}


def worker(args) -> dict:
    mid, orig_lib, mut_lib, n_random, seed = args
    orig, mut = load_target("acc", orig_lib), load_target("acc", mut_lib)
    res = {"id": mid}
    for label, scns in (("random", random_scenarios(orig_lib, n_random, seed)), ("designated", designated())):
        o_cyc = s_cyc = o_scn = s_scn = n_scn = n_cyc = 0
        first = None
        for k, (name, seq) in enumerate(scns):
            n_scn += 1
            n_cyc += len(seq)
            od, sd, rec = compare(orig, mut, seq)
            o_cyc += len(od)
            s_cyc += len(sd)
            o_scn += bool(od)
            s_scn += bool(sd) and not od
            if (od or sd) and (first is None or (od and not first["has_output_diff"])):
                first = {"index": k, "name": name,
                         "has_output_diff": bool(od), "records": rec}
                if od:
                    first["minimal"] = minimize(orig, mut, seq)
        res[label] = {"scenarios": n_scn, "cycles": n_cyc,
                      "output_diff_cycles": o_cyc, "state_only_diff_cycles": s_cyc,
                      "output_diff_scenarios": o_scn, "state_only_diff_scenarios": s_scn,
                      "first_diff": first}
    res["arbitrary_state_probe"] = probe_arbitrary(orig, mut, 200_000, seed + 1)
    return res


# ---- coverage of the conditions the mutants touch (original trajectory) --------

def coverage(orig_lib: Path, groups: dict) -> dict:
    t = load_target("acc", orig_lib)
    cov = {}
    for label, scns in groups.items():
        c = {}

        def inc(k):
            c[k] = c.get(k, 0) + 1
        for _, seq in scns:
            st = t.init()
            for x in seq:
                pm, ap, pn = st.mode, st.target_accel, st.notice_remaining
                out, st = t.step(st, t.Input(*x))
                d = dict(zip(IN_FIELDS, x))
                m = out.mode
                inactive = m in (STANDBY, FAULT)
                prev_inact = pm in (STANDBY, FAULT)
                prev_act = pm in (SPEED, FOLLOW)
                if prev_act and inactive:
                    sys_exit = m == FAULT or (not d["driver_brake"] and not d["btn_cancel"] and d["v_ego"] < V_OFF)
                    kind = "system_exit" if sys_exit else "driver_exit(brake/cancel)"
                    sign = "a_prev<0" if ap < 0 else "a_prev=0" if ap == 0 else "a_prev>0"
                    inc(f"ACTIVE->{'FAULT' if m == FAULT else 'STANDBY'} {kind} {sign}")
                if prev_inact:
                    sign = ("a_prev<0" if ap < 0 else "a_prev=0" if ap == 0 else
                            "0<a_prev<1" if ap < 1 else "a_prev>=1")
                    inc(f"prev STANDBY/FAULT, {sign}")
                    if ap < 0:
                        for ev in ("driver_brake", "accel_override", "btn_cancel", "btn_off", "btn_set", "btn_on"):
                            if d[ev]:
                                inc(f"releasing(prev) + {ev}")
                        if not d["sensor_valid"] or d["engine_fault"] or d["brake_fault"]:
                            inc("releasing(prev) + fault input")
                if pm == OFF and ap < 0:
                    inc("prev OFF, a_prev<0 (unreachable by requirements)")
                if pm == STANDBY and m == FAULT:
                    inc("STANDBY->FAULT")
                if pn in (0, 1, 40):
                    inc(f"prev notice_remaining={pn}")
                if pn == 0 and m in (STANDBY, FAULT):
                    inc("prev notice_remaining=0 in STANDBY/FAULT")
        cov[label] = dict(sorted(c.items()))
    return cov


def save_killer(mid: str, seq: list[tuple], mutant) -> Path:
    steps, held = [], {}
    for x in seq:
        d = dict(zip(IN_FIELDS, x))
        d = {k: ("NaN" if isinstance(v, float) and math.isnan(v) else v) for k, v in d.items()}
        ch = {k: v for k, v in d.items() if held.get(k, object()) != v}
        held = d
        if steps and not ch:
            steps[-1]["repeat"] = steps[-1].get("repeat", 1) + 1
        else:
            steps.append({"in": ch})
    sid = f"U1-DIFF-{mid}"
    scn = {"format": "scenario/1", "id": sid, "title": f"[U1] {mid} 차분 시험 최소 입력 (기대값 미작성)",
           "target": "acc", "verifies": list(mutant.targets), "origin": "human",
           "meta": {"mutant": mid, "purpose": "post-seal exploration U1; inputs only, expectations must "
                    "be derived from requirements before use"},
           "steps": steps}
    p = KILLERS / f"{sid}.json"
    p.write_text(json.dumps(scn, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return p


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--random", type=int, default=3000)
    ap.add_argument("--seed", type=int, default=20261130)
    ap.add_argument("--jobs", type=int, default=8)
    args = ap.parse_args()

    t0 = time.perf_counter()
    ms = mutants_by_id()
    orig = build_original()
    libs = {mid: build_mutant(ms[mid]) for mid in EQUIV_IDS}
    with ProcessPoolExecutor(max_workers=args.jobs) as ex:
        futs = [ex.submit(worker, (mid, orig, libs[mid], args.random, args.seed)) for mid in EQUIV_IDS]
        cov = coverage(orig, {"random": random_scenarios(orig, args.random, args.seed),
                              "designated": designated()})
        results = [f.result() for f in futs]

    rows = []
    for r in results:
        m = ms[r["id"]]
        o = r["random"]["output_diff_cycles"] + r["designated"]["output_diff_cycles"]
        s = r["random"]["state_only_diff_cycles"] + r["designated"]["state_only_diff_cycles"]
        killer = ""
        for label in ("designated", "random"):
            fd = r[label]["first_diff"]
            if fd and fd.get("minimal") and not killer:
                killer = save_killer(r["id"], fd.pop("minimal"), m).relative_to(KILLERS.parents[2]).as_posix()
            elif fd:
                fd.pop("minimal", None)
        verdict = "빈칸(출력 차이)" if o else ("동등(상태 차이만)" if s else "동등(차이 없음)")
        rows.append({
            "id": r["id"], "function": m.function.split("::")[1], "change": f"L{m.line}:{m.col} {m.original} -> {m.replacement}",
            "random_scenarios": r["random"]["scenarios"],
            "total_cycles": r["random"]["cycles"] + r["designated"]["cycles"],
            "random_cycles": r["random"]["cycles"], "designated_cases": r["designated"]["scenarios"],
            "designated_cycles": r["designated"]["cycles"],
            "output_diff_cycles": o, "state_only_diff_cycles": s,
            "output_diff_scenarios": r["random"]["output_diff_scenarios"] + r["designated"]["output_diff_scenarios"],
            "state_only_diff_scenarios": (r["random"]["state_only_diff_scenarios"]
                                          + r["designated"]["state_only_diff_scenarios"]),
            "verdict": verdict,
            "arbitrary_state_output_diffs": f'{r["arbitrary_state_probe"]["output_diffs"]}/'
                                            f'{r["arbitrary_state_probe"]["steps"]}',
            "killer": killer,
        })
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "equivalence.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (OUT / "equivalence_run.json").write_text(json.dumps({
        "seed": args.seed, "random_scenarios": args.random,
        "comparison": "outputs (7) and next state (4) every cycle; doubles ==, NaN==NaN",
        "verdict_rule": "any reachable output diff -> gap; arbitrary_state_probe is supplementary",
        "coverage_original": cov, "results": results, "sec": round(time.perf_counter() - t0, 1)},
        ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf-8")
    for row in rows:
        print(row)
    print(json.dumps(cov, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
