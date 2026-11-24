"""계약(W0) 자체의 시험: 식별자 규칙, 로더 출력 자료형, 스키마와 예제 파일의 일치."""
import json
from pathlib import Path

import pytest

from contracts import (
    SCHEMA_DIR, Requirement, RequirementSet,
    extract_implements, function_ref, parse_function_ref, REQ_ID_RE,
)

ROOT = Path(__file__).resolve().parents[2]


# ---- C2 태그 문법 -------------------------------------------------------

@pytest.mark.parametrize("text, ids", [
    ("/* @implements REQ-ACC-007 */", ["REQ-ACC-007"]),
    ("/* @implements REQ-ACC-007, REQ-ACC-012 */", ["REQ-ACC-007", "REQ-ACC-012"]),
    ("/* @implements REQ-ACC-007,REQ-ACC-012 */", ["REQ-ACC-007", "REQ-ACC-012"]),
    ("/*\n * 설명\n * @implements REQ-TOY-001, REQ-TOY-002\n * @implements REQ-TOY-002, REQ-TOY-003\n */",
     ["REQ-TOY-001", "REQ-TOY-002", "REQ-TOY-003"]),
    ("/* 태그 없음 */", []),
])
def test_extract_implements(text, ids):
    assert extract_implements(text) == ids


@pytest.mark.parametrize("bad", [
    "/* @implements REQ-ACC-7 */",          # 세 자리 아님
    "/* @implements req-acc-007 */",        # 소문자
    "/* @implements */",                    # ID 없음
    "/* @implements: REQ-ACC-007 */",       # 콜론
])
def test_malformed_tag_is_error_not_silently_ignored(bad):
    with pytest.raises(ValueError):
        extract_implements(bad)


def test_toy_source_tags_are_well_formed_and_known():
    """thermo.c의 모든 태그가 문법에 맞고 toy 요구사항에 있는 ID인지 (주석 단위의 거친 확인)."""
    import re
    yaml = pytest.importorskip("yaml")
    src = (ROOT / "toy" / "thermo.c").read_text(encoding="utf-8")
    ids = set()
    for comment in re.findall(r"/\*.*?\*/", src, flags=re.S):
        ids.update(extract_implements(comment))
    reqs = yaml.safe_load((ROOT / "toy" / "requirements.yaml").read_text(encoding="utf-8"))
    known = {r["id"] for r in reqs["requirements"]}
    assert ids == known  # 장난감은 모든 요구사항에 구현 함수가 있다


def test_req_id_pattern():
    assert REQ_ID_RE.match("REQ-ACC-034")
    assert REQ_ID_RE.match("REQ-TOY-001")
    assert not REQ_ID_RE.match("REQ-ACC-0341")


def test_function_ref_roundtrip():
    ref = function_ref("toy\\thermo.c", "next_mode")
    assert ref == "toy/thermo.c::next_mode"
    assert parse_function_ref(ref) == ("toy/thermo.c", "next_mode")
    with pytest.raises(ValueError):
        function_ref("/abs/path.c", "f")


# ---- C3 로더 출력 -------------------------------------------------------

def test_requirement_set_basic():
    r1 = Requirement(id="REQ-TOY-001", title="t", text="x", kind="functional", asil="QM", status="accepted")
    r2 = Requirement(id="REQ-TOY-002", title="t", text="x", kind="safety", asil="B",
                     status="accepted", safety_goals=("SG-T1",))
    rs = RequirementSet(version="0.1", source="toy/requirements.yaml", items=(r1, r2))
    assert rs.ids == ("REQ-TOY-001", "REQ-TOY-002")
    assert "REQ-TOY-002" in rs and rs.get("REQ-TOY-002").asil == "B"
    with pytest.raises(ValueError):
        RequirementSet(version="0.1", source="x", items=(r1, r1))
    with pytest.raises(ValueError):
        Requirement(id="REQ-TOY-003", title="t", text="x", kind="safety", asil="E", status="accepted")


# ---- C1, C4 스키마 ------------------------------------------------------

def _validator(name):
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads((SCHEMA_DIR / name).read_text(encoding="utf-8"))
    cls = jsonschema.validators.validator_for(schema)
    cls.check_schema(schema)
    return cls(schema)


@pytest.mark.parametrize("path", sorted((ROOT / "toy" / "scenarios").glob("*.json")), ids=lambda p: p.stem)
def test_example_scenarios_match_schema(path):
    v = _validator("scenario-1.schema.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    v.validate(data)
    assert data["id"] == path.stem  # 파일 이름 = 시나리오 ID


def test_scenario_schema_rejects_ambiguous_check():
    v = _validator("scenario-1.schema.json")
    base = {"format": "scenario/1", "id": "TC-X-1", "target": "toy_thermo",
            "verifies": ["REQ-TOY-001"], "origin": "human"}
    two_ops = dict(base, steps=[{"expect": [{"out": "mode", "eq": "IDLE", "ne": "OFF"}]}])
    out_and_expr = dict(base, steps=[{"expect": [{"out": "mode", "eq": "IDLE", "expr": "True"}]}])
    for bad in (two_ops, out_and_expr):
        assert not v.is_valid(bad)


def test_toy_target_matches_schema():
    v = _validator("target-1.schema.json")
    v.validate(json.loads((ROOT / "toy" / "thermo.target.json").read_text(encoding="utf-8")))


def test_result_schema_examples():
    v = _validator("result-1.schema.json")
    run = {"id": "20261125T101500Z-a1b2c3", "created": "2026-11-25T10:15:00Z",
           "tool": "runner/0.1", "target": "toy_thermo", "git": {"commit": "abc", "dirty": False}}
    v.validate({"format": "result/1", "kind": "test", "run": run, "records": [
        {"test_id": "TC-TOY-0001", "verifies": ["REQ-TOY-001"], "origin": "human", "outcome": "fail",
         "failures": [{"step": 1, "cycle": 3, "where": "expect", "check": {"out": "mode", "eq": "IDLE"},
                       "req": "REQ-TOY-001", "actual": "OFF", "message": "mode == IDLE 기대, 실제 OFF"}]}]})
    v.validate({"format": "result/1", "kind": "coverage", "run": run, "records": [
        {"test_id": "TC-TOY-0001", "functions": {"toy/thermo.c::next_mode": 9, "toy/thermo.c::rate_limit": 0}}]})
    v.validate({"format": "result/1", "kind": "mutation", "run": run, "records": [
        {"mutant_id": "M-0001", "function": "toy/thermo.c::rate_limit", "targets": ["REQ-TOY-005"],
         "operator": "ROR", "location": {"file": "toy/thermo.c", "line": 58}, "original": ">",
         "replacement": ">=", "status": "killed", "killed_by": ["TC-TOY-0002"]}]})
    # 종류가 맞지 않는 레코드는 거부
    assert not v.is_valid({"format": "result/1", "kind": "mutation", "run": run,
                           "records": [{"test_id": "TC-TOY-0001", "functions": {}}]})
