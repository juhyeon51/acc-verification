"""Per-test coverage for scenario items (decision 001 method B, generalised for gate 1).

Same sequence as traceability/gcov_plugin.py (reset -> test -> delete .gcda -> dump
-> gcovr), but the library, gcovr root/filter and output come from the environment
so it works for any target build (ACC, toy, scratch copies):

    GATE_LIB      trace build of the target (.so with cov_reset/cov_dump, --coverage)
    GATE_ROOT     gcovr --root (source tree the build was compiled from)
    GATE_FILTER   gcovr --filter (e.g. src/)
    GATE_OUT      JSON written at session end

Load with `-p traceability.gate1_plugin`. The runner must load the same .so
(RUNNER_LIB_<TARGET>=$GATE_LIB) so the counters reset/dumped here are the ones the
scenarios increment; dlopen returns the same handle for the same path.
"""
from __future__ import annotations

import ctypes
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from traceability.coverage_common import executed


class GatePerTest:
    def __init__(self, lib: Path, root: Path, flt: str, out: Path):
        so = ctypes.CDLL(str(lib))
        try:
            self._reset, self._dump = so.cov_reset, so.cov_dump
        except AttributeError as exc:
            raise pytest.UsageError(f"{lib} lacks cov_reset/cov_dump (build with -DACC_GCOV_CONTROL)") from exc
        self._reset.restype = self._dump.restype = None
        self._dir, self._root, self._filter, self._out = lib.parent, root, flt, out
        self.tests: dict[str, dict] = {}

    def _gcovr(self) -> dict:
        cmd = [sys.executable, "-m", "gcovr", "--root", str(self._root), "--filter", self._filter,
               "--json", "-", str(self._dir)]
        r = subprocess.run(cmd, cwd=self._root, capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"gcovr failed: {r.stderr}")
        return json.loads(r.stdout)

    @pytest.hookimpl(wrapper=True)
    def pytest_runtest_protocol(self, item, nextitem):
        group, scn = item.callspec.params["case"]
        self.tests[item.nodeid] = {"group": group, "test_id": scn.get("id"),
                                   "verifies": scn.get("verifies", []), "outcome": "passed"}
        self._reset()
        result = yield
        for g in self._dir.rglob("*.gcda"):
            g.unlink()
        self._dump()
        report = self._gcovr()
        self.tests[item.nodeid]["coverage"] = executed(report)
        if group == "neutral":  # also every instrumented line, to compute the remainder
            self.tests[item.nodeid]["instrumented"] = {
                f["file"]: sorted(ln["line_number"] for ln in f["lines"]) for f in report["files"]}
        return result

    def pytest_runtest_logreport(self, report) -> None:
        e = self.tests.get(report.nodeid)
        if e is None:
            return
        if report.outcome != "passed" and e["outcome"] == "passed":
            e["outcome"] = report.outcome
        for k, v in report.user_properties:   # set by runner.pytest_scenarios.check_scenario
            if k == "outcome":
                e["scenario_outcome"] = v

    def pytest_sessionfinish(self, session) -> None:
        self._out.write_text(json.dumps({"tests": self.tests}, indent=1))


def pytest_configure(config) -> None:
    need = ("GATE_LIB", "GATE_ROOT", "GATE_FILTER", "GATE_OUT")
    missing = [k for k in need if not os.environ.get(k)]
    if missing:
        raise pytest.UsageError(f"gate1_plugin needs {missing}")
    config.pluginmanager.register(GatePerTest(
        Path(os.environ["GATE_LIB"]), Path(os.environ["GATE_ROOT"]),
        os.environ["GATE_FILTER"], Path(os.environ["GATE_OUT"])), "gate_per_test")
