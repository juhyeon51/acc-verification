"""U13: why gate 1 is undecidable for REQ-ACC-005/011/016/023/025 (post-seal exploration).

Reads results/gates_run.json (main run) and src/acc.c, read-only. For every function tagged
with one of the five requirements it counts, inside the function's line range:
  - source lines (end - start + 1)
  - instrumented lines (neutral "instrumented", i.e. lines gcov counts)
  - lines the neutral scenario executed
  - remaining lines = instrumented - neutral executed (same set arithmetic as
    traceability/gates.py::remaining_lines)
It also recomputes the remainder and compares it with gate1_remaining_lines in the file.
Branch columns are extra context only (gate 1 uses lines only): branches executed by the
neutral run, and branches executed by some baseline/AI scenario but not by the neutral run.

    python3 tools/explore/u1314/u13_gate1.py
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RUN = ROOT / "results" / "gates_run.json"
SRC = "src/acc.c"
OUT = ROOT / "results" / "explore" / "u1314" / "u13_gate1.json"
REQS = ["REQ-ACC-005", "REQ-ACC-011", "REQ-ACC-016", "REQ-ACC-023", "REQ-ACC-025"]


def main() -> int:
    run = json.loads(RUN.read_text(encoding="utf-8"))
    tests = run["gate1_coverage"]
    (neutral,) = [t for t in tests.values() if t["group"] == "neutral"]
    inst = set(neutral["instrumented"][SRC])
    n_lines = set(neutral["coverage"][SRC]["lines"])
    n_br = {tuple(b) for b in neutral["coverage"][SRC]["branches"]}
    other_br = set()
    for t in tests.values():
        if t["group"] != "neutral":
            other_br |= {tuple(b) for b in t.get("coverage", {}).get(SRC, {}).get("branches", [])}
    src = (ROOT / SRC).read_text(encoding="utf-8").split("\n")

    rows = []
    for req in REQS:
        fns = [f for f in run["tagged_functions"] if req in f["reqs"]]
        rem_total = set()
        for f in fns:
            s, e = f["lines"]
            rng = set(range(s, e + 1))
            fi = inst & rng
            fe = n_lines & rng
            rem = fi - fe
            rem_total |= rem
            rows.append({
                "req_id": req, "function": f["ref"], "tags": f["reqs"], "start": s, "end": e,
                "source_lines": e - s + 1,
                "instrumented_lines": len(fi), "instrumented": sorted(fi),
                "neutral_executed_lines": len(fe),
                "remaining_lines": len(rem), "remaining": sorted(rem),
                "not_instrumented_in_range": sorted(rng - fi),
                "neutral_branches": len({b for b in n_br if s <= b[0] <= e}),
                "branches_hit_by_scenarios_not_neutral": sorted(
                    list(b) for b in other_br - n_br if s <= b[0] <= e),
                "first_line_text": src[s - 1].strip(),
            })
        stored = run["gate1_remaining_lines"].get(req, {})
        rows.append({"req_id": req, "function": "(requirement total)",
                     "remaining_recomputed": len(rem_total),
                     "gate1_remaining_lines_in_gates_run": sum(len(v) for v in stored.values()),
                     "match": sorted(rem_total) == sorted(x for v in stored.values() for x in v)})

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "source": str(RUN.relative_to(ROOT)), "neutral": run["neutral"],
        "neutral_instrumented_lines_total": len(inst), "neutral_executed_lines_total": len(n_lines),
        "rows": rows}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for r in rows:
        if "source_lines" in r:
            print(f"{r['req_id']} {r['function']:32s} src {r['source_lines']:2d} inst {r['instrumented_lines']:2d} "
                  f"neutral {r['neutral_executed_lines']:2d} rem {r['remaining_lines']} "
                  f"noninst {r['not_instrumented_in_range']} br_n {r['neutral_branches']} "
                  f"br_other {r['branches_hit_by_scenarios_not_neutral']}")
        else:
            print(f"{r['req_id']} total remaining {r['remaining_recomputed']} "
                  f"stored {r['gate1_remaining_lines_in_gates_run']} match {r['match']}")
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
