"""Requirement loader (contract C3, docs/interfaces.md).

The single place that knows the YAML field names of requirements/requirements.yaml.
Everything else uses contracts.Requirement / contracts.RequirementSet only.

Checks performed on load (any failure raises RequirementsError listing every problem):
  - meta.version is a string, meta.safety_goal_asil maps SG ids to ASIL levels
  - every requirement has the mandatory fields and a well-formed, unique REQ id
  - verification is a non-empty list of known values (contracts.VERIFICATIONS)
  - every safety_goal is declared in meta.safety_goal_asil
  - asil == highest ASIL of the linked safety goals, QM if none (R-024)
  - every req referenced by definitions.state_transitions exists
"""
from __future__ import annotations

from pathlib import Path
from types import MappingProxyType
from typing import Any

import yaml

from contracts import ASIL_LEVELS, REQ_ID_RE, Requirement, RequirementSet

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PATH = REPO_ROOT / "requirements" / "requirements.yaml"

# YAML field name -> Requirement field name. Fields not listed here go to `extra`.
_FIELD_MAP = {
    "id": "id",
    "title": "title",
    "text": "text",
    "asil": "asil",
    "status": "status",
    "type": "kind",
    "safety_goal": "safety_goals",
    "verification": "verification",
}
_REQUIRED = ("id", "title", "text", "asil", "status", "verification")


class RequirementsError(ValueError):
    """The requirements file is malformed or internally inconsistent."""

    def __init__(self, source: str, problems: list[str]) -> None:
        self.source = source
        self.problems = list(problems)
        super().__init__(f"{source}: {len(problems)} problem(s)\n" + "\n".join(f"  - {p}" for p in problems))


def _freeze(value: Any) -> Any:
    """Recursively make YAML data read-only (dict -> MappingProxyType, list -> tuple)."""
    if isinstance(value, dict):
        return MappingProxyType({k: _freeze(v) for k, v in value.items()})
    if isinstance(value, list):
        return tuple(_freeze(v) for v in value)
    return value


def _str_list(value: Any) -> tuple[str, ...] | None:
    """YAML list of strings -> tuple; anything else -> None (caller reports it)."""
    if isinstance(value, list) and all(isinstance(v, str) for v in value):
        return tuple(value)
    return None


def _relative_source(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        raise RequirementsError(str(path), [f"file is outside the repository root {root}"]) from None


def _load_safety_goal_asil(meta: dict, problems: list[str]) -> dict[str, str]:
    sga = meta.get("safety_goal_asil")
    if not isinstance(sga, dict) or not sga:
        problems.append("meta.safety_goal_asil missing or empty (needed for the R-024 ASIL check)")
        return {}
    result = {}
    for sg, asil in sga.items():
        if asil not in ASIL_LEVELS:
            problems.append(f"meta.safety_goal_asil.{sg}: unknown ASIL {asil!r}")
        else:
            result[str(sg)] = asil
    return result


def _build_requirement(raw: Any, index: int, sg_asil: dict[str, str],
                       problems: list[str]) -> Requirement | None:
    if not isinstance(raw, dict):
        problems.append(f"requirements[{index}]: not a mapping")
        return None
    rid = raw.get("id", f"requirements[{index}]")
    where = str(rid)

    missing = [k for k in _REQUIRED if k not in raw]
    if missing:
        problems.append(f"{where}: missing field(s) {missing}")
        return None
    if not isinstance(rid, str) or not REQ_ID_RE.match(rid):
        problems.append(f"{where}: malformed requirement id")
        return None

    verification = _str_list(raw["verification"])
    if verification is None:
        problems.append(f"{where}: verification must be a list of strings, got {raw['verification']!r}")
        return None
    safety_goals = _str_list(raw.get("safety_goal", []))
    if safety_goals is None:
        problems.append(f"{where}: safety_goal must be a list of strings, got {raw.get('safety_goal')!r}")
        return None

    # R-024: asil is inherited from the linked safety goals (highest wins, QM if none).
    unknown = [sg for sg in safety_goals if sg not in sg_asil]
    if unknown:
        problems.append(f"{where}: safety_goal {unknown} not declared in meta.safety_goal_asil")
    else:
        expected = max((sg_asil[sg] for sg in safety_goals), key=ASIL_LEVELS.index, default="QM")
        if raw["asil"] != expected:
            problems.append(f"{where}: asil={raw['asil']!r} but highest ASIL of {list(safety_goals)} "
                            f"is {expected!r} (R-024)")

    kwargs: dict[str, Any] = {
        "id": rid,
        "title": raw["title"],
        "text": raw["text"],
        "asil": raw["asil"],
        "status": raw["status"],
        "kind": raw.get("type"),
        "safety_goals": safety_goals,
        "verification": verification,
        "extra": _freeze({k: v for k, v in raw.items() if k not in _FIELD_MAP}),
    }
    try:
        return Requirement(**kwargs)
    except (TypeError, ValueError) as exc:
        problems.append(f"{where}: {exc}")
        return None


def _check_state_transitions(doc: dict, known: set[str], problems: list[str]) -> None:
    definitions = doc.get("definitions") or {}
    table = definitions.get("state_transitions") if isinstance(definitions, dict) else None
    if table is None:
        return
    if not isinstance(table, dict):
        problems.append("definitions.state_transitions: not a mapping")
        return
    for mode, rows in table.items():
        if not isinstance(rows, list):      # e.g. the informative 'note' entry
            continue
        for i, row in enumerate(rows):
            where = f"definitions.state_transitions.{mode}[{i}]"
            reqs = _str_list(row.get("req")) if isinstance(row, dict) else None
            if not reqs:
                problems.append(f"{where}: req must be a non-empty list of requirement ids")
                continue
            for rid in reqs:
                if rid not in known:
                    problems.append(f"{where}: references unknown requirement {rid}")


def load_requirements(path: str | Path = DEFAULT_PATH, *, root: str | Path = REPO_ROOT) -> RequirementSet:
    """Read a requirements YAML file and return a validated RequirementSet.

    `root` is the directory `RequirementSet.source` is made relative to (the repository root by default).
    """
    path = Path(path)
    root = Path(root)
    source = _relative_source(path, root)

    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise RequirementsError(source, [f"cannot read YAML: {exc}"]) from exc
    if not isinstance(doc, dict):
        raise RequirementsError(source, ["top level is not a mapping"])

    problems: list[str] = []
    meta = doc.get("meta")
    if not isinstance(meta, dict):
        raise RequirementsError(source, ["meta section missing"])
    version = meta.get("version")
    if not isinstance(version, str) or not version:
        problems.append(f"meta.version must be a non-empty string, got {version!r}")
    sg_asil = _load_safety_goal_asil(meta, problems)

    raw_items = doc.get("requirements")
    if not isinstance(raw_items, list) or not raw_items:
        raise RequirementsError(source, problems + ["requirements section missing or empty"])

    items = [r for i, raw in enumerate(raw_items)
             if (r := _build_requirement(raw, i, sg_asil, problems)) is not None]

    seen: set[str] = set()
    for raw in raw_items:
        rid = raw.get("id") if isinstance(raw, dict) else None
        if isinstance(rid, str):
            if rid in seen:
                problems.append(f"{rid}: duplicate requirement id")
            seen.add(rid)

    _check_state_transitions(doc, seen, problems)

    if problems:
        raise RequirementsError(source, problems)
    # RequirementSet re-checks id uniqueness; reaching here means it already holds.
    return RequirementSet(version=version, source=source, items=tuple(items))
