"""Shared helpers for the post-seal exploration U2 (mutants killed by AI tests only).

Mutant regeneration and library builds reuse tools/explore/u1/common.py (the same way as
gate 2: traceability.gates.build_lib with an override copy of src/acc.c; the original source
is never edited). Libraries go to build-explore/u2/<name>/.

Also holds the trajectory recorder and the "main event" rules (see EVENT_RULES).
"""
from __future__ import annotations

import csv
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location("u1_common", ROOT / "tools" / "explore" / "u1" / "common.py")
u1 = importlib.util.module_from_spec(_spec)   # tools/explore/u1/common.py (name clash with this module)
_spec.loader.exec_module(u1)

from mutation.mutants import Mutant, generate  # noqa: E402
from runner.scenario_runner import WHERES, _judge, _value_for, load_scenario, load_target  # noqa: E402
from traceability.gates import build_lib  # noqa: E402
from traceability.requirements_loader import load_requirements  # noqa: E402
from traceability.tags import parse_files  # noqa: E402

BUILD = ROOT / "build-explore" / "u2"
OUT = ROOT / "results" / "explore" / "u2"
AI_DIR = ROOT / "gen" / "runs" / "20261126T152900Z-856565" / "scenarios"
BASE_DIR = ROOT / "tests" / "baseline" / "acc" / "scenarios"
MUTANTS_CSV = ROOT / "results" / "mutants.csv"

CONTROL_IDS = ["M0012", "M0014", "M0029", "M0030"]
# d0-results-handoff: M0012/M0014/M0029 caught by ready-state (pre-event) checks,
# M0030 by hold-cycle (post-event) checks.
CONTROL_EXPECTED = {"M0012": "Q-pre", "M0014": "Q-pre", "M0029": "Q-pre", "M0030": "Q-post"}

TARGET_REQS = ["REQ-ACC-004", "REQ-ACC-005", "REQ-ACC-007", "REQ-ACC-010", "REQ-ACC-011",
               "REQ-ACC-013", "REQ-ACC-016", "REQ-ACC-023", "REQ-ACC-025", "REQ-ACC-027",
               "REQ-ACC-031", "REQ-ACC-034"]   # protocol.md section 1 / gen/protocol.json

OUT_FIELDS = ["mode", "target_accel", "time_gap", "fault_indicator", "deactivation_notice",
              "vehicle_detected", "takeover_request"]
ACTIVE = ("ACTIVE_SPEED", "ACTIVE_FOLLOW")
V_OFF, TTC_TH = 5.56, 2.5


# ---- selection and builds ------------------------------------------------------

def selected_rows() -> list[dict]:
    """status=ran, killed_by_base empty, killed_by_ai non-empty (18 rows)."""
    with MUTANTS_CSV.open(encoding="utf-8") as f:
        return [r for r in csv.DictReader(f)
                if r["status"] == "ran" and not r["killed_by_base"] and r["killed_by_ai"]]


def mutants_by_id(ids: list[str]) -> dict[str, Mutant]:
    """Regenerate mutants like gate 2 and check each against results/mutants.csv."""
    tb = u1.target_build()
    known = {r.id for r in load_requirements(tb.requirements, root=ROOT).items}
    tags = parse_files(tb.tag_files, known, root=tb.src_root)
    ms = {m.id: m for m in generate(tags, tb.src_root)}
    with MUTANTS_CSV.open(encoding="utf-8") as f:
        rows = {r["id"]: r for r in csv.DictReader(f)}
    for mid in ids:
        m, r = ms[mid], rows[mid]
        got = (m.function, m.operator, str(m.line), str(m.col), m.original, m.replacement,
               " ".join(m.targets))
        want = (r["function"], r["operator"], r["line"], r["col"], r["original"], r["replacement"],
                r["targets"])
        if got != want:
            raise SystemExit(f"{mid}: regenerated mutant {got} != results/mutants.csv {want}")
    return ms


def build_original() -> Path:
    lib, err = build_lib(u1.target_build(), BUILD / "orig")
    if lib is None:
        raise SystemExit(f"original build failed:\n{err}")
    return lib


def build_mutant(m: Mutant) -> Path:
    tb = u1.target_build()
    rel = next(s for s in tb.sources if Path(s).as_posix() == m.path)
    text = (tb.src_root / rel).read_text(encoding="utf-8")
    lib, err = build_lib(tb, BUILD / m.id, override=(rel, m.apply(text)))
    if lib is None:
        raise SystemExit(f"{m.id} build failed:\n{err}")
    return lib


# ---- trajectory ------------------------------------------------------------------

def _py(target, kind: str, name: str, raw):
    f = target.fields[kind][name]
    if "enum" in f:
        return target.enum_name(f["enum"], raw)
    if isinstance(raw, float) and math.isnan(raw):
        return "NaN"
    return raw


def trajectory(scn: dict, lib: Path) -> list[dict]:
    """Same input semantics as runner.scenario_runner.run_scenario (sticky `in`, first-cycle
    `pulse`, `repeat`). Per cycle: step, inputs, prev (state before), out, and the checks that
    are evaluated on that cycle (expect: every cycle; expect_last: last cycle;
    expect_eventually: every cycle of the step, flagged)."""
    t = load_target(scn["target"], lib)
    state = t.init()
    for k, v in (scn.get("initial_state") or {}).items():
        setattr(state, k, _value_for(t, "state", k, v, "initial_state"))
    held = {k: _value_for(t, "input", k, v, "defaults") for k, v in (scn.get("defaults") or {}).items()}
    rows, cycle = [], 0
    for i, st in enumerate(scn["steps"]):
        held.update({k: _value_for(t, "input", k, v, "in") for k, v in (st.get("in") or {}).items()})
        pulse = {k: _value_for(t, "input", k, v, "pulse") for k, v in (st.get("pulse") or {}).items()}
        rep = st.get("repeat", 1)
        for r in range(rep):
            vals = {**held, **(pulse if r == 0 else {})}
            inp = t.Input(**vals)
            prev = {"mode": _py(t, "state", "mode", state.mode), "target_accel": state.target_accel}
            out, state = t.step(state, inp)
            checks = []
            for where in WHERES:
                if where == "expect_last" and r != rep - 1:
                    continue
                for chk in st.get(where) or []:
                    ok, actual, _ = _judge(t, chk, out)
                    checks.append({"where": where, "chk": chk, "ok": ok})
            rows.append({"cycle": cycle, "step": i, "rep": r, "inp": dict(vals),
                         "prev": prev, "out": {n: _py(t, "output", n, getattr(out, n)) for n in OUT_FIELDS},
                         "checks": checks})
            cycle += 1
    return rows


def expect_form(chk: dict) -> str:
    op = next(k for k in ("eq", "ne", "lt", "le", "gt", "ge", "in") if k in chk)
    s = f"{op} {chk[op]}"
    if "tol" in chk:
        s += f" tol {chk['tol']}"
    return s


# ---- main event --------------------------------------------------------------------
# The main event of a scenario is the first cycle where the condition of its event
# requirement holds, evaluated on the ORIGINAL library's trajectory (inputs of the cycle,
# prev = state before the cycle, out = original output of the cycle). Conditions are the
# requirement texts / definitions.terms / definitions.priority of requirements.yaml.
# If the primary condition never holds (negative tests), the fallback "trigger" rule from
# the scenario title is used; if that never holds either the event is "none".

def _nan(x) -> bool:
    return isinstance(x, float) and math.isnan(x)


def plausible(inp: dict, prev_mode: str) -> bool:
    v = inp["v_ego"]
    if _nan(v) or not 0 <= v <= 70:
        return False
    if inp["lead_detected"] and inp["range_valid"]:
        c, dv = inp["c"], inp["dv"]
        if _nan(c) or _nan(dv) or not 0 <= c <= 250 or not -70 <= dv <= 70:
            return False
    vs = inp["v_set"]
    if prev_mode in ACTIVE and (_nan(vs) or not 8.33 <= vs <= 41.67):
        return False
    if prev_mode == "STANDBY" and inp["btn_set"] and _nan(vs):
        return False
    return True


def fault_condition(inp: dict, prev_mode: str) -> bool:
    return (not inp["sensor_valid"]) or inp["engine_fault"] or inp["brake_fault"] or not plausible(inp, prev_mode)


def imminent(inp: dict) -> bool:
    c, dv = inp["c"], inp["dv"]
    if not (inp["lead_detected"] and inp["range_valid"]) or _nan(c) or _nan(dv) or not dv < 0:
        return False
    return c / (-dv) < TTC_TH


def ttc_defined(inp: dict) -> bool:
    return inp["lead_detected"] and inp["range_valid"] and not _nan(inp["dv"]) and inp["dv"] < 0


def transition_conditions(inp: dict, pm: str) -> list[str]:
    """definitions.priority conditions that hold this cycle, given prev.mode."""
    v = inp["v_ego"]
    conds = []
    if pm != "OFF" and inp["btn_off"]:
        conds.append("OFF")
    if pm in ("STANDBY", *ACTIVE) and fault_condition(inp, pm):
        conds.append("FAULT")
    if pm in ACTIVE and inp["driver_brake"]:
        conds.append("BRAKE")
    if pm in ACTIVE and inp["btn_cancel"]:
        conds.append("CANCEL")
    if pm in ACTIVE and not _nan(v) and v < V_OFF:
        conds.append("LOWSPEED")
    if pm == "STANDBY" and inp["btn_set"]:
        conds.append("SET")
    if pm == "OFF" and inp["btn_on"]:
        conds.append("ON")
    return conds


def priority_inputs(inp: dict, pm: str) -> list[str]:
    """Inputs of the definitions.priority list that are asserted, whatever prev.mode is."""
    v = inp["v_ego"]
    named = [("OFF", inp["btn_off"]), ("FAULT", fault_condition(inp, pm)), ("BRAKE", inp["driver_brake"]),
             ("CANCEL", inp["btn_cancel"]), ("LOWSPEED", not _nan(v) and v < V_OFF),
             ("SET", inp["btn_set"]), ("ON", inp["btn_on"])]
    return [n for n, on in named if on]


def entry_010(row: dict) -> bool:
    """REQ-ACC-010 applied: ACTIVE -> STANDBY by v_ego < v_off with no higher-priority condition."""
    inp, pm, m = row["inp"], row["prev"]["mode"], row["out"]["mode"]
    conds = transition_conditions(inp, pm)
    return pm in ACTIVE and m == "STANDBY" and "LOWSPEED" in conds and not {"OFF", "FAULT", "BRAKE", "CANCEL"} & set(conds)


def releasing(row: dict) -> bool:
    inp, pm, m, ap = row["inp"], row["prev"]["mode"], row["out"]["mode"], row["prev"]["target_accel"]
    if m not in ("STANDBY", "FAULT"):
        return False
    system_exit = pm in ACTIVE and ((m == "FAULT" and fault_condition(inp, pm)) or (m == "STANDBY" and entry_010(row)))
    return system_exit or (pm in ("STANDBY", "FAULT") and ap < 0)


# req -> (primary description, primary predicate, fallback description, fallback predicate)
EVENT_RULES = {
    "REQ-ACC-004": ("prev.mode != OFF and btn_off",
                    lambda r: r["prev"]["mode"] != "OFF" and r["inp"]["btn_off"],
                    "btn_off", lambda r: r["inp"]["btn_off"]),
    "REQ-ACC-007": ("prev.mode ACTIVE and driver_brake",
                    lambda r: r["prev"]["mode"] in ACTIVE and r["inp"]["driver_brake"],
                    "driver_brake", lambda r: r["inp"]["driver_brake"]),
    "REQ-ACC-013": ("prev.mode STANDBY/ACTIVE and fault_condition",
                    lambda r: r["prev"]["mode"] in ("STANDBY", *ACTIVE) and fault_condition(r["inp"], r["prev"]["mode"]),
                    "fault_condition", lambda r: fault_condition(r["inp"], r["prev"]["mode"])),
    "REQ-ACC-016": (">=2 priority conditions hold (given prev.mode)",
                    lambda r: len(transition_conditions(r["inp"], r["prev"]["mode"])) >= 2,
                    ">=2 priority-list inputs asserted at once, ignoring prev.mode",
                    lambda r: len(priority_inputs(r["inp"], r["prev"]["mode"])) >= 2),
    "REQ-ACC-027": ("releasing (first cycle = system_exit or continued release)",
                    releasing, None, None),
    "REQ-ACC-031": ("entry cycle: REQ-ACC-010 applied (ACTIVE->STANDBY by v_ego < v_off)",
                    entry_010, None, None),
    "REQ-ACC-034": ("mode ACTIVE and imminent and not accel_override",
                    lambda r: r["out"]["mode"] in ACTIVE and imminent(r["inp"]) and not r["inp"]["accel_override"],
                    "mode ACTIVE and imminent (TTC < 2.5), else ACTIVE and TTC defined (lead approaching)",
                    lambda r: r["out"]["mode"] in ACTIVE and (imminent(r["inp"]) or ttc_defined(r["inp"]))),
}


def main_event(req: str, orig_traj: list[dict]) -> tuple[int | None, str]:
    desc, pred, fdesc, fpred = EVENT_RULES[req]
    for r in orig_traj:
        if pred(r):
            return r["cycle"], f"primary: {desc}"
    if fpred:
        for r in orig_traj:
            if fpred(r):
                return r["cycle"], f"fallback: {fdesc}"
    return None, f"none (primary never holds: {desc})"


def phase(cycle: int, event: int | None) -> str:
    if event is None:
        return "no-event"
    return "pre" if cycle < event else "event" if cycle == event else "post"


def event_req(scn: dict, mutant_targets: list[str]) -> str:
    """Requirement whose condition defines the main event: the mutant's pilot target that the
    scenario verifies (falls back to the first pilot target the scenario verifies)."""
    for r in mutant_targets:
        if r in TARGET_REQS and r in scn["verifies"]:
            return r
    for r in scn["verifies"]:
        if r in EVENT_RULES:
            return r
    raise SystemExit(f"{scn['id']}: no event requirement among {scn['verifies']} / {mutant_targets}")


def load(path: Path) -> dict:
    return load_scenario(path)
