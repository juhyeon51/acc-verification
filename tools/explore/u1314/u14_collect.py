"""U14: collect the sabotage gate run and probe what gate 2 builds and what gate2_sec times.

1. Sabotage run (made beforehand, outputs under build-explore/u1314/out):
       python3 -m traceability.gates --base tests/baseline/acc/scenarios \
           --ai build-explore/u1314/sabotage --reqs REQ-ACC-010 --target acc \
           --out build-explore/u1314/out --work build-explore/u1314/work
   Compared with the main run (results/, read only): REQ-ACC-010 summary row, mutant
   identity and baseline killers, and gate-1 coverage of the copies vs the originals.
2. Probe: traceability.gates.run_gate2 with the main-run inputs (12 protocol requirements,
   baseline + gen/runs AI scenarios, read only), work dir build-explore/u1314/probe_work,
   default jobs (os.cpu_count()). build_lib and run_worker are wrapped to log each call's
   directory and duration; the gate code itself is unchanged. Repeated REPEAT times.

    python3 tools/explore/u1314/u14_collect.py
"""
from __future__ import annotations

import csv
import json
import os
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from traceability import gates  # noqa: E402

SAB = ROOT / "build-explore" / "u1314" / "out"
MAIN = ROOT / "results"
BASE = "tests/baseline/acc/scenarios"
AI = "gen/runs/20261126T152900Z-856565/scenarios"
PROBE_WORK = ROOT / "build-explore" / "u1314" / "probe_work"
OUT = ROOT / "results" / "explore" / "u1314" / "u14_gate2.json"
REQ = "REQ-ACC-010"
REPEAT = 3


def _csv(p: Path) -> list[dict]:
    return list(csv.DictReader(p.open(encoding="utf-8")))


def _killers(s: str) -> list[str]:
    return sorted(x.split("(")[0] for x in s.split())


def sabotage_part() -> dict:
    s_sum = {r["req_id"]: r for r in _csv(SAB / "summary.csv")}[REQ]
    m_sum = {r["req_id"]: r for r in _csv(MAIN / "summary.csv")}[REQ]
    s_mut = {r["id"]: r for r in _csv(SAB / "mutants.csv")}
    m_mut = {r["id"]: r for r in _csv(MAIN / "mutants.csv") if REQ in r["targets"].split()}
    keys = ("function", "operator", "line", "col", "original", "replacement", "status")
    mut_cmp = [{"id": i,
                "same_mutant": all(s_mut[i][k] == m_mut[i][k] for k in keys),
                "base_killers_sabotage_run": _killers(s_mut[i]["killed_by_base"]),
                "base_killers_main_run": _killers(m_mut[i]["killed_by_base"]),
                "ai_tests_run_sabotage": int(s_mut[i]["tests_run_ai"]),
                "ai_killers_sabotage_run": _killers(s_mut[i]["killed_by_ai"]),
                "ai_killers_main_run": _killers(m_mut[i]["killed_by_ai"])}
               for i in sorted(set(s_mut) | set(m_mut))]
    s_run = json.loads((SAB / "gates_run.json").read_text(encoding="utf-8"))
    m_run = json.loads((MAIN / "gates_run.json").read_text(encoding="utf-8"))
    cov_cmp = []
    for t in s_run["gate1_coverage"].values():
        if t["group"] != "ai":
            continue
        (orig,) = [u for u in m_run["gate1_coverage"].values() if u["test_id"] == t["test_id"]]
        cov_cmp.append({"test_id": t["test_id"],
                        "lines_sabotage": len(t["coverage"]["src/acc.c"]["lines"]),
                        "lines_main_original": len(orig["coverage"]["src/acc.c"]["lines"]),
                        "same_lines": t["coverage"] == orig["coverage"],
                        "scenario_outcome_sabotage": t.get("scenario_outcome"),
                        "scenario_outcome_main_original": orig.get("scenario_outcome")})
    base_neutral_same = all(
        t["coverage"] == next(u for u in m_run["gate1_coverage"].values() if u["test_id"] == t["test_id"])["coverage"]
        for t in s_run["gate1_coverage"].values() if t["group"] in ("base", "neutral"))
    fields = ("gate1_remaining_lines", "mutants", "build_errors", "base_tests", "base_tests_passing_original",
              "base_gate1_pass_rate", "base_killed", "base_mutation_score", "ai_tests",
              "ai_tests_passing_original", "ai_gate1_pass_rate", "ai_killed", "ai_mutation_score")
    return {"summary_sabotage": {k: s_sum[k] for k in fields},
            "summary_main": {k: m_sum[k] for k in fields},
            "gate1_rows_sabotage": _csv(SAB / "gate1.csv"),
            "mutants": mut_cmp, "ai_coverage_vs_main": cov_cmp,
            "base_and_neutral_coverage_same_as_main": base_neutral_same,
            "gate1_sec": s_run["gate1_sec"], "gate2_sec": s_run["gate2_sec"],
            "original_sec": s_run["gate2"]["original_sec"]}


def probe_once(tags, tb, scns, reqs, jobs) -> dict:
    log, lock = [], threading.Lock()
    real_build, real_worker = gates.build_lib, gates.run_worker

    def build(tb_, out_dir, **kw):
        t0 = time.perf_counter()
        r = real_build(tb_, out_dir, **kw)
        with lock:
            log.append({"kind": "build", "dir": str(Path(out_dir).relative_to(PROBE_WORK)),
                        "mutant": kw.get("override") is not None, "ok": r[0] is not None,
                        "sec": time.perf_counter() - t0, "t0": t0})
        return r

    def worker(lib, paths, timeout):
        t0 = time.perf_counter()
        r = real_worker(lib, paths, timeout)
        with lock:
            log.append({"kind": "worker", "dir": str(Path(lib).parent.relative_to(PROBE_WORK)),
                        "scenarios": len(paths), "sec": time.perf_counter() - t0, "t0": t0})
        return r

    gates.build_lib, gates.run_worker = build, worker
    try:
        t1 = time.perf_counter()
        mutants, runs, meta = gates.run_gate2(tb, scns, tags, reqs, PROBE_WORK, jobs)
        t2 = time.perf_counter()
    finally:
        gates.build_lib, gates.run_worker = real_build, real_worker
    b = [e for e in log if e["kind"] == "build"]
    w = [e for e in log if e["kind"] == "worker"]
    mb = [e for e in b if e["mutant"]]
    mw = [e for e in w if e["dir"] != "orig"]
    left = sorted(p.name for p in (PROBE_WORK / "mut").iterdir()) if (PROBE_WORK / "mut").exists() else []
    # kills per mutant, same rule as gates.mutant_rows, for a sanity comparison with results/mutants.csv
    by_path = {s.path: s for s in scns}
    kills = {m.id: {g: sorted(by_path[p].test_id for p, o in runs[m.id]["outcomes"].items()
                              if o != "pass" and by_path[p].group == g) for g in gates.GROUPS}
             for m in mutants}
    return {"gate2_sec_same_span": round(t2 - t1, 3), "mutants": len(mutants),
            "build_calls": len(b), "build_calls_original": len(b) - len(mb), "build_calls_mutant": len(mb),
            "mutant_build_errors": sum(not e["ok"] for e in mb),
            "distinct_mutant_build_dirs": len({e["dir"] for e in mb}),
            "worker_calls": len(w), "worker_calls_mutant": len(mw),
            "original_build_sec": round(sum(e["sec"] for e in b if not e["mutant"]), 3),
            "original_worker_sec": round(sum(e["sec"] for e in w if e["dir"] == "orig"), 3),
            "meta_original_sec": meta["original_sec"],
            "mutant_build_sec_sum": round(sum(e["sec"] for e in mb), 3),
            "mutant_build_sec_mean": round(sum(e["sec"] for e in mb) / len(mb), 4),
            "mutant_worker_sec_sum": round(sum(e["sec"] for e in mw), 3),
            "mutant_worker_sec_mean": round(sum(e["sec"] for e in mw) / len(mw), 4) if mw else None,
            "max_concurrent_builds": _max_concurrent(mb),
            "mut_dirs_left_after_run": left, "kills": kills}


def _max_concurrent(events) -> int:
    pts = sorted([(e["t0"], 1) for e in events] + [(e["t0"] + e["sec"], -1) for e in events])
    cur = best = 0
    for _, d in pts:
        cur += d
        best = max(best, cur)
    return best


def probe_part() -> dict:
    tb = gates.TargetBuild.load("acc", None)
    reqs = gates.target_reqs(None, "gen/protocol.json")
    known = {r.id for r in gates.load_requirements(tb.requirements, root=gates.ROOT).items}
    tags = gates.parse_files(tb.tag_files, known, root=tb.src_root)
    scns = gates.collect(BASE, AI)
    jobs = os.cpu_count() or 4
    main_mut = {r["id"]: r for r in _csv(MAIN / "mutants.csv")}
    runs = []
    for _ in range(REPEAT):
        r = probe_once(tags, tb, scns, reqs, jobs)
        kills = r.pop("kills")
        r["kills_match_main_mutants_csv"] = (
            set(kills) == set(main_mut)
            and all(kills[i][g] == _killers(main_mut[i][f"killed_by_{g}"]) for i in kills for g in gates.GROUPS))
        runs.append(r)
        print({k: v for k, v in r.items() if k != "mut_dirs_left_after_run"})
    main_run = json.loads((MAIN / "gates_run.json").read_text(encoding="utf-8"))
    return {"reqs": reqs, "scenarios": len(scns), "jobs": jobs, "os_cpu_count": os.cpu_count(),
            "main_run_gate2_sec": main_run["gate2_sec"], "main_run_original_sec": main_run["gate2"]["original_sec"],
            "main_run_jobs_recorded": "jobs" in main_run, "runs": runs}


def main() -> int:
    sab = sabotage_part()
    print(json.dumps({k: sab[k] for k in ("summary_sabotage", "summary_main")}, ensure_ascii=False))
    for m in sab["mutants"]:
        print(m)
    for c in sab["ai_coverage_vs_main"]:
        print(c)
    print("base/neutral coverage same as main:", sab["base_and_neutral_coverage_same_as_main"])
    probe = probe_part()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"sabotage_run": sab, "gate2_probe": probe}, indent=1, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
