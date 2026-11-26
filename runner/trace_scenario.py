"""Trace a C1 `scenario/1` run cycle by cycle as CSV on stdout. No judging.

Usage:
    python -m runner.trace_scenario <scenario.json> [--library PATH]

Columns: cycle, step, in.<field> for every input field, out.<field> for every
output field (descriptor order). Enum fields are written by name, NaN as "NaN".
`expect*` entries in the scenario are ignored.

Reuses runner/scenario_runner.py (load, validation, value conversion, target
init/step). The cycle loop mirrors run_scenario(): inputs are held across
steps, `pulse` applies to the first cycle of its step only, `repeat` cycles per
step. scenario_runner.py is not modified.
"""
from __future__ import annotations

import argparse
import csv
import math
import sys

from runner.scenario_runner import (ScenarioError, TargetError, _validate, _value_for,
                                    load_scenario, load_target)


def _cell(target, kind: str, name: str, raw):
    f = target.fields[kind][name]
    if "enum" in f:
        return target.enum_name(f["enum"], raw)
    if isinstance(raw, float):
        return "NaN" if math.isnan(raw) else repr(raw)
    return raw


def trace(scn: dict, writer, library=None) -> int:
    """Run the scenario and write one row per cycle. Returns the number of cycles."""
    target = load_target(scn.get("target"), library)
    _validate(target, scn)
    in_names = list(target.fields["input"])
    out_names = list(target.fields["output"])
    writer.writerow(["cycle", "step", *(f"in.{n}" for n in in_names), *(f"out.{n}" for n in out_names)])

    state = target.init()
    for k, v in (scn.get("initial_state") or {}).items():
        setattr(state, k, _value_for(target, "state", k, v, "initial_state"))
    held = {k: _value_for(target, "input", k, v, "defaults") for k, v in (scn.get("defaults") or {}).items()}
    cycle = 0
    for i, st in enumerate(scn["steps"]):
        held.update({k: _value_for(target, "input", k, v, "in") for k, v in (st.get("in") or {}).items()})
        pulse = {k: _value_for(target, "input", k, v, "pulse") for k, v in (st.get("pulse") or {}).items()}
        for r in range(st.get("repeat", 1)):
            inp = target.Input(**{**held, **(pulse if r == 0 else {})})
            out, state = target.step(state, inp)
            writer.writerow([cycle, i,
                             *(_cell(target, "input", n, getattr(inp, n)) for n in in_names),
                             *(_cell(target, "output", n, getattr(out, n)) for n in out_names)])
            cycle += 1
    return cycle


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("scenario", help="path to a scenario/1 JSON file")
    ap.add_argument("--library", help="shared library to load instead of the descriptor's")
    args = ap.parse_args(argv)
    try:
        scn = load_scenario(args.scenario)
        trace(scn, csv.writer(sys.stdout, lineterminator="\n"), args.library)
    except (ScenarioError, TargetError, OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
