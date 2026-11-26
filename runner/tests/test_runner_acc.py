"""ACC target wiring only: descriptor/C layout match and an expectation-free run.

No ACC expected values here (CLAUDE.md: baseline expectations are written by the
student; AI/oracle expectations only via gen/). Inputs below are arbitrary.
"""
import copy
import json

import pytest

from runner.scenario_builder import ScenarioBuilder
from runner.scenario_runner import ROOT, TARGETS, Target, TargetError, run_scenario

ACC_DESC = json.loads((ROOT / TARGETS["acc"]).read_text(encoding="utf-8"))


def test_acc_descriptor_matches_c_layout():
    Target(ACC_DESC)  # raises TargetError on any mismatch


def _broken(kind, fn):
    d = copy.deepcopy(ACC_DESC)
    fn(d["structs"][kind])
    return d


def _swap(a, b):
    def f(fs):
        i = next(k for k, x in enumerate(fs) if x["name"] == a)
        j = next(k for k, x in enumerate(fs) if x["name"] == b)
        fs[i], fs[j] = fs[j], fs[i]
    return f


def _retype(name, typ):
    def f(fs):
        next(x for x in fs if x["name"] == name)["type"] = typ
    return f


@pytest.mark.parametrize("kind, fn", [
    ("input", _swap("c", "dv")),                         # same-type swap
    ("state", _retype("notice_remaining", "int64")),     # hidden by tail padding
    ("output", lambda fs: fs.pop()),                     # missing field
], ids=["swap-c-dv", "int32-int64-padding", "missing-field"])
def test_broken_acc_descriptor_is_rejected(kind, fn):
    with pytest.raises(TargetError):
        Target(_broken(kind, fn))


def test_expectation_free_run():
    b = ScenarioBuilder("runner/targets/acc.target.json", id="TC-ACC-9999", title="wiring only",
                        verifies=["REQ-ACC-001"],
                        defaults={"v_ego": 20.0, "v_set": 25.0, "lead_detected": False,
                                  "range_valid": False, "c": 0.0, "dv": 0.0,
                                  "driver_brake": False, "accel_override": False})
    b.press("btn_on").hold(10).press("btn_set").hold(20)
    res = run_scenario(b.to_dict())
    assert (res.outcome, res.cycles, res.failures) == ("pass", 32, [])


def test_missing_acc_input_is_error():
    scn = {"format": "scenario/1", "id": "TC-ACC-9998", "target": "acc", "verifies": ["REQ-ACC-001"],
           "origin": "human", "defaults": {"v_ego": 20.0}, "steps": [{}]}
    res = run_scenario(scn)
    assert res.outcome == "error" and "unset" in res.error
