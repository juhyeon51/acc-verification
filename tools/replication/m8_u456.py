"""U22 M8 / M10 (and U6 forms): tools/explore/u456/analyze.py for one run, paths swapped.

    .venv/bin/python tools/replication/m8_u456.py <K>

analyze.main() reads its module-level constants at call time, so they are replaced on the
imported module (nothing under tools/explore/ is edited). The main-event rules come from
tools/explore/u2/common.py (EVENT_RULES, main_event, trajectory) through analyze.py as is.
  MUTANTS_CSV, GATES_RUN -> the run's gate output; AI_DIR -> gen/runs/<run>/scenarios;
  BUILD/OUT -> build-replication/metrics/u456/r<K>/. GATE1_REVIEW stays the pilot file
  (lookup only; R1..R3 IDs are not in it). SAMPLE_RANGE (pilot sample IDs) is [] for R1..R3.
"""
from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rep_common as RC  # noqa: E402

sys.path.insert(0, str(RC.ROOT))


def main() -> int:
    K = int(sys.argv[1])
    r = RC.runs()[K]
    A = RC.load_module("u456_analyze", RC.EXPLORE / "u456" / "analyze.py")
    A.RUN_ID = r.run_id
    A.AI_DIR = r.ai_dir
    A.MUTANTS_CSV = r.gates_dir / "mutants.csv"
    A.GATES_RUN = r.gates_dir / "gates_run.json"
    A.BUILD = RC.BUILD / "u456" / f"r{K}"
    A.OUT = A.BUILD / "out"
    if K != 0:
        A.AI_0022 = "(none: pilot-only)"
        A.SAMPLE_RANGE = []
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = A.main()
    print(f"{r.label} {r.run_id}: u456 main -> {A.OUT.relative_to(RC.ROOT)} (rc {rc}, summary {len(buf.getvalue())} chars)")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
