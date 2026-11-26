"""pytest integration: one pytest item = one C1 scenario (decision 001 method B).

Usage in a test module:

    import pytest
    from runner.pytest_scenarios import scenario_params, check_scenario

    @pytest.mark.parametrize("scenario", scenario_params("toy/scenarios"))
    def test_scenario(scenario, record_property):
        check_scenario(scenario, record_property)

Each item carries (readable from any hook, e.g. gate 1/2 or the gcov plugin):
  - marker `verifies`  : args = requirement IDs from the scenario's `verifies`
  - marker `scenario`  : kwargs id=<scenario id>, origin=<human|ai>, path=<repo-relative>
  - user_properties    : scenario_id, verifies, origin, outcome (pass|fail|error), after the run
`scenario_meta(item)` returns the first two as a dict. The pytest param id is the scenario id.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from runner.scenario_runner import ROOT, ScenarioError, load_scenario, run_scenario


class ScenarioFailed(AssertionError):
    """A check was false (C1-4 `fail`)."""


class ScenarioDefect(AssertionError):
    """The scenario cannot be judged (C1-4 `error`)."""


def _files(paths) -> list[Path]:
    out: list[Path] = []
    for p in paths:
        p = Path(p)
        if not p.is_absolute():
            p = ROOT / p
        out.extend(sorted(p.glob("*.json")) if p.is_dir() else [p])
    return out


def _rel(p: Path) -> str:
    try:
        return p.relative_to(ROOT).as_posix()
    except ValueError:
        return p.as_posix()


def scenario_params(*paths) -> list:
    """pytest.param per scenario file (directories are globbed for *.json)."""
    params = []
    for path in _files(paths):
        try:
            scn = load_scenario(path)
        except (ValueError, ScenarioError) as e:  # bad JSON / name mismatch -> error item, not lost
            scn = {"_load_error": f"{path.name}: {e}"}
        sid = scn.get("id") if isinstance(scn.get("id"), str) else path.stem
        verifies = scn.get("verifies") if isinstance(scn.get("verifies"), list) else []
        params.append(pytest.param(
            scn, id=sid,
            marks=[pytest.mark.verifies(*verifies),
                   pytest.mark.scenario(id=sid, origin=scn.get("origin"), path=_rel(path))]))
    return params


def scenario_meta(item) -> dict:
    """{'test_id', 'verifies', 'origin', 'path'} for a scenario item, or {} for other items."""
    m = item.get_closest_marker("scenario")
    if m is None:
        return {}
    v = item.get_closest_marker("verifies")
    return {"test_id": m.kwargs["id"], "verifies": list(v.args) if v else [],
            "origin": m.kwargs.get("origin"), "path": m.kwargs.get("path")}


def check_scenario(scn: dict, record_property=None, library=None):
    """Run and judge one scenario; raise on fail/error. Returns the Result on pass."""
    if "_load_error" in scn:
        if record_property:
            record_property("outcome", "error")
        raise ScenarioDefect(f"ERROR (scenario defect): {scn['_load_error']}")
    res = run_scenario(scn, library)
    if record_property:
        record_property("scenario_id", res.test_id)
        record_property("verifies", res.verifies)
        record_property("origin", res.origin)
        record_property("outcome", res.outcome)
    if res.outcome == "error":
        raise ScenarioDefect(res.summary())
    if res.outcome == "fail":
        raise ScenarioFailed(res.summary())
    return res
