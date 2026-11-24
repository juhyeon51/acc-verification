"""Method B: per-test coverage in a single pytest process via __gcov_reset/__gcov_dump.

Runs pytest once with the build-trace/ library and traceability.gcov_plugin,
then applies the same checks as method A and compares with A's output.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from traceability.coverage_common import (  # noqa: E402
    BASELINE_TESTS, OUT_DIR, TRACE_BUILD_DIR, pytest_env, rootdir_for, run, run_checks,
    to_set, write_result,
)

TRACE_LIB = TRACE_BUILD_DIR / "libhello.so"


def collect(test_path: str, raw_path: Path) -> tuple[dict, dict]:
    env = pytest_env({"HELLO_LIB": str(TRACE_LIB), "TRACE_B_OUT": str(raw_path)})
    t0 = time.perf_counter()
    proc = run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                "-p", "traceability.gcov_plugin", "--rootdir", str(rootdir_for(test_path)),
                test_path], env=env, check=False)
    elapsed = time.perf_counter() - t0
    if proc.returncode not in (0, 1) or not raw_path.exists():
        sys.stderr.write(proc.stdout + proc.stderr)
        raise SystemExit(f"method B pytest run failed (exit {proc.returncode})")
    raw = json.loads(raw_path.read_text())
    raw_path.unlink()
    # Remove leftovers so the next run starts clean.
    for gcda in TRACE_BUILD_DIR.glob("*.gcda"):
        gcda.unlink()
    timing = {"elapsed_sec": round(elapsed, 3), "gcovr_sec": raw["gcovr_sec"]}
    return raw["tests"], timing


def compare_with_a(tests_b: dict, a_path: Path) -> bool | None:
    if not a_path.exists():
        print(f"[A vs B] {a_path.name} not found; run `make trace` first")
        return None
    tests_a = json.loads(a_path.read_text())["tests"]
    diff = [t for t in sorted(set(tests_a) | set(tests_b))
            if t not in tests_a or t not in tests_b
            or to_set(tests_a[t]["coverage"]) != to_set(tests_b[t]["coverage"])
            or tests_a[t]["outcome"] != tests_b[t]["outcome"]]
    print(f"[A vs B] {len(tests_b)} tests: {'IDENTICAL' if not diff else 'DIFFERENT'}")
    for t in diff:
        print(f"  differs: {t}")
    return not diff


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tests", default=BASELINE_TESTS)
    ap.add_argument("--out", type=Path, default=OUT_DIR / "per_test_coverage_b.json")
    ap.add_argument("--compare-with", type=Path, default=OUT_DIR / "per_test_coverage.json")
    ap.add_argument("--no-checks", action="store_true",
                    help="skip make-based checks (used for scale timing runs)")
    args = ap.parse_args()

    run(["make", "-B", "build-trace"])
    args.out.parent.mkdir(parents=True, exist_ok=True)
    tests, timing = collect(args.tests, args.out.with_suffix(".raw.json"))
    write_result(args.out, "B", tests, timing)
    print(f"[timing] {timing}")
    same = compare_with_a(tests, args.compare_with)
    ok = same is not False
    if not args.no_checks:
        ok &= run_checks({t: v["coverage"] for t, v in tests.items()})
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
