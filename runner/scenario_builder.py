"""Scenario authoring helper: assembles C1 `scenario/1` inputs (docs/interfaces.md C1).

Input assembly only. This module never computes expected values and knows nothing
about how a target behaves; `expect*` lists are copied verbatim from the caller.

What it does:
  - fills default inputs: every bool input named `btn_*` -> false, plus the
    "healthy sensor" inputs listed in NORMAL_INPUTS for the target
  - `press(btn)`: a button that is true for exactly one cycle (C1 `pulse`)
  - `hold(n)`: the same (sticky) inputs for n cycles (C1 `repeat`)
  - `save(dir)`: writes `<id>.json`

NaN inputs: pass float("nan") (or the string "NaN") for a float input; it is written
as the string "NaN" (C1 D-1). Infinity, NaN in non-float inputs, and NaN anywhere
else (initial_state, expectations) raise ScenarioBuildError.

Inputs with no obvious "normal" value (numbers, pedals, lead vehicle flags) are
NOT filled. If any input is still unset before the first cycle, `to_dict()` and
`save()` raise ScenarioBuildError (C1-2: missing inputs are errors, never 0/false).

Example (toy target only):

    from runner.scenario_builder import ScenarioBuilder
    b = ScenarioBuilder("toy/thermo.target.json", id="TC-TOY-0100",
                        title="ON press", verifies=["REQ-TOY-001"],
                        defaults={"temp": 20.0, "set_point": 20.0})
    b.hold(3, expect=[{"out": "mode", "eq": "OFF"}])
    b.press("btn_on", expect=[{"out": "mode", "eq": "IDLE", "req": "REQ-TOY-001"}])
    b.hold(5, in_={"temp": 19.4}, note="sticky until changed")
    b.save("toy/scenarios")          # -> toy/scenarios/TC-TOY-0100.json
"""
from __future__ import annotations

import copy
import json
import math
from pathlib import Path

from contracts import REQ_ID_RE, SCENARIO_FORMAT

ROOT = Path(__file__).resolve().parent.parent

# "Healthy sensor" input values per target name (input meaning only, not behaviour).
NORMAL_INPUTS: dict[str, dict[str, bool]] = {
    "toy_thermo": {"sensor_valid": True},
    "acc": {"sensor_valid": True, "engine_fault": False, "brake_fault": False},
}


NAN_TOKEN = "NaN"


class ScenarioBuildError(ValueError):
    """The scenario being assembled is incomplete or names unknown inputs."""


def _load_target(target: str | Path | dict) -> dict:
    if isinstance(target, dict):
        return target
    path = Path(target)
    if not path.is_absolute():
        path = ROOT / path
    return json.loads(path.read_text(encoding="utf-8"))


class ScenarioBuilder:
    def __init__(self, target, *, id: str, title: str, verifies: list[str],
                 origin: str = "human", defaults: dict | None = None,
                 initial_state: dict | None = None, meta: dict | None = None):
        desc = _load_target(target)
        self.target_name: str = desc["name"]
        self._fields = {f["name"]: f["type"] for f in desc["structs"]["input"]}
        self._order = [f["name"] for f in desc["structs"]["input"]]

        bad = [r for r in verifies if not REQ_ID_RE.match(r)]
        if not verifies or bad:
            raise ScenarioBuildError(f"verifies needs valid requirement IDs, got {verifies!r}")
        if origin not in ("human", "ai"):
            raise ScenarioBuildError(f"origin must be 'human' or 'ai', got {origin!r}")
        if origin == "ai" and initial_state:
            raise ScenarioBuildError("initial_state is not allowed for origin 'ai' (C1-6)")

        base = {n: False for n, t in self._fields.items() if t == "bool" and n.startswith("btn_")}
        base.update({k: v for k, v in NORMAL_INPUTS.get(self.target_name, {}).items()
                     if k in self._fields})
        base.update(self._checked(defaults or {}, "defaults"))

        self.id, self.title, self.verifies, self.origin = id, title, list(verifies), origin
        self.defaults = base
        self.initial_state = dict(initial_state or {})
        self.meta = dict(meta or {})
        self.steps: list[dict] = []

    # -- input assembly ---------------------------------------------------------
    def _checked(self, values: dict, where: str) -> dict:
        unknown = sorted(set(values) - set(self._fields))
        if unknown:
            raise ScenarioBuildError(
                f"{where}: unknown input field(s) {unknown} for target {self.target_name!r}")
        out = {}
        for k, v in values.items():
            is_float_field = self._fields[k] in ("double", "float")
            if isinstance(v, float) and math.isnan(v) or v == NAN_TOKEN:
                if not is_float_field:
                    raise ScenarioBuildError(f"{where}: NaN is only allowed for float inputs, not {k}")
                v = NAN_TOKEN
            elif isinstance(v, float) and math.isinf(v):
                raise ScenarioBuildError(f"{where}: {k}: infinity is not allowed in C1")
            out[k] = v
        return out

    def step(self, *, in_: dict | None = None, pulse: dict | None = None, repeat: int = 1,
             note: str | None = None, expect: list | None = None,
             expect_last: list | None = None, expect_eventually: list | None = None) -> "ScenarioBuilder":
        """Append one C1 step. `in_` is sticky; `pulse` applies to the first cycle only."""
        if not isinstance(repeat, int) or isinstance(repeat, bool) or repeat < 1:
            raise ScenarioBuildError(f"repeat must be an integer >= 1, got {repeat!r}")
        s: dict = {}
        if note:
            s["note"] = note
        if in_:
            s["in"] = self._checked(in_, f"step {len(self.steps)} in")
        if pulse:
            s["pulse"] = self._checked(pulse, f"step {len(self.steps)} pulse")
        if repeat != 1:
            s["repeat"] = repeat
        for key, val in (("expect", expect), ("expect_last", expect_last),
                         ("expect_eventually", expect_eventually)):
            if val:
                s[key] = copy.deepcopy(val)  # copied verbatim, never computed
        self.steps.append(s)
        return self

    def press(self, *buttons: str, **kw) -> "ScenarioBuilder":
        """Buttons true for exactly one cycle (pulse), then back to the held value."""
        if not buttons:
            raise ScenarioBuildError("press() needs at least one button name")
        if "pulse" in kw or kw.get("repeat", 1) != 1:
            raise ScenarioBuildError("press() is a single-cycle step; use step() for pulse+repeat")
        return self.step(pulse={b: True for b in buttons}, **kw)

    def hold(self, n: int, **kw) -> "ScenarioBuilder":
        """Run the same (sticky) inputs for n cycles; `in_` may change them first."""
        return self.step(repeat=n, **kw)

    # -- output -----------------------------------------------------------------
    def to_dict(self) -> dict:
        if not self.steps:
            raise ScenarioBuildError("scenario has no steps")
        first = {**self.defaults, **self.steps[0].get("in", {})}
        missing = [n for n in self._order if n not in first]
        if missing:
            raise ScenarioBuildError(
                f"inputs unset before the first cycle (set them in defaults or the first step's in_): {missing}")
        d: dict = {"format": SCENARIO_FORMAT, "id": self.id, "title": self.title,
                   "target": self.target_name, "verifies": list(self.verifies),
                   "origin": self.origin}
        if self.meta:
            d["meta"] = copy.deepcopy(self.meta)
        if self.initial_state:
            d["initial_state"] = dict(self.initial_state)
        d["defaults"] = {n: self.defaults[n] for n in self._order if n in self.defaults}
        d["steps"] = copy.deepcopy(self.steps)
        return d

    def save(self, directory: str | Path) -> Path:
        """Write `<directory>/<id>.json` and return its path. Refuses to overwrite."""
        d = self.to_dict()
        directory = Path(directory)
        if not directory.is_absolute():
            directory = ROOT / directory
        path = directory / f"{self.id}.json"
        if path.exists():
            raise ScenarioBuildError(f"{path} already exists; pick a new id or delete it first")
        directory.mkdir(parents=True, exist_ok=True)
        try:
            text = json.dumps(d, ensure_ascii=False, indent=2, allow_nan=False)
        except ValueError as e:  # NaN/inf left in initial_state or expectations
            raise ScenarioBuildError(f"{self.id}: {e}; NaN is allowed only in float inputs") from e
        path.write_text(text + "\n", encoding="utf-8")
        return path
