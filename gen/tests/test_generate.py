"""Offline tests for gen/generate_tests.py (fake API client, toy target, tmp output only)."""
import csv
import json
from types import SimpleNamespace

import pytest

from gen import generate_tests as g

ROOT = g.ROOT
TOY_ARGS = ["--requirements", "toy/requirements.yaml", "--target", "toy_thermo", "--req", "REQ-TOY-001"]


def _valid():
    return {"format": "scenario/1", "id": "x", "title": "ON press", "target": "toy_thermo",
            "verifies": ["REQ-TOY-001"], "origin": "ai",
            "defaults": {"temp": 20.0, "set_point": 20.0, "sensor_valid": True,
                         "btn_on": False, "btn_off": False},
            "steps": [{"repeat": 2, "expect": [{"out": "mode", "eq": "OFF"}]},
                      {"pulse": {"btn_on": True}, "expect": [{"out": "mode", "eq": "IDLE"}]}]}


class _Stream:
    def __init__(self, msg):
        self.msg = msg
        self.request_id = "req_fake"

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get_final_message(self):
        return self.msg


class Client:
    """Stands in for anthropic.Anthropic(): records request kwargs, returns fixed text."""

    def __init__(self, text, stop_reason="end_turn"):
        self.text, self.stop_reason, self.calls = text, stop_reason, []
        self.messages = self

    def stream(self, **kw):
        self.calls.append(kw)
        return _Stream(SimpleNamespace(
            content=[SimpleNamespace(type="text", text=self.text)], model="fake-model",
            stop_reason=self.stop_reason,
            usage=SimpleNamespace(to_json=lambda: '{"output_tokens": 1}'),
            to_json=lambda: json.dumps({"content": [{"type": "text", "text": self.text}]})))


def _run(tmp_path, text, n=4, extra=()):
    client = Client(text)
    out, csv_path = tmp_path / "run", tmp_path / "summary.csv"
    rc = g.main([*TOY_ARGS, "--n", str(n), "--out", str(out), "--csv", str(csv_path), *extra],
                client=client)
    rows = list(csv.DictReader(csv_path.open(encoding="utf-8"))) if csv_path.exists() else []
    return rc, out, rows, client


def test_invalid_scenarios_are_kept_and_counted_as_e3(tmp_path):
    no_steps = _valid()
    del no_steps["steps"]                                   # schema: required field missing
    wrong_target = dict(_valid(), target="acc")             # generation rule
    text = json.dumps({"scenarios": [_valid(), no_steps, wrong_target, "not an object"]})
    rc, out, rows, _ = _run(tmp_path, text)
    assert rc == 0
    r = rows[0]
    assert (r["requested"], r["received"], r["valid"], r["e3_invalid"], r["pass"]) == ("4", "4", "1", "3", "1")
    kept = sorted(p.name for p in (out / "invalid").iterdir())
    assert kept == ["REQ-TOY-001-1.json", "REQ-TOY-001-2.json", "REQ-TOY-001-3.json"]
    assert json.loads((out / "invalid" / "REQ-TOY-001-1.json").read_text())["scenario"] == no_steps
    assert len(list((out / "scenarios").iterdir())) == 1


def test_unparseable_response_is_kept_and_counted(tmp_path):
    rc, out, rows, _ = _run(tmp_path, "Sure! Here are your tests: {oops", n=2)
    assert rc == 0
    assert (rows[0]["e3_unparsed_response"], rows[0]["missing"], rows[0]["valid"]) == ("1", "2", "0")
    assert "raw_text" in json.loads((out / "invalid" / "REQ-TOY-001-response.json").read_text())


def test_wrong_expectation_is_fail_not_e3(tmp_path):
    bad = _valid()
    bad["steps"][1]["expect"][0]["eq"] = "HEATING"
    rc, _, rows, _ = _run(tmp_path, json.dumps({"scenarios": [bad]}), n=1)
    assert (rows[0]["valid"], rows[0]["fail"], rows[0]["e3_invalid"]) == ("1", "1", "0")


def test_request_sends_effort_and_no_temperature(tmp_path):
    _, out, _, client = _run(tmp_path, json.dumps({"scenarios": [_valid()]}), n=1)
    kw = client.calls[0]
    assert "temperature" not in kw
    assert kw["output_config"] == {"effort": "high"} and kw["model"] == "claude-sonnet-5-5"
    run = json.loads((out / "run.json").read_text())
    assert run["temperature"] is None and run["effort"] == "high"
    assert run["protocol"]["overrides"]["target"] == "toy_thermo"
    assert run["per_requirement"]["REQ-TOY-001"]["request_id"] == "req_fake"
    assert set(run["prompt_files"]) == {"system", "user_template", "format_doc"}
    assert len(run["requirements"]["sha256"]) == 64


def test_prompt_has_requirements_and_format_but_no_code(tmp_path):
    _, out, _, client = _run(tmp_path, json.dumps({"scenarios": []}), n=1)
    user = client.calls[0]["messages"][0]["content"]
    assert "REQ-TOY-001" in user and "expect_eventually" in user
    yaml_text = (ROOT / "toy" / "requirements.yaml").read_text(encoding="utf-8").rstrip()
    assert yaml_text in user  # the whole requirements file, verbatim
    code = (ROOT / "toy" / "thermo.c").read_text(encoding="utf-8")
    for ident in ("next_mode", "rate_limit", "#include", "thermo_step"):
        assert ident in code and ident not in user
    assert "runner/" not in user
    assert (out / "prompts" / "REQ-TOY-001.user.md").read_text(encoding="utf-8").strip() == user.strip()


def test_override_run_refuses_gen_runs(tmp_path):
    rc = g.main([*TOY_ARGS, "--n", "1", "--out", "gen/runs/should-not-exist"], client=Client("{}"))
    assert rc == 2 and not (ROOT / "gen" / "runs" / "should-not-exist").exists()


def test_unsealed_protocol_refuses_real_run(tmp_path):
    assert g.main(["--out", str(tmp_path / "x")], client=Client("{}")) == 2


def test_nan_string_input_is_valid_but_bare_nan_is_e3(tmp_path):
    ok = _valid()
    ok["defaults"]["temp"] = "NaN"
    _, _, rows, _ = _run(tmp_path / "a", json.dumps({"scenarios": [ok]}), n=1)
    assert (rows[0]["valid"], rows[0]["error"]) == ("1", "0")
    bare = json.dumps({"scenarios": [ok]}).replace('"NaN"', "NaN")
    _, _, rows, _ = _run(tmp_path / "b", bare, n=1)
    assert (rows[0]["e3_unparsed_response"], rows[0]["valid"]) == ("1", "0")
