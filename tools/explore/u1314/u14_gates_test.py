"""U14: run `make gates-test` (toy target, pytest tmp dirs only) and record per-test outcomes.

GATES_PYTEST is overridden only to add `-p no:cacheprovider -rA` (no .pytest_cache, full
outcome list); the test file is the same traceability/tests/test_gates.py.

    python3 tools/explore/u1314/u14_gates_test.py
"""
from __future__ import annotations

import json
import re
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "results" / "explore" / "u1314" / "u14_gates_test.json"


def main() -> int:
    cmd = ["make", "-s", "gates-test", 'GATES_PYTEST=python3 -m pytest -q -o addopts="" -p no:cacheprovider -rA']
    t0 = time.perf_counter()
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    sec = time.perf_counter() - t0
    outcomes = re.findall(r"^(PASSED|FAILED|ERROR|SKIPPED) (\S+)", r.stdout, re.M)
    gate_lines = re.findall(r"^gate 1: .*$", r.stdout, re.M)
    tail = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"command": cmd, "returncode": r.returncode, "sec": round(sec, 2),
                               "result_line": tail,
                               "tests": [{"outcome": o, "node": n} for o, n in outcomes],
                               "gates_main_prints": gate_lines}, indent=1, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    print(tail, r.returncode)
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
