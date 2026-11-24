"""Method A: per-test coverage by running each test in its own pytest process.

For each collected test ID:
    delete build/*.gcda -> pytest <ID> (gcov writes .gcda at exit) -> gcovr JSON.

`make test PYTEST_ARGS=<ID>` is not used because its recipe always passes
tests/baseline as well, so pytest would run every test (see decision 001).
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from traceability.coverage_common import (  # noqa: E402
    BASELINE_TESTS, BUILD_DIR, OUT_DIR, collect_test_ids, executed, pytest_env,
    rootdir_for, run, run_checks, run_gcovr_json, write_result,
)

OUTCOME = {0: "passed", 1: "failed"}


def delete_gcda() -> None:
    # Same effect as the cleanup step of `make test`.
    for gcda in BUILD_DIR.glob("*.gcda"):
        gcda.unlink()


def collect(test_path: str) -> tuple[dict, dict]:
    t_start = time.perf_counter()
    ids = collect_test_ids(test_path)
    rootdir = str(rootdir_for(test_path))
    pytest_sec = gcovr_sec = 0.0
    tests = {}
    for tid, selector in ids:
        delete_gcda()
        t0 = time.perf_counter()
        proc = run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                    "--rootdir", rootdir, selector], env=pytest_env(), check=False)
        t1 = time.perf_counter()
        report = run_gcovr_json(BUILD_DIR)
        t2 = time.perf_counter()
        pytest_sec += t1 - t0
        gcovr_sec += t2 - t1
        if proc.returncode not in OUTCOME:
            sys.stderr.write(proc.stdout + proc.stderr)
            raise SystemExit(f"pytest exit {proc.returncode} for {tid}")
        tests[tid] = {"outcome": OUTCOME[proc.returncode], "coverage": executed(report)}
    timing = {"elapsed_sec": round(time.perf_counter() - t_start, 3),
              "pytest_sec": round(pytest_sec, 3), "gcovr_sec": round(gcovr_sec, 3)}
    return tests, timing


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tests", default=BASELINE_TESTS,
                    help="test path to collect (default: tests/baseline)")
    ap.add_argument("--out", type=Path, default=OUT_DIR / "per_test_coverage.json")
    ap.add_argument("--no-checks", action="store_true",
                    help="skip make-based checks (used for scale timing runs)")
    args = ap.parse_args()

    run(["make", "build"])
    tests, timing = collect(args.tests)
    write_result(args.out, "A", tests, timing)
    print(f"[timing] {timing}")
    if args.no_checks:
        return 0
    return 0 if run_checks({t: v["coverage"] for t, v in tests.items()}) else 1


if __name__ == "__main__":
    raise SystemExit(main())
