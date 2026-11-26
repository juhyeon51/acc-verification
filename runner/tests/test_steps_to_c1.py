"""Tests for runner/steps_to_c1.py with a fake scenario list on the toy target."""
import copy
import json

import pytest

from runner.scenario_builder import ScenarioBuildError
from runner.scenario_runner import load_scenario, run_scenario
from runner.steps_to_c1 import write_all

TOY = "toy/thermo.target.json"
DEFAULTS = {"temp": 20.0, "set_point": 20.0}

HEAT = {
    "id": "TC-TOY-8001", "verifies": ["REQ-TOY-001", "REQ-TOY-003", "REQ-TOY-005"],
    "title": "ON, then heat with rate limit",
    "steps": [
        {"n": 3, "inputs": {}, "expect": {"mode": ("eq", "OFF"), "power": ("approx", 0.0)}},
        {"n": 1, "inputs": {"btn_on": True}, "expect": {"mode": ("eq", "IDLE")}},
        {"n": 1, "inputs": {"temp": 19.4},
         "expect": {"mode": ("eq", "HEATING"), "power": ("between", 0.0, 0.1)}},
        {"n": 12, "inputs": {}, "expect": {"mode": ("eq", "HEATING"),
                                            "power": [("ge", 0.0), ("le", 1.0)]}},
    ],
}
NAN = {
    "id": "TC-TOY-8002", "verifies": ["REQ-TOY-006"], "title": "NaN temperature input",
    "steps": [{"n": 1, "inputs": {"btn_on": True}}, {"n": 2, "inputs": {"temp": float("nan")}}],
}


def _write(tmp_path, scenarios, defaults=DEFAULTS):
    return write_all(scenarios, defaults, tmp_path, target=TOY)


def test_converts_to_expected_c1(tmp_path):
    (p,) = _write(tmp_path, [HEAT])
    scn = load_scenario(p)
    assert p.name == "TC-TOY-8001.json"
    assert (scn["origin"], scn["target"]) == ("human", "toy_thermo")
    assert scn["defaults"] == {"temp": 20.0, "set_point": 20.0, "sensor_valid": True,
                               "btn_on": False, "btn_off": False}
    assert scn["steps"] == [
        {"repeat": 3, "expect": [{"out": "mode", "eq": "OFF"}, {"out": "power", "eq": 0.0, "tol": 1e-6}]},
        {"pulse": {"btn_on": True}, "expect": [{"out": "mode", "eq": "IDLE"}]},   # not sticky
        {"in": {"temp": 19.4}, "expect": [{"out": "mode", "eq": "HEATING"}, {"out": "power", "in": [0.0, 0.1]}]},
        {"repeat": 12, "expect": [{"out": "mode", "eq": "HEATING"},
                                  {"out": "power", "ge": 0.0}, {"out": "power", "le": 1.0}]},
    ]
    assert run_scenario(scn).outcome == "pass"


def test_nan_input_written_as_string(tmp_path):
    (p,) = _write(tmp_path, [NAN])
    assert '"temp": "NaN"' in p.read_text(encoding="utf-8")
    assert run_scenario(load_scenario(p)).outcome == "pass"


def test_wrong_expected_value_fails(tmp_path):
    bad = copy.deepcopy(HEAT)
    bad["steps"][1]["expect"] = {"mode": ("eq", "HEATING")}
    (p,) = _write(tmp_path, [bad])
    res = run_scenario(load_scenario(p))
    assert res.outcome == "fail" and (res.failures[0].step, res.failures[0].cycle) == (1, 3)


def _with_step(step):
    s = copy.deepcopy(HEAT)
    s["steps"].append(step)
    return s


@pytest.mark.parametrize("scn", [
    _with_step({"n": 3, "inputs": {"btn_off": True}}),                    # press held for n cycles
    _with_step({"n": 1, "expect": {"power": ("lt", 1.0)}}),               # unsupported operator
    _with_step({"n": 1, "expect": {"power": ("between", 1.0, 0.0)}}),
    _with_step({"n": 1, "expect": {"power": ("approx", float("nan"))}}),  # NaN expectation
    _with_step({"n": 1, "expect": {"power": ("eq", float("nan"))}}),
    _with_step({"n": 1, "inputs": {"temp": float("inf")}}),
    _with_step({"n": 1, "inputs": {"tmp": 1.0}}),                         # unknown input
    _with_step({"n": 1, "inputs": {"btn_on": 1}}),                        # button not a bool
    _with_step({"n": 1, "repeat": 2}),                                    # unknown step key
], ids=["button-n3", "op-lt", "between-reversed", "approx-nan", "eq-nan", "inf-input",
        "unknown-input", "button-int", "unknown-key"])
def test_bad_input_is_refused_and_nothing_written(tmp_path, scn):
    with pytest.raises(ScenarioBuildError):
        _write(tmp_path, [NAN, scn])
    assert list(tmp_path.iterdir()) == []


def test_missing_input_and_duplicates_are_refused(tmp_path):
    with pytest.raises(ScenarioBuildError, match="set_point"):
        _write(tmp_path, [HEAT], defaults={"temp": 20.0})
    with pytest.raises(ScenarioBuildError, match="duplicate"):
        _write(tmp_path, [HEAT, HEAT])
    with pytest.raises(ScenarioBuildError, match="defaults"):
        _write(tmp_path, [HEAT], defaults={**DEFAULTS, "btn_on": True})
    assert list(tmp_path.iterdir()) == []


def test_existing_file_means_nothing_written(tmp_path):
    (tmp_path / "TC-TOY-8002.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ScenarioBuildError, match="already"):
        _write(tmp_path, [HEAT, NAN])
    assert sorted(p.name for p in tmp_path.iterdir()) == ["TC-TOY-8002.json"]
