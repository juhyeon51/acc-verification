"""Tests for the tag parser, mutant generator and gates 1/2 (toy target, tmp dirs only)."""
import csv
import json
import shutil

import pytest

from mutation.mutants import generate
from runner.scenario_builder import ScenarioBuilder
from traceability import gates
from traceability.tags import TagError, parse_file, parse_files

ROOT = gates.ROOT
TOY = "toy/thermo.target.json"
ALL_TOY = ",".join(f"REQ-TOY-00{i}" for i in range(1, 8))


# ---- tag parser --------------------------------------------------------------

def test_toy_tags_and_line_ranges():
    tm = parse_files(["toy/thermo.c"])
    got = {f.name: (f.reqs, f.start_line, f.end_line) for f in tm.functions}
    assert set(got) == {"update_invalid_count", "next_mode", "rate_limit", "next_power"}
    assert len(got["next_mode"][0]) == 6 and tm.functions[1].one_to_many
    src = (ROOT / "toy/thermo.c").read_text(encoding="utf-8").split("\n")
    for f in tm.functions:
        assert f.name in src[f.start_line - 1] and src[f.end_line - 1].startswith("}")


@pytest.mark.parametrize("code", [
    "/* @implements REQ-TOY-001 */\n\nstatic int f(void)\n{\n    return 0;\n}\n",   # blank line
    "// @implements REQ-TOY-001\nstatic int f(void)\n{\n    return 0;\n}\n",       # line comment
    "/* uses @implements style */\nstatic int f(void)\n{\n    return 0;\n}\n",      # descriptive text
    "/* @implements REQ-TOY-999 */\nstatic int f(void)\n{\n    return 0;\n}\n",     # unknown ID
    "/* @implements REQ-TOY-001 */\nint f(void);\n",                                 # declaration
    "/* @implements REQ-TOY-001 */\n",                                               # end of file
], ids=["blank-line", "line-comment", "descriptive", "unknown-id", "declaration", "eof"])
def test_bad_tags_are_errors(tmp_path, code):
    p = tmp_path / "x.c"
    p.write_text(code, encoding="utf-8")
    with pytest.raises(TagError):
        parse_file(p, {"REQ-TOY-001"}, root=tmp_path)


def test_multiline_tags_are_merged(tmp_path):
    p = tmp_path / "x.c"
    p.write_text("/*\n * @implements REQ-A-001\n * @implements REQ-A-002, REQ-A-001\n */\n"
                 "static int f(int a)\n{\n    return a;\n}\n", encoding="utf-8")
    (f,) = parse_file(p, root=tmp_path).functions
    assert f.reqs == ("REQ-A-001", "REQ-A-002") and (f.start_line, f.end_line) == (5, 8)


# ---- mutants -----------------------------------------------------------------

def test_mutants_only_in_tagged_code():
    tm = parse_files(["toy/thermo.c"])
    text = (ROOT / "toy/thermo.c").read_text(encoding="utf-8")
    ms = generate(tm)
    assert {m.operator for m in ms} == {"ROR", "AOR", "LCR", "NEG", "CRP"}
    for m in ms:
        fn = next(f for f in tm.functions if f.ref == m.function)
        assert fn.body_start <= m.start < m.end <= fn.body_end
        assert m.targets == fn.reqs
        mutated = m.apply(text)
        assert mutated != text and "포화" in mutated      # comment in update_invalid_count untouched
    assert not any("thermo_step" in m.function for m in ms)


# ---- gates (deliberate breakage) ----------------------------------------------

def _heat(sid, req, *, checks=True):
    b = ScenarioBuilder(TOY, id=sid, title="heat", verifies=[req], defaults={"temp": 20.0, "set_point": 20.0})
    b.press("btn_on")
    exp = [{"out": "power", "in": [0.0, 0.1]}] if checks else None
    b.step(in_={"temp": 19.4}, expect=exp)
    b.hold(12, expect=[{"out": "power", "le": 1.0}, {"out": "mode", "eq": "HEATING"}] if checks else None,
           expect_last=[{"out": "power", "eq": 1.0}] if checks else None)
    return b


def _summary(out):
    return {r["req_id"]: r for r in csv.DictReader((out / "summary.csv").open(encoding="utf-8"))}


def _gate1(out):
    return list(csv.DictReader((out / "gate1.csv").open(encoding="utf-8")))


def test_test_without_checks_scores_zero_in_gate2(tmp_path):
    base, ai = tmp_path / "base", tmp_path / "ai"
    _heat("TC-TOY-7001", "REQ-TOY-005").save(base)
    _heat("AI-TOY-7002", "REQ-TOY-005", checks=False).save(ai)
    out = tmp_path / "out"
    assert gates.main(["--base", str(base), "--ai", str(ai), "--target", "toy_thermo",
                       "--reqs", "REQ-TOY-005", "--out", str(out), "--work", str(tmp_path / "w")]) == 0
    s = _summary(out)["REQ-TOY-005"]
    assert int(s["mutants"]) > 0
    assert float(s["ai_gate1_pass_rate"]) == 1.0           # it does run the code ...
    assert float(s["ai_mutation_score"]) == 0.0           # ... but checks nothing
    assert float(s["base_mutation_score"]) > 0.0


def test_test_running_only_other_requirements_fails_gate1(tmp_path):
    # scratch copy: REQ-TOY-005 tagged on rate_limit only (next_power untagged)
    src = tmp_path / "src"
    (src / "toy").mkdir(parents=True)
    for f in ("thermo.c", "thermo.h", "requirements.yaml"):
        shutil.copy(ROOT / "toy" / f, src / "toy" / f)
    c = (src / "toy/thermo.c").read_text(encoding="utf-8")
    tag = "/* @implements REQ-TOY-005 */\nstatic double next_power"
    assert tag in c
    (src / "toy/thermo.c").write_text(c.replace(tag, "/* power selection */\nstatic double next_power"),
                                      encoding="utf-8")
    cfg = tmp_path / "target.json"
    cfg.write_text(json.dumps({"name": "toy_thermo", "src_root": str(src), "sources": ["toy/thermo.c"],
                               "tag_files": ["toy/thermo.c"], "cov_filter": "toy/",
                               "requirements": str(src / "toy/requirements.yaml"),
                               "neutral": str(ROOT / "gates/neutral/NEUTRAL-TOY.json")}), encoding="utf-8")
    base = tmp_path / "base"
    off = ScenarioBuilder(TOY, id="TC-TOY-7101", title="stays OFF", verifies=["REQ-TOY-005"],
                          defaults={"temp": 20.0, "set_point": 20.0})
    off.hold(5, expect=[{"out": "power", "eq": 0.0}])
    off.save(base)
    _heat("TC-TOY-7102", "REQ-TOY-005").save(base)
    out = tmp_path / "out"
    assert gates.main(["--base", str(base), "--target-config", str(cfg), "--reqs", "REQ-TOY-005",
                       "--out", str(out), "--work", str(tmp_path / "w")]) == 0
    rows = {r["test_id"]: r for r in _gate1(out)}
    assert rows["TC-TOY-7101"]["tagged_functions"] == "rate_limit"
    assert rows["TC-TOY-7101"]["gate1"] == "fail"           # only next_mode etc. ran
    assert rows["TC-TOY-7102"]["gate1"] == "pass"
    assert float(_summary(out)["REQ-TOY-005"]["base_gate1_pass_rate"]) == 0.5


def test_failing_on_original_does_not_kill(tmp_path):
    base = tmp_path / "base"
    b = _heat("TC-TOY-7201", "REQ-TOY-005")
    b.hold(1, expect=[{"out": "mode", "eq": "OFF"}])        # wrong: fails on the original too
    b.save(base)
    out = tmp_path / "out"
    gates.main(["--base", str(base), "--target", "toy_thermo", "--reqs", "REQ-TOY-005",
                "--out", str(out), "--work", str(tmp_path / "w")])
    s = _summary(out)["REQ-TOY-005"]
    assert (s["base_tests"], s["base_tests_passing_original"], s["base_mutation_score"]) == ("1", "0", "")


def test_one_to_many_mutants_count_for_every_tagged_requirement(tmp_path):
    out = tmp_path / "out"
    gates.main(["--base", "toy/scenarios", "--target", "toy_thermo", "--reqs", ALL_TOY,
                "--out", str(out), "--work", str(tmp_path / "w")])
    s = _summary(out)
    rows = list(csv.DictReader((out / "mutants.csv").open(encoding="utf-8")))
    nm = [r for r in rows if r["function"].endswith("::next_mode")]
    assert nm and all(r["one_to_many"] == "True" for r in nm)
    for req in ("REQ-TOY-001", "REQ-TOY-002", "REQ-TOY-007"):
        assert s[req]["one_to_many"] == "True" and int(s[req]["mutants"]) == len(nm)


def test_other_requirement_lines_only_fails_gate1_on_original_toy(tmp_path):
    """Original toy (tags untouched): a REQ-TOY-005 test that only adds REQ-TOY-006 lines fails."""
    base = tmp_path / "base"
    b = ScenarioBuilder(TOY, id="TC-TOY-7301", title="sensor glitch in IDLE", verifies=["REQ-TOY-005"],
                        defaults={"temp": 20.0, "set_point": 20.0})
    b.press("btn_on").hold(3).hold(2, in_={"sensor_valid": False}).hold(3, in_={"sensor_valid": True},
                                                                           expect=[{"out": "power", "eq": 0.0}])
    b.save(base)
    _heat("TC-TOY-7302", "REQ-TOY-005").save(base)
    out = tmp_path / "out"
    assert gates.main(["--base", str(base), "--target", "toy_thermo", "--reqs", "REQ-TOY-005",
                       "--out", str(out), "--work", str(tmp_path / "w")]) == 0
    rows = {r["test_id"]: r for r in _gate1(out)}
    assert rows["TC-TOY-7301"]["gate1"] == "fail" and rows["TC-TOY-7302"]["gate1"] == "pass"
    run = json.loads((out / "gates_run.json").read_text(encoding="utf-8"))
    cov = next(t for t in run["gate1_coverage"].values() if t["test_id"] == "TC-TOY-7301")["coverage"]
    neutral = next(t for t in run["gate1_coverage"].values() if t["group"] == "neutral")["coverage"]
    extra = set(cov["toy/thermo.c"]["lines"]) - set(neutral["toy/thermo.c"]["lines"])
    assert extra and not extra & set(run["gate1_remaining_lines"]["REQ-TOY-005"]["toy/thermo.c"])
    assert int(_summary(out)["REQ-TOY-005"]["gate1_remaining_lines"]) > 0


def test_requirement_with_no_remaining_lines_is_undecidable():
    from traceability.tags import TaggedFunction, TagMap
    f = TaggedFunction("x.c", "always", ("REQ-X-001",), 10, 14, 0, 0)
    g = TaggedFunction("x.c", "sometimes", ("REQ-X-002",), 20, 24, 0, 0)
    tests = {"n": {"group": "neutral", "test_id": "N", "verifies": [],
                   "coverage": {"x.c": {"lines": [10, 11, 12, 20]}},
                   "instrumented": {"x.c": [10, 11, 12, 20, 21, 22]}},
             "t": {"group": "base", "test_id": "T", "verifies": ["REQ-X-001", "REQ-X-002"],
                   "coverage": {"x.c": {"lines": [10, 11, 12, 20, 22]}}, "outcome": "passed",
                   "scenario_outcome": "pass"}}
    tm = TagMap([f, g])
    rem = gates.remaining_lines(tests, tm, ["REQ-X-001", "REQ-X-002"])
    assert rem["REQ-X-001"] == {} and rem["REQ-X-002"] == {"x.c": {21, 22}}
    rows = {r["req_id"]: r for r in gates.gate1_rows(tests, tm, ["REQ-X-001", "REQ-X-002"], rem)}
    assert rows["REQ-X-001"]["gate1"] == gates.UNDECIDABLE
    assert rows["REQ-X-002"]["gate1"] == "pass" and rows["REQ-X-002"]["remaining_lines"] == 2
