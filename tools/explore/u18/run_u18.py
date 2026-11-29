"""Post-seal exploration U18: REQ-ACC-025 property checker on original and 025 mutants.

    .venv/bin/python tools/explore/u18/run_u18.py

[0] target_accel check cycles in the 025 tests (scenario JSON, steps/repeat only)
[2] checker on U8 trajectories (build-explore/u8/inputs + outputs, 98 scenarios, read only)
[3] the 4 mutants with REQ-ACC-025 in results/mutants.csv targets, built like gate 2
    (mutation.mutants.generate + traceability.gates.build_lib with an override copy of the
    source; src/ is never edited) into build-explore/u18/<id>/. Trajectories from
    runner.trace_scenario.trace for (a) the 9 tests verifying 025 and (b) all 98 scenarios,
    plus tests/explore/u1_killers/U1-M0144-01.json. The checker sees only the trajectory CSV.
Outputs: results/explore/u18/*.json, build-explore/u18/traces/<lib>/<id>.csv
"""
from __future__ import annotations

import csv
import io
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

import prop025 as P  # noqa: E402
from mutation.mutants import generate  # noqa: E402
from runner.scenario_runner import load_scenario  # noqa: E402
from runner.trace_scenario import trace  # noqa: E402
from traceability.gates import TargetBuild, build_lib  # noqa: E402
from traceability.requirements_loader import load_requirements  # noqa: E402
from traceability.tags import parse_files  # noqa: E402

RUN_ID = "20261126T152900Z-856565"
BASE_DIR = ROOT / "tests" / "baseline" / "acc" / "scenarios"
AI_DIR = ROOT / "gen" / "runs" / RUN_ID / "scenarios"
U8 = ROOT / "build-explore" / "u8"
U1_KILLER = ROOT / "tests" / "explore" / "u1_killers" / "U1-M0144-01.json"
BUILD = ROOT / "build-explore" / "u18"
TRACES = BUILD / "traces"
OUT = ROOT / "results" / "explore" / "u18"
REQ = "REQ-ACC-025"


def git_head() -> dict:
    h = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    st = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout
    return {"head": h, "dirty_paths": [l[3:] for l in st.splitlines()]}


def scenarios() -> list[tuple[str, str, Path, dict]]:
    out = []
    for g, d in (("base", BASE_DIR), ("ai", AI_DIR)):
        for p in sorted(d.glob("*.json")):
            scn = load_scenario(p)
            out.append((g, scn["id"], p, scn))
    return out


def short(sid: str) -> str:
    return sid.split("-")[-1] if sid.startswith("AI-") else sid


# ---------------------------------------------------------------- [0]
def ta_check_table(scns) -> list[dict]:
    rows = []
    for g, sid, p, scn in scns:
        if REQ not in scn.get("verifies", []):
            continue
        cyc, n_cyc, forms, items = 0, 0, [], 0
        for i, st in enumerate(scn["steps"]):
            rep = st.get("repeat", 1)
            ex = [c for c in st.get("expect") or [] if c.get("out") == "target_accel"]
            el = [c for c in st.get("expect_last") or [] if c.get("out") == "target_accel"]
            ev = [c for c in st.get("expect_eventually") or [] if c.get("out") == "target_accel"]
            cycles_here = set()
            for c in ex:
                cycles_here.update(range(cyc, cyc + rep))
            for c in el:
                cycles_here.add(cyc + rep - 1)
            for c in ev:
                cycles_here.update(range(cyc, cyc + rep))
            for where, cs in (("expect", ex), ("expect_last", el), ("expect_eventually", ev)):
                for c in cs:
                    op = next(k for k in ("eq", "ne", "lt", "le", "gt", "ge", "in") if k in c)
                    span = (f"c{cyc + rep - 1}" if where == "expect_last" or rep == 1
                            else f"c{cyc}-{cyc + rep - 1}")
                    forms.append({"step": i, "where": where, "cycles": span, "op": op, "value": c[op],
                                  "req": c.get("req")})
                    items += 1
            n_cyc += len(cycles_here)
            cyc += rep
        rows.append({"group": g, "test_id": sid, "short": short(sid), "cycles": cyc,
                     "ta_check_items": items, "ta_check_cycles": n_cyc, "forms": forms})
    return rows


# ---------------------------------------------------------------- helpers
def write_trace(scn: dict, lib: Path, dest: Path) -> int:
    buf = io.StringIO()
    n = trace(scn, csv.writer(buf, lineterminator="\n"), lib)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(buf.getvalue(), encoding="utf-8")
    return n


def check_file(path: Path, outputs: Path | None = None) -> dict:
    return P.summarize(P.check_trajectory(P.load_rows(path, outputs)))


def mutants_025():
    tb = TargetBuild.load("acc", None)
    known = {r.id for r in load_requirements(tb.requirements, root=ROOT).items}
    tags = parse_files(tb.tag_files, known, root=tb.src_root)
    ms = {m.id: m for m in generate(tags, tb.src_root)}
    with (ROOT / "results" / "mutants.csv").open(encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if REQ in r["targets"].split()]
    for r in rows:
        m = ms[r["id"]]
        got = (m.function, m.operator, str(m.line), str(m.col), m.original, m.replacement)
        want = (r["function"], r["operator"], r["line"], r["col"], r["original"], r["replacement"])
        if got != want:
            raise SystemExit(f"{r['id']}: regenerated {got} != mutants.csv {want}")
    return tb, ms, rows


def build(tb, name: str, m=None) -> Path:
    if m is None:
        lib, err = build_lib(tb, BUILD / name)
    else:
        rel = next(s for s in tb.sources if Path(s).as_posix() == m.path)
        text = (tb.src_root / rel).read_text(encoding="utf-8")
        lib, err = build_lib(tb, BUILD / name, override=(rel, m.apply(text)))
    if lib is None:
        raise SystemExit(f"{name} build failed:\n{err}")
    return lib


def killers(field: str) -> list[str]:
    return [short(x.split("(")[0]) for x in field.split()]


def main() -> None:
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    OUT.mkdir(parents=True, exist_ok=True)
    scns = scenarios()
    ids025 = [sid for g, sid, p, scn in scns if REQ in scn.get("verifies", [])]

    # [0]
    t0 = ta_check_table(scns)
    (OUT / "u18_0_ta_checks.json").write_text(json.dumps(t0, ensure_ascii=False, indent=1), encoding="utf-8")

    # [2] U8 trajectories
    orig_u8 = {}
    for g, sid, p, scn in scns:
        orig_u8[sid] = check_file(U8 / "inputs" / f"{sid}.csv", U8 / "outputs" / f"{sid}.csv")
    v2 = sum(s["violations"] for s in orig_u8.values())
    # first ACTIVE cycle of each ACTIVE run: previous cycle's mode and output (= a_prev)
    entries = []
    for g, sid, p, scn in scns:
        pm, pa = "OFF", P.A_PREV_FIRST_CALL
        for r in P.load_rows(U8 / "inputs" / f"{sid}.csv", U8 / "outputs" / f"{sid}.csv"):
            m = r["out"]["mode"]
            if m in P.ACTIVE and pm not in P.ACTIVE:
                entries.append({"id": short(sid), "cycle": r["cycle"], "prev_mode": pm, "a_prev": pa,
                                "accel_override": r["in"]["accel_override"]})
            pm, pa = m, r["out"]["target_accel"]
    (OUT / "u18_2_original_u8.json").write_text(json.dumps({
        "source": "build-explore/u8/inputs + outputs", "scenarios": len(orig_u8),
        "applicable_cycles": sum(s["applicable_cycles"] for s in orig_u8.values()),
        "empty_interval_cycles": sum(s["empty_interval_cycles"] for s in orig_u8.values()),
        "inhibit_cycles": sum(s["inhibit_cycles"] for s in orig_u8.values()),
        "violations": v2,
        "active_entries": {"count": len(entries),
                           "prev_mode": dict(__import__("collections").Counter(e["prev_mode"] for e in entries)),
                           "a_prev": dict(__import__("collections").Counter(str(e["a_prev"]) for e in entries)),
                           "with_override": sum(e["accel_override"] for e in entries), "list": entries},
        "per_scenario": orig_u8}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[2] U8 original: {len(orig_u8)} scenarios, violations {v2}")
    if v2:
        raise SystemExit("[2] violations on original trajectories: stop and report")

    # [3] build orig (consistency with U8 traces) + 4 mutants
    tb, ms, rows = mutants_025()
    libs = {"orig": build(tb, "orig")}
    for r in rows:
        libs[r["id"]] = build(tb, r["id"], ms[r["id"]])

    u1 = load_scenario(U1_KILLER)
    traced = {}
    for name, lib in libs.items():
        per = {}
        for g, sid, p, scn in scns:
            dest = TRACES / name / f"{sid}.csv"
            write_trace(scn, lib, dest)
            per[sid] = check_file(dest)
        dest = TRACES / name / f"{u1['id']}.csv"
        write_trace(u1, lib, dest)
        per[u1["id"]] = check_file(dest)
        traced[name] = per

    # orig trace (this run) == U8 trace, in.* and out.* columns
    same = {}
    for g, sid, p, scn in scns:
        with (TRACES / "orig" / f"{sid}.csv").open(encoding="utf-8") as f:
            mine = list(csv.DictReader(f))
        with (U8 / "inputs" / f"{sid}.csv").open(encoding="utf-8") as f:
            a = list(csv.DictReader(f))
        with (U8 / "outputs" / f"{sid}.csv").open(encoding="utf-8") as f:
            b = list(csv.DictReader(f))
        same[sid] = mine == [{**x, **y} for x, y in zip(a, b)]
    print(f"[3] orig traces equal U8: {sum(same.values())}/{len(same)}")

    def first_violation(per: dict, order: list[str]):
        for sid in order:
            if per[sid]["violations"]:
                c = per[sid]["violation_cycles"][0]
                return sid, c
        return None, None

    order98 = [sid for g, sid, p, scn in scns]

    def out_diff(name: str, sid: str) -> dict:
        """Cycles where the mutant trajectory's out.* differs from the original (this build)."""
        with (TRACES / "orig" / f"{sid}.csv").open(encoding="utf-8") as f:
            a = list(csv.DictReader(f))
        with (TRACES / name / f"{sid}.csv").open(encoding="utf-8") as f:
            b = list(csv.DictReader(f))
        cyc = [int(x["cycle"]) for x, y in zip(a, b)
               if any(x[k] != y[k] for k in x if k.startswith("out."))]
        ta = [int(x["cycle"]) for x, y in zip(a, b) if x["out.target_accel"] != y["out.target_accel"]]
        return {"out_diff_cycles": len(cyc), "first_out_diff_cycle": cyc[0] if cyc else None,
                "target_accel_diff_cycles": len(ta)}

    res = []
    for r in rows:
        per = traced[r["id"]]
        diffs = {sid: out_diff(r["id"], sid) for sid in order98 + [u1["id"]]}
        diff_sids = [s for s in order98 if diffs[s]["out_diff_cycles"]]
        fa_sid, fa_c = first_violation(per, ids025)
        viol_a = [sid for sid in ids025 if per[sid]["violations"]]
        viol_b = [sid for sid in order98 if per[sid]["violations"]]
        u1r = per[u1["id"]]
        res.append({
            "mutant": r["id"], "function": r["function"], "targets": r["targets"],
            "operator": r["operator"], "original": r["original"], "replacement": r["replacement"],
            "main_base_run": int(r["tests_run_base"]), "main_base_killers": killers(r["killed_by_base"]),
            "main_ai_run": int(r["tests_run_ai"]), "main_ai_killers": killers(r["killed_by_ai"]),
            "a_violating_tests": [short(s) for s in viol_a],
            "a_violation_cycles": {short(s): per[s]["violations"] for s in viol_a},
            "a_first": None if fa_sid is None else {"test": short(fa_sid), **fa_c},
            "b_violating_scenarios": [short(s) for s in viol_b],
            "b_violating_count": len(viol_b),
            "b_violating_base": sum(1 for s in viol_b if not s.startswith("AI-")),
            "b_violating_ai": sum(1 for s in viol_b if s.startswith("AI-")),
            "b_violation_cycles_total": sum(per[s]["violations"] for s in viol_b),
            "b_first": (lambda s, c: None if s is None else {"test": short(s), **c})(*first_violation(per, order98)),
            "u1_m0144_01": {"violations": u1r["violations"], "applicable_cycles": u1r["applicable_cycles"],
                            "violation_cycles": u1r["violation_cycles"], **diffs[u1["id"]]},
            "a_out_diff_tests": [short(s) for s in ids025 if diffs[s]["out_diff_cycles"]],
            "b_out_diff_count": len(diff_sids),
            "b_out_diff_scenarios": [short(s) for s in diff_sids],
            "b_out_diff_but_no_violation": [short(s) for s in diff_sids if not per[s]["violations"]],
            "out_diff": {short(s): d for s, d in diffs.items() if d["out_diff_cycles"]},
        })
        print(f"[3] {r['id']}: (a) {len(viol_a)}/9 {res[-1]['a_first'] and res[-1]['a_first']['test']}, "
              f"(b) {len(viol_b)}/98, U1-M0144-01 {u1r['violations']}")

    (OUT / "u18_3_mutants.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "u18_3_per_scenario.json").write_text(json.dumps(
        {name: {short(k): {kk: vv for kk, vv in v.items()} for k, v in per.items()} for name, per in traced.items()},
        ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "u18_run.json").write_text(json.dumps({
        "started": started, "finished": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "git": git_head(), "libs": {k: str(v.relative_to(ROOT)) for k, v in libs.items()},
        "tests_025": [short(s) for s in ids025], "orig_trace_equals_u8": all(same.values()),
        "orig_trace_equals_u8_count": f"{sum(same.values())}/{len(same)}",
        "orig_u1_m0144_01": traced["orig"][u1["id"]]["violations"],
        "orig_98_violations_this_build": sum(traced["orig"][s]["violations"] for s in order98),
    }, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
