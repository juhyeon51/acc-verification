"""Shared helpers for the per-test coverage spike (decision 001).

Coverage of one test is represented as
    {source_file: {"lines": [int, ...], "branches": [[line, branchno], ...]}}
containing only items executed at least once.
"""

from __future__ import annotations

import itertools
import json
import os
import shlex
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD_DIR = ROOT / "build"
TRACE_BUILD_DIR = ROOT / "build-trace"  # outside build/, see Makefile
OUT_DIR = ROOT / "traceability" / "out"
BASELINE_TESTS = "tests/baseline"
MAKE_COVERAGE_JSON = ROOT / "reports" / "coverage" / "coverage.json"

Coverage = dict[str, dict[str, list]]


# --- subprocess helpers ------------------------------------------------------

def run(cmd: list[str], env: dict | None = None, check: bool = True) -> subprocess.CompletedProcess:
    """Run cmd in ROOT, capturing output; print it if the command fails."""
    proc = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True)
    if check and proc.returncode != 0:
        sys.stderr.write(f"command failed ({proc.returncode}): {shlex.join(cmd)}\n")
        sys.stderr.write(proc.stdout + proc.stderr)
        raise SystemExit(1)
    return proc


def pytest_env(extra: dict | None = None) -> dict:
    """Environment for child pytest runs; PYTHONPATH lets tests outside ROOT import runner."""
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    if extra:
        env.update(extra)
    return env


def rootdir_for(test_path: str) -> Path:
    """ROOT for in-repo tests; otherwise the test's own directory.

    pytest 9 reports files outside --rootdir as "::name" (no path), so tests
    kept outside the repo (scale timing runs) need their own rootdir.
    """
    path = (ROOT / test_path).resolve()
    if path.is_relative_to(ROOT):
        return ROOT
    return path if path.is_dir() else path.parent


def collect_test_ids(test_path: str) -> list[tuple[str, str]]:
    """Return (node ID as pytest reports it, argument that selects it from ROOT)."""
    rootdir = rootdir_for(test_path)
    proc = run([sys.executable, "-m", "pytest", "--collect-only", "-q",
                "-p", "no:cacheprovider", "--rootdir", str(rootdir), test_path],
               env=pytest_env())
    ids = [ln.strip() for ln in proc.stdout.splitlines() if "::" in ln]
    if not ids:
        raise SystemExit(f"no tests collected from {test_path}")
    if rootdir == ROOT:
        return [(tid, tid) for tid in ids]
    return [(tid, f"{rootdir}/{tid}") for tid in ids]


def tool_versions() -> dict:
    gcc = run(["gcc", "--version"]).stdout.splitlines()[0]
    gcovr = run([sys.executable, "-m", "gcovr", "--version"]).stdout.splitlines()[0]
    return {"gcc": gcc, "gcovr": gcovr}


# --- gcovr -> executed sets --------------------------------------------------

def run_gcovr_json(search_dir: Path, extra_args: list[str] | None = None) -> dict:
    """Same --root/--filter as `make coverage`, JSON to stdout."""
    cmd = [sys.executable, "-m", "gcovr", "--root", ".", "--filter", "src/",
           *(extra_args or []), "--json", "-", str(search_dir.relative_to(ROOT))]
    return json.loads(run(cmd).stdout)


def executed(gcovr_json: dict) -> Coverage:
    """Extract lines/branches with count > 0 from a gcovr JSON report."""
    result: Coverage = {}
    for f in gcovr_json["files"]:
        lines: set[int] = set()
        branches: set[tuple[int, int]] = set()
        for ln in f["lines"]:
            if ln["count"] > 0:
                lines.add(ln["line_number"])
            for br in ln["branches"]:
                if br["count"] > 0:
                    branches.add((ln["line_number"], br["branchno"]))
        if lines or branches:
            result[f["file"]] = {"lines": sorted(lines),
                                 "branches": [list(b) for b in sorted(branches)]}
    return result


def to_set(cov: Coverage) -> set[tuple]:
    """Flatten coverage into comparable items: ("L", file, line) / ("B", file, line, br)."""
    items: set[tuple] = set()
    for path, c in cov.items():
        items.update(("L", path, ln) for ln in c["lines"])
        items.update(("B", path, b[0], b[1]) for b in c["branches"])
    return items


def fmt(items: set[tuple]) -> str:
    if not items:
        return "(none)"
    return ", ".join(f"{i[1]}:{i[2]}" if i[0] == "L" else f"{i[1]}:{i[2]}#br{i[3]}"
                     for i in sorted(items))


# --- reference coverage via existing make targets ----------------------------

def make_coverage(pytest_args: str = "") -> set[tuple]:
    """`make test [PYTEST_ARGS=...]` then `make coverage`; return executed items."""
    cmd = ["make", "test"]
    if pytest_args:
        cmd.append(f"PYTEST_ARGS={pytest_args}")
    run(cmd)
    run(["make", "coverage"])
    return to_set(executed(json.loads(MAKE_COVERAGE_JSON.read_text())))


# --- checks -----------------------------------------------------------------

def report_distinct(per_test: dict[str, Coverage]) -> None:
    """Report test pairs with identical coverage (informational only)."""
    sets = {t: to_set(c) for t, c in per_test.items()}
    same = [(a, b) for a, b in itertools.combinations(sets, 2) if sets[a] == sets[b]]
    print(f"[distinct] {len(sets)} tests, {len(same)} pair(s) with identical coverage")
    for a, b in same:
        print(f"  same: {a} == {b}")


def check_union(per_test: dict[str, Coverage], full: set[tuple]) -> bool:
    union = set().union(*(to_set(c) for c in per_test.values()))
    ok = union == full
    print(f"[union] per-test union == make coverage: {'OK' if ok else 'MISMATCH'}"
          f" ({len(union)} items)")
    if not ok:
        print(f"  only in per-test union: {fmt(union - full)}")
        print(f"  only in make coverage : {fmt(full - union)}")
    return ok


def check_leave_one_out(per_test: dict[str, Coverage], full: set[tuple]) -> bool:
    """For each test T: (full - coverage without T) == items only T executes."""
    sets = {t: to_set(c) for t, c in per_test.items()}
    all_ok = True
    for t in sets:
        others = set().union(*(s for u, s in sets.items() if u != t))
        unique = sets[t] - others
        without = make_coverage(f"--deselect {shlex.quote(t)}")
        removed = full - without
        ok = removed == unique
        all_ok &= ok
        print(f"[leave-one-out] {t}: {'OK' if ok else 'MISMATCH'}")
        print(f"  removed by deselect: {fmt(removed)}")
        if not ok:
            print(f"  unique in per-test : {fmt(unique)}")
    return all_ok


def run_checks(per_test: dict[str, Coverage]) -> bool:
    """All verification checks against the existing `make test`/`make coverage` path."""
    report_distinct(per_test)
    full = make_coverage()
    ok = check_union(per_test, full)
    ok &= check_leave_one_out(per_test, full)
    make_coverage()  # leave build/ and reports/ as after a plain full run
    return ok


# --- output -----------------------------------------------------------------

def write_result(path: Path, method: str, tests: dict, timing: dict) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    doc = {"meta": {"method": method, **tool_versions(), "n_tests": len(tests),
                    "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"), **timing},
           "tests": tests}
    path.write_text(json.dumps(doc, indent=2) + "\n")
    print(f"wrote {path}")
