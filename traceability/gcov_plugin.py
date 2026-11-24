"""Method B pytest plugin: gcov reset/dump around each test in one process.

Loaded only with `-p traceability.gcov_plugin`; requires
    HELLO_LIB     path to build-trace/libhello.so (built with ACC_GCOV_CONTROL)
    TRACE_B_OUT   path of the raw JSON written at session end
"""

from __future__ import annotations

import ctypes
import json
import os
import time
from pathlib import Path

import pytest

from traceability.coverage_common import executed, run_gcovr_json

class GcovPerTest:
    def __init__(self, lib_path: Path, out_path: Path) -> None:
        # Same path as runner.hello_binding -> dlopen returns the same handle,
        # so these act on the counters of the library the tests call.
        lib = ctypes.CDLL(str(lib_path))
        try:
            self._reset = lib.cov_reset
            self._dump = lib.cov_dump
        except AttributeError as exc:
            raise pytest.UsageError(
                f"{lib_path} does not export cov_reset/cov_dump ({exc}); "
                "build it with `make build-trace` (-DACC_GCOV_CONTROL)") from exc
        self._reset.restype = self._dump.restype = None
        self._gcda_dir = lib_path.parent
        self._out_path = out_path
        self.tests: dict[str, dict] = {}
        self.gcovr_sec = 0.0

    def _delete_gcda(self) -> None:
        for gcda in self._gcda_dir.glob("*.gcda"):
            gcda.unlink()

    @pytest.hookimpl(wrapper=True)
    def pytest_runtest_protocol(self, item, nextitem):
        self.tests[item.nodeid] = {"outcome": "passed"}
        self._reset()            # counters := 0, also clears the "dumped" flag
        result = yield           # setup + call + teardown
        self._delete_gcda()      # __gcov_dump merges into an existing .gcda
        self._dump()
        t0 = time.perf_counter()
        # --filter src/ keeps traceability/csrc/gcov_control.c out of the result.
        report = run_gcovr_json(self._gcda_dir)
        self.gcovr_sec += time.perf_counter() - t0
        self.tests[item.nodeid]["coverage"] = executed(report)
        return result

    def pytest_runtest_logreport(self, report) -> None:
        entry = self.tests.get(report.nodeid)
        if entry is not None and report.outcome != "passed" and entry["outcome"] == "passed":
            entry["outcome"] = report.outcome

    def pytest_sessionfinish(self, session) -> None:
        self._out_path.write_text(json.dumps(
            {"tests": self.tests, "gcovr_sec": round(self.gcovr_sec, 3)}, indent=2))


def pytest_configure(config) -> None:
    lib = os.environ.get("HELLO_LIB")
    out = os.environ.get("TRACE_B_OUT")
    if not lib or not out:
        raise pytest.UsageError("gcov_plugin needs HELLO_LIB and TRACE_B_OUT")
    config.pluginmanager.register(GcovPerTest(Path(lib), Path(out)), "gcov_per_test")
