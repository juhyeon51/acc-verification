"""Post-seal exploration U28 (poster material): per-cycle mode of mutant M0014 vs original.

    .venv/bin/python tools/explore/u28/trace_m0014.py

Same approach as U27 (tools/explore/u27/trace_m0146.py): M0014 is regenerated with
mutation.mutants.generate and checked against results/mutants.csv, then built like gate 2
(traceability.gates.build_lib with an override copy of the source; src/ is never edited) into
build-explore/u28/{orig,M0014}/. The cycle loop mirrors runner.trace_scenario.trace so that raw
output structs are available for runner.scenario_runner._judge (all checks, incl. enum mode);
its mode/target_accel columns are cross-checked against trace(). Scenario verdicts come from
run_scenario.

Outputs: results/explore/u28_m0014_trace/trace.csv, run.json
"""
from __future__ import annotations

import csv
import io
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from mutation.mutants import generate  # noqa: E402
from runner.scenario_runner import (SUPPORTED_OPS, _judge, _validate, _value_for,  # noqa: E402
                                    load_scenario, load_target, run_scenario)
from runner.trace_scenario import trace  # noqa: E402
from traceability.gates import TargetBuild, build_lib  # noqa: E402
from traceability.requirements_loader import load_requirements  # noqa: E402
from traceability.tags import parse_files  # noqa: E402

MID = "M0014"
SCENARIOS = [
    ROOT / "tests/baseline/acc/scenarios/BL-004-01.json",
    ROOT / "gen/runs/20261126T152900Z-856565/scenarios/AI-20261126T152900Z-856565-0001.json",
]
BUILD = ROOT / "build-explore" / "u28"
OUT = ROOT / "results" / "explore" / "u28_m0014_trace"
# Button and brake inputs reported in the `inputs` column when true.
EVENT_INPUTS = ("btn_on", "btn_off", "btn_set", "btn_cancel", "btn_gap", "driver_brake")


def short(sid: str) -> str:
    return "AI-" + sid.split("-")[-1] if sid.startswith("AI-") else sid


def mutant():
    tb = TargetBuild.load("acc", None)
    known = {r.id for r in load_requirements(tb.requirements, root=ROOT).items}
    tags = parse_files(tb.tag_files, known, root=tb.src_root)
    m = {x.id: x for x in generate(tags, tb.src_root)}[MID]
    with (ROOT / "results" / "mutants.csv").open(encoding="utf-8") as f:
        row = next(r for r in csv.DictReader(f) if r["id"] == MID)
    got = (m.function, m.operator, str(m.line), str(m.col), m.original, m.replacement)
    want = (row["function"], row["operator"], row["line"], row["col"], row["original"], row["replacement"])
    if got != want:
        raise SystemExit(f"{MID}: regenerated {got} != mutants.csv {want}")
    return tb, m, row


def build(tb, name: str, m=None) -> Path:
    override = None
    if m is not None:
        rel = next(s for s in tb.sources if Path(s).as_posix() == m.path)
        override = (rel, m.apply((tb.src_root / rel).read_text(encoding="utf-8")))
    lib, err = build_lib(tb, BUILD / name, override=override)
    if lib is None:
        raise SystemExit(f"{name} build failed:\n{err}")
    return lib


def run_cycles(scn: dict, lib: Path):
    """Mirror of runner.trace_scenario.trace returning (target, [(inp, out)]) per cycle."""
    target = load_target(scn.get("target"), lib)
    _validate(target, scn)
    state = target.init()
    for k, v in (scn.get("initial_state") or {}).items():
        setattr(state, k, _value_for(target, "state", k, v, "initial_state"))
    held = {k: _value_for(target, "input", k, v, "defaults") for k, v in (scn.get("defaults") or {}).items()}
    res = []
    for st in scn["steps"]:
        held.update({k: _value_for(target, "input", k, v, "in") for k, v in (st.get("in") or {}).items()})
        pulse = {k: _value_for(target, "input", k, v, "pulse") for k, v in (st.get("pulse") or {}).items()}
        for r in range(st.get("repeat", 1)):
            inp = target.Input(**{**held, **(pulse if r == 0 else {})})
            out, state = target.step(state, inp)
            res.append((inp, out))
    return target, res


def trace_rows(scn: dict, lib: Path) -> list[dict]:
    buf = io.StringIO()
    trace(scn, csv.writer(buf, lineterminator="\n"), lib)
    return list(csv.DictReader(io.StringIO(buf.getvalue())))


def cycle_meta(scn: dict):
    """cycle -> (note, [(where, check)]) for all checks evaluated in that cycle."""
    res, cyc = {}, 0
    for st in scn["steps"]:
        rep = st.get("repeat", 1)
        for r in range(rep):
            cs = [("expect", c) for c in st.get("expect") or []]
            if r == rep - 1:
                cs += [("expect_last", c) for c in st.get("expect_last") or []]
            cs += [("eventually", c) for c in st.get("expect_eventually") or []]
            res[cyc] = (st.get("note", ""), cs)
            cyc += 1
    return res


def fmt_check(where: str, ck: dict) -> str:
    op = next(k for k in SUPPORTED_OPS if k in ck)
    s = f"{ck['out']} {op} {ck[op]}"
    return s if where == "expect" else f"{where}:{s}"


def main() -> None:
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    OUT.mkdir(parents=True, exist_ok=True)
    tb, m, row = mutant()
    libs = {"orig": build(tb, "orig"), "mut": build(tb, MID, m)}

    header = ["scenario", "cycle", "note", "inputs", "mode_orig", "mode_mut",
              "target_accel_orig", "target_accel_mut", "expect", "pass_orig", "pass_mut"]
    out_rows, verdicts, per_scn = [], {}, {}
    for path in SCENARIOS:
        scn = load_scenario(path)
        sid = short(scn["id"])
        meta = cycle_meta(scn)
        runs = {k: run_cycles(scn, lib) for k, lib in libs.items()}
        # Cross-check the mirrored loop against runner.trace_scenario.trace.
        for k, lib in libs.items():
            tr = trace_rows(scn, lib)
            tgt, cyc = runs[k]
            mine = [(tgt.enum_name(tgt.fields["output"]["mode"]["enum"], o.mode), repr(o.target_accel))
                    for _, o in cyc]
            theirs = [(r["out.mode"], r["out.target_accel"]) for r in tr]
            if mine != theirs:
                raise SystemExit(f"{sid}/{k}: mirrored loop differs from trace()")
        (to, co), (tm, cm) = runs["orig"], runs["mut"]
        fail_cycles = {"orig": [], "mut": []}
        for c, ((ia, oa), (_, ob)) in enumerate(zip(co, cm)):
            note, checks = meta[c]
            ins = "+".join(n for n in EVENT_INPUTS if getattr(ia, n)) or "none"
            po = [_judge(to, ck, oa)[0] for _, ck in checks]
            pm = [_judge(tm, ck, ob)[0] for _, ck in checks]
            if checks and not all(po):
                fail_cycles["orig"].append(c)
            if checks and not all(pm):
                fail_cycles["mut"].append(c)
            mode = lambda t, o: t.enum_name(t.fields["output"]["mode"]["enum"], o.mode)  # noqa: E731
            out_rows.append([sid, c, note, ins, mode(to, oa), mode(tm, ob),
                             repr(oa.target_accel), repr(ob.target_accel),
                             "; ".join(fmt_check(w, ck) for w, ck in checks) or "none",
                             str(all(po)) if po else "", str(all(pm)) if pm else ""])
        verdicts[sid] = {k: run_scenario(scn, lib).outcome for k, lib in libs.items()}
        per_scn[sid] = {"cycles": len(co), "fail_cycles": fail_cycles,
                        "mode_diff_cycles": [r[1] for r in out_rows if r[0] == sid and r[4] != r[5]],
                        "accel_diff_cycles": [r[1] for r in out_rows if r[0] == sid and r[6] != r[7]]}

    with (OUT / "trace.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(out_rows)

    killers_ai = [x.split("(")[0] for x in row["killed_by_ai"].split()]
    killers_base = [x.split("(")[0] for x in row["killed_by_base"].split()]
    expected = {"BL-004-01": {"orig": "pass", "mut": "pass"}, "AI-0001": {"orig": "pass", "mut": "fail"}}
    csv_view = {"BL-004-01_killed": "BL-004-01" in killers_base,
                "AI-0001_killed": any(k.endswith("-0001") for k in killers_ai)}
    consistent = verdicts == expected and csv_view == {"BL-004-01_killed": False, "AI-0001_killed": True}
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout
    (OUT / "run.json").write_text(json.dumps({
        "started": started, "finished": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "git": {"head": head, "dirty_paths": [l[3:] for l in dirty.splitlines()]},
        "mutant": {k: row[k] for k in ("id", "function", "targets", "operator", "line", "col",
                                       "original", "replacement", "killed_by_base", "killed_by_ai")},
        "libs": {k: str(v.relative_to(ROOT)) for k, v in libs.items()},
        "verdicts": verdicts, "mutants_csv_view": csv_view, "consistent": consistent,
        "scenarios": per_scn}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"verdicts": verdicts, "csv": csv_view, "consistent": consistent, "scenarios": per_scn},
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
