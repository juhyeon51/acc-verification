"""U22 reference: tools/explore/u3/analyze.py (equal-count comparison) for one run, paths swapped.

    .venv/bin/python tools/replication/ref_u3.py <K>

analyze.main() reads its module-level constants at call time; they are replaced on the
imported module (nothing under tools/explore/ is edited). EQUIV_CSV (U1, 8 equivalent
mutants) stays the pilot file. OUT -> build-replication/metrics/u3/r<K>/.
If analyze.main() raises (e.g. a requirement with no AI test in the run), the exception is
recorded in <OUT>/error.txt and the exit code is 3; metrics.py then reports that run as n/a.
"""
from __future__ import annotations

import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rep_common as RC  # noqa: E402


def main() -> int:
    K = int(sys.argv[1])
    r = RC.runs()[K]
    A = RC.load_module("u3_analyze", RC.EXPLORE / "u3" / "analyze.py")
    A.RUN_ID = r.run_id
    A.MUTANTS_CSV = r.gates_dir / "mutants.csv"
    A.GATE1_CSV = r.gates_dir / "gate1.csv"
    A.SUMMARY_CSV = r.gates_dir / "summary.csv"
    A.GEN_RESULTS = r.gen_dir / "results.json"
    A.OUT = RC.BUILD / "u3" / f"r{K}"
    A.OUT.mkdir(parents=True, exist_ok=True)
    (A.OUT / "error.txt").unlink(missing_ok=True)
    try:
        rc = A.main()
    except Exception:  # noqa: BLE001
        (A.OUT / "error.txt").write_text(traceback.format_exc(), encoding="utf-8")
        print(f"{r.label}: u3 main raised, see {(A.OUT / 'error.txt').relative_to(RC.ROOT)}")
        return 3
    print(f"{r.label} {r.run_id}: u3 main rc {rc} -> {A.OUT.relative_to(RC.ROOT)}")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
