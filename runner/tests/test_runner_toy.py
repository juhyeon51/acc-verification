"""Runner tests on the toy target (W2). ACC expected values are never written here."""
import copy
import json

import pytest

from runner.pytest_scenarios import check_scenario, scenario_meta, scenario_params
from runner.scenario_runner import ROOT, run_scenario

TOY_SCN = ROOT / "toy" / "scenarios"
# TC-TOY-0002 uses `converge` and `expr`, which this runner reports as unsupported (C1 D-1).
UNSUPPORTED = {"TC-TOY-0002"}


def _toy(name):
    return json.loads((TOY_SCN / f"{name}.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("scenario", [p for p in scenario_params(TOY_SCN) if p.id not in UNSUPPORTED])
def test_toy_scenario(scenario, record_property, request):
    # the requirement tags are readable from the pytest item itself
    meta = scenario_meta(request.node)
    assert meta["test_id"] == scenario["id"] and meta["verifies"] == scenario["verifies"]
    check_scenario(scenario, record_property)


def test_unsupported_checks_are_error_not_pass():
    res = run_scenario(_toy("TC-TOY-0002"))
    assert res.outcome == "error" and "not supported" in res.error


# ---- deliberate breakage: a wrong expected value must be `fail` --------------

def test_wrong_expected_value_fails():
    scn = copy.deepcopy(_toy("TC-TOY-0001"))
    scn["steps"][1]["expect"][0]["eq"] = "HEATING"   # true behaviour is IDLE
    res = run_scenario(scn)
    assert res.outcome == "fail"
    f = res.failures[0]
    assert (f.step, f.cycle, f.where, f.req, f.actual) == (1, 3, "expect", "REQ-TOY-001", "IDLE")


# ---- C1 NaN extension: only the string "NaN", only in float inputs -----------

def _nan_base(**defaults):
    scn = copy.deepcopy(_toy("TC-TOY-0001"))
    scn["defaults"].update(defaults)
    scn["steps"] = [{"repeat": 2}]          # no expectations: wiring only
    return scn


def test_nan_string_in_float_input_runs():
    scn = _nan_base(temp="NaN")
    scn["steps"].append({"in": {"set_point": "NaN"}})
    res = run_scenario(scn)
    assert (res.outcome, res.cycles) == ("pass", 3)


@pytest.mark.parametrize("change", [
    lambda s: s["defaults"].update(sensor_valid="NaN"),               # bool input
    lambda s: s.update(initial_state={"invalid_count": "NaN"}),       # int field (state)
    lambda s: s.update(initial_state={"power": "NaN"}),               # float, but not an input
    lambda s: s["defaults"].update(temp="nan"),                       # wrong spelling
    lambda s: s["defaults"].update(temp="Infinity"),
    lambda s: s["defaults"].update(temp="abc"),
    lambda s: s["defaults"].update(temp=float("nan")),                # bare NaN token -> float
    lambda s: s["defaults"].update(temp=float("inf")),
    lambda s: s["steps"].append({"expect": [{"out": "power", "eq": "NaN"}]}),
    lambda s: s["steps"].append({"expect": [{"out": "power", "le": "NaN"}]}),
    lambda s: s["steps"].append({"expect": [{"out": "power", "in": [0.0, "NaN"]}]}),
    lambda s: s["steps"].append({"expect": [{"out": "power", "le": float("inf")}]}),
], ids=["bool-input", "int-state", "float-state", "nan-lower", "Infinity", "abc",
        "bare-nan", "bare-inf", "expect-eq", "expect-le", "expect-in", "expect-inf"])
def test_nan_misuse_is_error(change):
    scn = _nan_base()
    change(scn)
    res = run_scenario(scn)
    assert res.outcome == "error", res.summary()


def test_bare_nan_token_in_file_is_error(tmp_path):
    from runner.scenario_runner import ScenarioError, load_scenario
    p = tmp_path / "TC-TOY-9200.json"
    p.write_text(json.dumps(dict(_nan_base(temp=float("nan")), id="TC-TOY-9200")), encoding="utf-8")
    assert "NaN" in p.read_text()
    with pytest.raises(ScenarioError, match="non-standard JSON"):
        load_scenario(p)
