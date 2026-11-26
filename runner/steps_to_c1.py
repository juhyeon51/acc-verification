"""Convert baseline-test scenario lists into C1 `scenario/1` JSON files.

Input format (one entry per scenario):

    {"id": "TC-ACC-0001", "verifies": ["REQ-ACC-001"], "title": "...",
     "steps": [{"n": 3, "inputs": {"v_ego": 20.0}, "expect": {"mode": ("eq", "OFF")}}, ...]}

Rules:
  - inputs start from `defaults`; a step's `inputs` stay in effect for later steps (sticky),
    except the buttons in BUTTONS, which are true only in that step (C1 `pulse`)
  - a step with a button set to true must have n == 1: a button event is true for one
    cycle only (requirements assumption A-02), so "pressed for n cycles" is refused
    rather than guessed
  - `n` cycles with the same inputs; `expect` applies to all n cycles (C1 `expect`)
  - expect values: ("eq", x), ("approx", x) (tol 1e-6), ("le", x), ("ge", x),
    ("between", lo, hi); a field may also map to a list of such tuples
  - float("nan") in inputs is written as the string "NaN" (C1 D-1); NaN in expectations
    and infinity anywhere are errors

Expected values are copied, never computed. Uses runner/scenario_builder.py.
"""
from __future__ import annotations

import math
from pathlib import Path

from runner.scenario_builder import ROOT, ScenarioBuilder, ScenarioBuildError

ACC_TARGET = "runner/targets/acc.target.json"
BUTTONS = ("btn_on", "btn_off", "btn_set", "btn_cancel", "btn_gap")
APPROX_TOL = 1e-6


def _number(x, where: str):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        raise ScenarioBuildError(f"{where}: needs a finite number, got {x!r}")
    return x


def _check(field: str, spec, where: str) -> dict:
    if not isinstance(spec, (tuple, list)) or not spec or not isinstance(spec[0], str):
        raise ScenarioBuildError(f"{where}: expectation must be a tuple like ('eq', x), got {spec!r}")
    op, args = spec[0], tuple(spec[1:])
    arity = {"eq": 1, "approx": 1, "le": 1, "ge": 1, "between": 2}
    if op not in arity:
        raise ScenarioBuildError(f"{where}: unknown operator {op!r} (use {sorted(arity)})")
    if len(args) != arity[op]:
        raise ScenarioBuildError(f"{where}: {op!r} takes {arity[op]} value(s), got {len(args)}")
    if op == "eq":
        x = args[0]
        if isinstance(x, float) and not math.isfinite(x):
            raise ScenarioBuildError(f"{where}: NaN/infinity cannot be an expected value")
        return {"out": field, "eq": x}
    if op == "approx":
        return {"out": field, "eq": _number(args[0], where), "tol": APPROX_TOL}
    if op in ("le", "ge"):
        return {"out": field, op: _number(args[0], where)}
    lo, hi = (_number(a, where) for a in args)
    if lo > hi:
        raise ScenarioBuildError(f"{where}: between needs lo <= hi, got {lo}, {hi}")
    return {"out": field, "in": [lo, hi]}


def _checks(expect, where: str) -> list[dict]:
    if expect is None:
        return []
    if not isinstance(expect, dict):
        raise ScenarioBuildError(f"{where}: expect must be a dict of output -> tuple")
    out = []
    for field, spec in expect.items():
        specs = spec if isinstance(spec, list) else [spec]
        out.extend(_check(field, s, f"{where} {field}") for s in specs)
    return out


def to_builder(scn: dict, defaults: dict, target=ACC_TARGET) -> ScenarioBuilder:
    sid = scn.get("id", "?")
    missing = [k for k in ("id", "verifies", "steps") if k not in scn]
    if missing:
        raise ScenarioBuildError(f"{sid}: missing key(s) {missing}")
    pressed_by_default = [b for b in BUTTONS if defaults.get(b)]
    if pressed_by_default:
        raise ScenarioBuildError(f"{sid}: buttons cannot be true in defaults: {pressed_by_default}")
    b = ScenarioBuilder(target, id=scn["id"], title=scn.get("title", ""),
                        verifies=list(scn["verifies"]), origin="human", defaults=dict(defaults))
    for i, st in enumerate(scn["steps"]):
        where = f"{sid} step {i}"
        unknown = set(st) - {"n", "inputs", "expect"}
        if unknown:
            raise ScenarioBuildError(f"{where}: unknown key(s) {sorted(unknown)}")
        n = st.get("n", 1)
        inputs = dict(st.get("inputs") or {})
        pulse = {k: inputs.pop(k) for k in BUTTONS if k in inputs}
        pressed = {k: v for k, v in pulse.items() if v is True}
        if any(v is not True and v is not False for v in pulse.values()):
            raise ScenarioBuildError(f"{where}: buttons must be True/False, got {pulse}")
        if pressed and n != 1:
            raise ScenarioBuildError(
                f"{where}: button(s) {sorted(pressed)} pressed with n={n}; a button event lasts one "
                f"cycle (A-02), so put the press in its own step with n=1")
        b.step(in_=inputs or None, pulse=pressed or None, repeat=n,
               expect=_checks(st.get("expect"), where) or None)
    return b


def write_all(scenarios, defaults, out_dir, *, target=ACC_TARGET) -> list[Path]:
    """Write one `<id>.json` per scenario into out_dir. All are checked before any is written."""
    builders = [to_builder(s, defaults, target) for s in scenarios]
    ids = [b.id for b in builders]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        raise ScenarioBuildError(f"duplicate scenario id(s): {dup}")
    for b in builders:
        b.to_dict()  # raises on unset inputs before anything is written
    d = Path(out_dir) if Path(out_dir).is_absolute() else ROOT / out_dir
    existing = sorted(i for i in ids if (d / f"{i}.json").exists())
    if existing:
        raise ScenarioBuildError(f"already in {d}: {existing}; nothing written")
    return [b.save(d) for b in builders]
