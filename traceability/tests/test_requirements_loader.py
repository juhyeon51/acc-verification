"""Requirement loader (C3) tests: the real file loads, and each deliberate breakage is rejected.

Breakage tests edit a parsed copy and dump it into tmp_path. A control test checks that the
unmodified round-trip loads, so each failure below is caused by the edit and nothing else.
Each pytest.raises matches the specific message, so an unrelated error cannot make a test pass.
"""
import copy
from pathlib import Path
from types import MappingProxyType

import pytest
import yaml

from contracts import RequirementSet
from traceability.requirements_loader import DEFAULT_PATH, REPO_ROOT, RequirementsError, load_requirements

ORIGINAL = yaml.safe_load(DEFAULT_PATH.read_text(encoding="utf-8"))


def _req(doc, rid):
    return next(r for r in doc["requirements"] if r["id"] == rid)


def _write(tmp_path: Path, doc) -> Path:
    p = tmp_path / "requirements.yaml"
    p.write_text(yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return p


def _load_broken(tmp_path, edit):
    doc = copy.deepcopy(ORIGINAL)
    edit(doc)
    return load_requirements(_write(tmp_path, doc), root=tmp_path)


# ---- real file --------------------------------------------------------------

def test_real_file_loads():
    rs = load_requirements()
    assert isinstance(rs, RequirementSet)
    assert len(rs) == 36
    assert rs.version == ORIGINAL["meta"]["version"]
    assert rs.source == "requirements/requirements.yaml"


def test_field_mapping():
    rs = load_requirements()
    r = rs.get("REQ-ACC-013")
    raw = _req(ORIGINAL, "REQ-ACC-013")
    assert r.kind == raw["type"]
    assert r.safety_goals == tuple(raw["safety_goal"])
    assert r.verification == tuple(raw["verification"])
    assert r.text == raw["text"] and r.title == raw["title"]
    # Mapped fields are not duplicated in extra; the rest are.
    assert set(r.extra) == set(raw) - {"id", "title", "text", "asil", "status", "type",
                                       "safety_goal", "verification"}
    assert r.extra["inputs"] == tuple(raw["inputs"])


def test_extra_is_read_only():
    r = load_requirements().get("REQ-ACC-001")
    assert isinstance(r.extra, MappingProxyType)
    with pytest.raises(TypeError):
        r.extra["inputs"] = ()          # type: ignore[index]
    with pytest.raises(AttributeError):
        r.extra["inputs"].append("x")   # lists are frozen to tuples


def test_source_must_be_inside_root(tmp_path):
    with pytest.raises(RequirementsError, match="outside the repository root"):
        load_requirements(_write(tmp_path, ORIGINAL), root=REPO_ROOT)


def test_control_round_trip_loads(tmp_path):
    rs = load_requirements(_write(tmp_path, ORIGINAL), root=tmp_path)
    assert len(rs) == 36 and rs.source == "requirements.yaml"


# ---- deliberate breakage ----------------------------------------------------

def test_asil_too_high(tmp_path):
    # REQ-ACC-001 -> SG-06 (A)
    with pytest.raises(RequirementsError, match=r"REQ-ACC-001: asil='C' .* is 'A' \(R-024\)"):
        _load_broken(tmp_path, lambda d: _req(d, "REQ-ACC-001").update(asil="C"))


def test_asil_too_low(tmp_path):
    with pytest.raises(RequirementsError, match=r"REQ-ACC-013: asil='A' .* is 'C' \(R-024\)"):
        _load_broken(tmp_path, lambda d: _req(d, "REQ-ACC-013").update(asil="A"))


def test_asil_is_highest_not_first_goal(tmp_path):
    """[SG-06 (A), SG-01 (C)] must give C. Catches an implementation that uses only the first goal."""
    def edit(d):
        _req(d, "REQ-ACC-001").update(safety_goal=["SG-06", "SG-01"], asil="A")
    with pytest.raises(RequirementsError, match=r"REQ-ACC-001: asil='A' .* is 'C'"):
        _load_broken(tmp_path, edit)
    doc = copy.deepcopy(ORIGINAL)
    _req(doc, "REQ-ACC-001").update(safety_goal=["SG-06", "SG-01"], asil="C")
    assert load_requirements(_write(tmp_path, doc), root=tmp_path).get("REQ-ACC-001").asil == "C"


def test_no_safety_goal_means_qm(tmp_path):
    def edit(d):
        _req(d, "REQ-ACC-001").update(safety_goal=[], asil="A")
    with pytest.raises(RequirementsError, match=r"REQ-ACC-001: asil='A' .* is 'QM'"):
        _load_broken(tmp_path, edit)


def test_duplicate_id(tmp_path):
    def edit(d):
        d["requirements"].append(copy.deepcopy(_req(d, "REQ-ACC-007")))
    with pytest.raises(RequirementsError, match="REQ-ACC-007: duplicate requirement id"):
        _load_broken(tmp_path, edit)


def test_verification_unknown_value(tmp_path):
    with pytest.raises(RequirementsError, match=r"REQ-ACC-005: verification=\['inspection'\]"):
        _load_broken(tmp_path, lambda d: _req(d, "REQ-ACC-005").update(verification=["test", "inspection"]))


def test_verification_missing(tmp_path):
    with pytest.raises(RequirementsError, match=r"REQ-ACC-005: missing field\(s\) \['verification'\]"):
        _load_broken(tmp_path, lambda d: _req(d, "REQ-ACC-005").pop("verification"))


def test_verification_empty(tmp_path):
    with pytest.raises(RequirementsError, match="REQ-ACC-005: .*verification must be a non-empty tuple"):
        _load_broken(tmp_path, lambda d: _req(d, "REQ-ACC-005").update(verification=[]))


def test_verification_scalar_not_list(tmp_path):
    with pytest.raises(RequirementsError, match="REQ-ACC-005: verification must be a list"):
        _load_broken(tmp_path, lambda d: _req(d, "REQ-ACC-005").update(verification="test"))


def test_safety_goal_not_in_meta(tmp_path):
    with pytest.raises(RequirementsError, match=r"REQ-ACC-012: safety_goal \['SG-99'\] not declared"):
        _load_broken(tmp_path, lambda d: _req(d, "REQ-ACC-012").update(safety_goal=["SG-01", "SG-99"]))


def test_safety_goal_removed_from_meta(tmp_path):
    with pytest.raises(RequirementsError, match=r"REQ-ACC-001: safety_goal \['SG-06'\] not declared"):
        _load_broken(tmp_path, lambda d: d["meta"]["safety_goal_asil"].pop("SG-06"))


def test_transition_references_unknown_req(tmp_path):
    def edit(d):
        d["definitions"]["state_transitions"]["ACTIVE"][2]["req"] = ["REQ-ACC-007", "REQ-ACC-099"]
    with pytest.raises(RequirementsError, match=r"state_transitions\.ACTIVE\[2\]: references unknown requirement REQ-ACC-099"):
        _load_broken(tmp_path, edit)


def test_transition_target_requirement_deleted(tmp_path):
    """Deleting a requirement that the transition table still cites is caught."""
    def edit(d):
        d["requirements"] = [r for r in d["requirements"] if r["id"] != "REQ-ACC-015"]
    with pytest.raises(RequirementsError, match=r"state_transitions\.FAULT\[1\]: references unknown requirement REQ-ACC-015"):
        _load_broken(tmp_path, edit)


def test_all_problems_reported_together(tmp_path):
    def edit(d):
        _req(d, "REQ-ACC-001").update(asil="C")
        _req(d, "REQ-ACC-005").pop("verification")
    with pytest.raises(RequirementsError) as ei:
        _load_broken(tmp_path, edit)
    assert len(ei.value.problems) == 2
