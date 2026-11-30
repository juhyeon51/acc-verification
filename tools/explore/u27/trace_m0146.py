"""Post-seal exploration U27 (poster material): per-cycle trajectory of mutant M0146 vs original.

    .venv/bin/python tools/explore/u27/trace_m0146.py

M0146 is regenerated with mutation.mutants.generate and checked against results/mutants.csv,
then built like gate 2 (traceability.gates.build_lib with an override copy of the source;
src/ is never edited) into build-explore/u27/{orig,M0146}/. Both scenarios are traced with
runner.trace_scenario.trace and judged with runner.scenario_runner (run_scenario for the
scenario verdict, _judge for the per-cycle target_accel check).

Outputs: results/explore/u27_m0146_trace/trace.csv, run.json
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
from runner.scenario_runner import _judge, load_scenario, load_target, run_scenario  # noqa: E402
from runner.trace_scenario import trace  # noqa: E402
from traceability.gates import TargetBuild, build_lib  # noqa: E402
from traceability.requirements_loader import load_requirements  # noqa: E402
from traceability.tags import parse_files  # noqa: E402

MID = "M0146"
SCENARIOS = [
    ROOT / "gen/runs/20261126T152900Z-856565/scenarios/AI-20261126T152900Z-856565-0041.json",
    ROOT / "tests/baseline/acc/scenarios/BL-025-04.json",
]
BUILD = ROOT / "build-explore" / "u27"
OUT = ROOT / "results" / "explore" / "u27_m0146_trace"
OPS = ("eq", "ne", "lt", "le", "gt", "ge", "in")

# Constants copied from src/acc.c (definitions.*), used only to report da_max / A_max / D_max.
T_CYCLE, V_EGO_MIN, V_EGO_MAX = 0.05, 0.0, 70.0


def lin(v: float, y5: float, y20: float) -> float:
    if v <= 5.0:
        return y5
    if v >= 20.0:
        return y20
    return y5 + (y20 - y5) * (v - 5.0) / 15.0


def limits(v: float) -> tuple[float, float, float]:
    """(da_max, A_max, D_max) as computed by accel_step_limit / apply_absolute_limits."""
    ok = V_EGO_MIN <= v <= V_EGO_MAX
    return ((lin(v, 5.0, 2.5) if ok else 2.5) * T_CYCLE,
            lin(v, 4.0, 2.0) if ok else 2.0,
            lin(v, 5.0, 3.5) if ok else 5.0)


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


def rows_of(scn: dict, lib: Path) -> list[dict]:
    buf = io.StringIO()
    trace(scn, csv.writer(buf, lineterminator="\n"), lib)
    return list(csv.DictReader(io.StringIO(buf.getvalue())))


class _Out:
    """Minimal output object for _judge (target_accel only)."""

    def __init__(self, a: float):
        self.target_accel = a


def cycle_checks(scn: dict) -> dict[int, list[tuple[str, dict]]]:
    """cycle -> [(where, check)] for target_accel checks evaluated in that cycle."""
    res: dict[int, list] = {}
    cyc = 0
    for st in scn["steps"]:
        rep = st.get("repeat", 1)
        for r in range(rep):
            cs = [("expect", c) for c in st.get("expect") or [] if c.get("out") == "target_accel"]
            if r == rep - 1:
                cs += [("expect_last", c) for c in st.get("expect_last") or [] if c.get("out") == "target_accel"]
            cs += [("eventually", c) for c in st.get("expect_eventually") or [] if c.get("out") == "target_accel"]
            res[cyc] = cs
            cyc += 1
    return res


def bounds(op: str, v) -> tuple[str, str]:
    if op == "in":
        return repr(float(v[0])), repr(float(v[1]))
    if op in ("eq", "ne"):
        return repr(float(v)), repr(float(v))
    if op in ("le", "lt"):
        return "", repr(float(v))
    return repr(float(v)), ""


def main() -> None:
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    OUT.mkdir(parents=True, exist_ok=True)
    tb, m, row = mutant()
    libs = {"orig": build(tb, "orig"), "mut": build(tb, MID, m)}
    target = load_target("acc", libs["orig"])

    header = ["scenario", "cycle", "note", "v_ego", "da_max", "mode_orig", "a_orig", "mode_mut", "a_mut",
              "expect_kind", "expect_lo", "expect_hi", "pass_orig", "pass_mut"]
    out_rows, verdicts, last = [], {}, {}
    for path in SCENARIOS:
        scn = load_scenario(path)
        sid = short(scn["id"])
        notes, cyc = {}, 0
        for st in scn["steps"]:
            for _ in range(st.get("repeat", 1)):
                notes[cyc] = st.get("note", "")
                cyc += 1
        tr = {k: rows_of(scn, lib) for k, lib in libs.items()}
        chk = cycle_checks(scn)
        for o, u in zip(tr["orig"], tr["mut"]):
            c = int(o["cycle"])
            v = float(o["in.v_ego"])
            kinds, los, his, po, pm = [], [], [], [], []
            for where, ck in chk[c]:
                op = next(k for k in OPS if k in ck)
                lo, hi = bounds(op, ck[op])
                kinds.append(op if where == "expect" else f"{where}:{op}")
                los.append(lo)
                his.append(hi)
                po.append(_judge(target, ck, _Out(float(o["out.target_accel"])))[0])
                pm.append(_judge(target, ck, _Out(float(u["out.target_accel"])))[0])
            out_rows.append([sid, c, notes[c], o["in.v_ego"], repr(limits(v)[0]),
                             o["out.mode"], o["out.target_accel"], u["out.mode"], u["out.target_accel"],
                             ";".join(kinds) or "none", ";".join(los), ";".join(his),
                             str(all(po)) if po else "", str(all(pm)) if pm else ""])
        verdicts[sid] = {k: run_scenario(scn, lib).outcome for k, lib in libs.items()}
        lo_, la_ = tr["orig"][-1], tr["mut"][-1]
        da, amax, dmax = limits(float(lo_["in.v_ego"]))
        last[sid] = {"cycle": int(lo_["cycle"]), "v_ego": float(lo_["in.v_ego"]), "da_max": da,
                     "A_max": amax, "D_max": dmax, "a_orig": float(lo_["out.target_accel"]),
                     "a_mut": float(la_["out.target_accel"]),
                     "mode_diff_cycles": sum(x["out.mode"] != y["out.mode"] for x, y in zip(tr["orig"], tr["mut"])),
                     "first_a_diff_cycle": next((int(x["cycle"]) for x, y in zip(tr["orig"], tr["mut"])
                                                 if x["out.target_accel"] != y["out.target_accel"]), None)}

    with (OUT / "trace.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(out_rows)

    killers_ai = [x.split("(")[0] for x in row["killed_by_ai"].split()]
    killers_base = [x.split("(")[0] for x in row["killed_by_base"].split()]
    expected = {"AI-0041": {"orig": "pass", "mut": "pass"}, "BL-025-04": {"orig": "pass", "mut": "fail"}}
    csv_view = {"AI-0041_killed": any(k.endswith("-0041") for k in killers_ai),
                "BL-025-04_killed": "BL-025-04" in killers_base}
    consistent = verdicts == expected and csv_view == {"AI-0041_killed": False, "BL-025-04_killed": True}
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout
    (OUT / "run.json").write_text(json.dumps({
        "started": started, "finished": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "git": {"head": head, "dirty_paths": [l[3:] for l in dirty.splitlines()]},
        "mutant": {k: row[k] for k in ("id", "function", "targets", "operator", "line", "col",
                                       "original", "replacement", "killed_by_base", "killed_by_ai")},
        "libs": {k: str(v.relative_to(ROOT)) for k, v in libs.items()},
        "verdicts": verdicts, "mutants_csv_view": csv_view, "consistent": consistent,
        "last_cycle": last}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"verdicts": verdicts, "csv": csv_view, "consistent": consistent, "last": last},
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
