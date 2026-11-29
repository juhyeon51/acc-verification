"""Task 1: run the U1 gap-candidate scenarios on the original and on their mutant.

    python tools/explore/u1/run_killers.py

Outcome = traceability.gates.run_worker (same as gate 2, own process). Failure details
(cycle, output, expected, actual) come from runner.scenario_runner in-process.
Also runs every U1 killer on all 12 both-missed mutants (cross matrix, run json only).
Writes results/explore/u1/killers.csv and killers_run.json.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import EQUIV_IDS, GAP_IDS, KILLERS, OUT, ROOT, build_mutant, build_original, mutants_by_id  # noqa: E402

from runner.scenario_runner import load_scenario, run_scenario  # noqa: E402
from traceability.gates import run_worker  # noqa: E402

FIELDS = ["id", "req", "scenario", "original", "mutant", "fail_cycle", "output", "expected", "actual",
          "n_failures"]


def expected_of(chk: dict) -> str:
    op = next(k for k in ("eq", "ne", "lt", "le", "gt", "ge", "in") if k in chk)
    return f"{op} {chk[op]}"


def details(path: str, lib: Path) -> list[dict]:
    res = run_scenario(load_scenario(path), library=lib)
    return [{"step": f.step, "cycle": f.cycle, "where": f.where, "output": f.check["out"],
             "expected": expected_of(f.check), "actual": f.actual, "req": f.req} for f in res.failures]


def main() -> int:
    ms = mutants_by_id()
    orig = build_original()
    libs = {mid: build_mutant(ms[mid]) for mid in GAP_IDS + EQUIV_IDS}
    paths = sorted(str(p) for p in KILLERS.glob("U1-*.json"))
    if not paths:
        raise SystemExit("no scenarios; run build_killers.py first")

    orig_out = run_worker(orig, paths, timeout=120)
    cross = {mid: run_worker(lib, paths, timeout=120) for mid, lib in libs.items()}

    rows, raw = [], []
    for p in paths:
        s = load_scenario(p)
        mid = s["meta"]["mutant"]
        o = orig_out[p]
        mo = cross[mid][p]
        od = details(p, orig) if o == "fail" else []
        md = details(p, libs[mid]) if mo == "fail" else []
        first = (od or md or [None])[0]
        rows.append({
            "id": mid, "req": " ".join(s["verifies"]), "scenario": Path(p).relative_to(ROOT).as_posix(),
            "original": o, "mutant": mo,
            "fail_cycle": first["cycle"] if first else "",
            "output": first["output"] if first else "",
            "expected": first["expected"] if first else "",
            "actual": first["actual"] if first else "",
            "n_failures": len(od or md),
        })
        raw.append({"scenario": s["id"], "mutant": mid, "original": o, "original_failures": od,
                    "mutant_outcome": mo, "mutant_failures": md})

    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "killers.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    matrix = {Path(p).stem: {mid: cross[mid][p] for mid in libs} for p in paths}
    (OUT / "killers_run.json").write_text(json.dumps(
        {"note": "failure details: first row = original failure if any, else mutant failure",
         "runs": raw, "cross_matrix": matrix}, ensure_ascii=False, indent=1, default=str) + "\n",
        encoding="utf-8")
    for r in rows:
        print(r)
    print("cross matrix (scenario -> mutants not passing):")
    for sid, m in matrix.items():
        print(" ", sid, [k for k, v in m.items() if v != "pass"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
