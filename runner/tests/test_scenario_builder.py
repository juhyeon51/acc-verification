"""Tests for runner/scenario_builder.py (toy target only)."""
import json

import pytest

from contracts import SCHEMA_DIR
from runner.scenario_builder import ROOT, ScenarioBuildError, ScenarioBuilder

TOY = "toy/thermo.target.json"


def _original(name):
    return json.loads((ROOT / "toy" / "scenarios" / name).read_text(encoding="utf-8"))


def _rebuild_0001():
    o = _original("TC-TOY-0001.json")
    b = ScenarioBuilder(TOY, id=o["id"], title=o["title"], verifies=o["verifies"],
                        defaults={"temp": 20.0, "set_point": 20.0})
    s = o["steps"]
    b.hold(3, note=s[0]["note"], expect=s[0]["expect"])
    b.press("btn_on", note=s[1]["note"], expect=s[1]["expect"])
    b.hold(5, note=s[2]["note"], expect=s[2]["expect"])
    return b


def test_rebuilds_toy_0001_exactly():
    assert _rebuild_0001().to_dict() == _original("TC-TOY-0001.json")


def test_rebuilds_toy_0003_with_in_and_pulse_in_one_step():
    o = _original("TC-TOY-0003.json")
    b = ScenarioBuilder(TOY, id=o["id"], title=o["title"], verifies=o["verifies"],
                        defaults={"temp": 15.0, "set_point": 20.0})
    s = o["steps"]
    b.press("btn_on", expect=s[0]["expect"])
    b.hold(3, expect_last=s[1]["expect_last"])
    b.hold(2, in_={"sensor_valid": False}, note=s[2]["note"], expect=s[2]["expect"])
    b.step(note=s[3]["note"], expect=s[3]["expect"])
    b.step(in_={"sensor_valid": True}, pulse={"btn_on": True}, note=s[4]["note"], expect=s[4]["expect"])
    b.hold(5, expect=s[5]["expect"])
    b.press("btn_off", expect=s[6]["expect"])
    assert b.to_dict() == o


def test_defaults_are_buttons_false_and_healthy_sensor_only():
    b = ScenarioBuilder(TOY, id="TC-TOY-9000", title="t", verifies=["REQ-TOY-001"])
    assert b.defaults == {"btn_on": False, "btn_off": False, "sensor_valid": True}


def test_output_matches_schema():
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads((SCHEMA_DIR / "scenario-1.schema.json").read_text(encoding="utf-8"))
    jsonschema.validators.validator_for(schema)(schema).validate(_rebuild_0001().to_dict())


# ---- deliberate breakage: each must be rejected, not silently fixed ---------

def test_missing_numeric_input_is_error():
    b = ScenarioBuilder(TOY, id="TC-TOY-9001", title="t", verifies=["REQ-TOY-001"],
                        defaults={"temp": 20.0})          # set_point left out on purpose
    b.press("btn_on")
    with pytest.raises(ScenarioBuildError, match="set_point"):
        b.to_dict()


def test_missing_input_can_be_set_by_first_step():
    b = ScenarioBuilder(TOY, id="TC-TOY-9002", title="t", verifies=["REQ-TOY-001"],
                        defaults={"temp": 20.0})
    b.hold(2, in_={"set_point": 21.0})
    assert b.to_dict()["steps"][0] == {"in": {"set_point": 21.0}, "repeat": 2}


@pytest.mark.parametrize("call", [
    lambda b: b.press("btn_onn"),                      # typo in button name
    lambda b: b.hold(2, in_={"tmp": 1.0}),             # typo in input name
    lambda b: b.hold(0),                               # repeat < 1
    lambda b: b.press("btn_on", repeat=3),             # press is one cycle
], ids=["pulse-typo", "in-typo", "repeat-0", "press-repeat"])
def test_bad_step_is_error(call):
    b = ScenarioBuilder(TOY, id="TC-TOY-9003", title="t", verifies=["REQ-TOY-001"],
                        defaults={"temp": 20.0, "set_point": 20.0})
    with pytest.raises(ScenarioBuildError):
        call(b)


@pytest.mark.parametrize("kw", [
    {"verifies": []}, {"verifies": ["REQ-toy-1"]}, {"origin": "bot"},
    {"origin": "ai", "initial_state": {"mode": 1}},
], ids=["no-verifies", "bad-req-id", "bad-origin", "ai-initial-state"])
def test_bad_header_is_error(kw):
    args = dict(id="TC-TOY-9004", title="t", verifies=["REQ-TOY-001"])
    args.update(kw)
    with pytest.raises(ScenarioBuildError):
        ScenarioBuilder(TOY, **args)


def test_save_writes_id_json_and_refuses_overwrite(tmp_path):
    b = _rebuild_0001()
    p = b.save(tmp_path)
    assert p.name == "TC-TOY-0001.json"
    assert json.loads(p.read_text(encoding="utf-8")) == _original("TC-TOY-0001.json")
    with pytest.raises(ScenarioBuildError, match="exists"):
        b.save(tmp_path)


def test_expectations_are_copied_not_shared():
    exp = [{"out": "mode", "eq": "OFF"}]
    b = ScenarioBuilder(TOY, id="TC-TOY-9005", title="t", verifies=["REQ-TOY-001"],
                        defaults={"temp": 20.0, "set_point": 20.0})
    b.hold(1, expect=exp)
    exp[0]["eq"] = "IDLE"
    assert b.to_dict()["steps"][0]["expect"] == [{"out": "mode", "eq": "OFF"}]


# ---- NaN inputs (C1 D-1) ---------------------------------------------------

def test_float_nan_is_written_as_string_and_file_is_strict_json(tmp_path):
    from runner.scenario_runner import loads_strict, run_scenario
    b = ScenarioBuilder(TOY, id="TC-TOY-9010", title="t", verifies=["REQ-TOY-006"],
                        defaults={"temp": float("nan"), "set_point": 20.0})
    b.press("btn_on").hold(2, in_={"set_point": float("nan")})
    d = b.to_dict()
    assert d["defaults"]["temp"] == "NaN" and d["steps"][1]["in"] == {"set_point": "NaN"}
    p = b.save(tmp_path)
    assert loads_strict(p.read_text(encoding="utf-8")) == d
    assert run_scenario(d).outcome == "pass"


@pytest.mark.parametrize("call", [
    lambda b: b.hold(1, in_={"temp": float("inf")}),
    lambda b: b.hold(1, in_={"sensor_valid": float("nan")}),
    lambda b: b.hold(1, in_={"btn_on": "NaN"}),
], ids=["inf", "nan-bool", "nan-string-bool"])
def test_bad_nan_input_is_error(call):
    b = ScenarioBuilder(TOY, id="TC-TOY-9011", title="t", verifies=["REQ-TOY-006"],
                        defaults={"temp": 20.0, "set_point": 20.0})
    with pytest.raises(ScenarioBuildError):
        call(b)


def test_nan_in_expectation_refused_on_save(tmp_path):
    b = ScenarioBuilder(TOY, id="TC-TOY-9012", title="t", verifies=["REQ-TOY-005"],
                        defaults={"temp": 20.0, "set_point": 20.0})
    b.hold(1, expect=[{"out": "power", "eq": float("nan")}])
    with pytest.raises(ScenarioBuildError, match="NaN"):
        b.save(tmp_path)
    assert not (tmp_path / "TC-TOY-9012.json").exists()
