"""C1 `scenario/1` runner (W2, docs/interfaces.md C1, supported subset: C1 D-1).

Runs one scenario against a target described by a `target/1` descriptor and
judges it: `pass`, `fail` (a check was false -> implementation defect candidate)
or `error` (the scenario itself cannot be judged -> test defect, C1-4).

Not supported yet (reported as `error`, never silently skipped):
`converge` (unused by requirements v1.0, decision 002 D-24) and `expr`.
"""
from __future__ import annotations

import ctypes
import json
import math
import os
from dataclasses import dataclass, field
from pathlib import Path

from contracts import SCENARIO_FORMAT, TARGET_FORMAT

ROOT = Path(__file__).resolve().parent.parent

# target name -> descriptor path (repo-relative)
TARGETS = {
    "toy_thermo": "toy/thermo.target.json",
    "acc": "runner/targets/acc.target.json",
}

DEFAULT_TOL = 1e-6  # absolute, float fields only (C1-3)
NAN_TOKEN = "NaN"   # the only way to write NaN: float *input* fields only (C1 D-1)

CTYPE = {
    "double": ctypes.c_double, "float": ctypes.c_float, "bool": ctypes.c_bool,
    "int8": ctypes.c_int8, "int16": ctypes.c_int16, "int32": ctypes.c_int32, "int64": ctypes.c_int64,
    "uint8": ctypes.c_uint8, "uint16": ctypes.c_uint16, "uint32": ctypes.c_uint32, "uint64": ctypes.c_uint64,
}
FLOAT_TYPES = {"double", "float"}

SCENARIO_KEYS = {"format", "id", "title", "target", "verifies", "origin", "meta",
                 "initial_state", "defaults", "steps"}
STEP_KEYS = {"note", "in", "pulse", "repeat", "expect", "expect_last", "expect_eventually"}
WHERES = ("expect", "expect_last", "expect_eventually")
SUPPORTED_OPS = ("eq", "ne", "lt", "le", "gt", "ge", "in")
UNSUPPORTED_OPS = ("converge",)
CHECK_KEYS = {"id", "req", "note", "out", "tol", *SUPPORTED_OPS, *UNSUPPORTED_OPS}


class ScenarioError(Exception):
    """The scenario cannot be judged (C1-4 `error`)."""


class TargetError(Exception):
    """The target descriptor does not match the C library (A.3); every scenario is `error`."""


# ---- target ----------------------------------------------------------------

def make_struct(name: str, fields: list[dict]) -> type:
    return type(name, (ctypes.Structure,), {"_fields_": [(f["name"], CTYPE[f["type"]]) for f in fields]})


def c_layout(lib, fn_name: str) -> dict[str, tuple[int, int]]:
    """Read {field name: (offset, size)} from a C layout function (A.3)."""
    fn = getattr(lib, fn_name)
    fn.argtypes = [ctypes.c_size_t, ctypes.POINTER(ctypes.c_char_p),
                   ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(ctypes.c_size_t)]
    fn.restype = ctypes.c_size_t
    name, off, size = ctypes.c_char_p(), ctypes.c_size_t(), ctypes.c_size_t()
    n = fn(0, ctypes.byref(name), ctypes.byref(off), ctypes.byref(size))
    fields = {}
    for i in range(n):
        fn(i, ctypes.byref(name), ctypes.byref(off), ctypes.byref(size))
        fields[name.value.decode()] = (off.value, size.value)
    return fields


def layout_mismatches(lib, desc: dict) -> list[str]:
    """Compare descriptor structs with the C layout field by field (name, offset, size)."""
    problems = []
    for kind in ("input", "state", "output"):
        fn = desc.get("layout", {}).get(kind)
        if not fn:
            problems.append(f"{kind}: no layout function in descriptor (A.3 requires it)")
            continue
        st = make_struct(kind, desc["structs"][kind])
        py = {f["name"]: (getattr(st, f["name"]).offset, getattr(st, f["name"]).size)
              for f in desc["structs"][kind]}
        try:
            c = c_layout(lib, fn)
        except AttributeError:
            problems.append(f"{kind}: layout function {fn!r} not exported by the library")
            continue
        for nm in sorted(set(c) - set(py)):
            problems.append(f"{kind}.{nm}: in C, missing from descriptor")
        for nm in sorted(set(py) - set(c)):
            problems.append(f"{kind}.{nm}: in descriptor, missing from C")
        for nm in sorted(set(c) & set(py)):
            if c[nm] != py[nm]:
                problems.append(f"{kind}.{nm}: C (offset, size)={c[nm]}, descriptor={py[nm]}")
        size_fn = desc.get("sizeof", {}).get(kind)
        if size_fn:
            f = getattr(lib, size_fn)
            f.restype = ctypes.c_size_t
            if f() != ctypes.sizeof(st):
                problems.append(f"{kind}: sizeof C={f()}, descriptor={ctypes.sizeof(st)}")
    return problems


class Target:
    """A loaded target: ctypes structs, init/step, enum tables. Layout is checked on load."""

    def __init__(self, desc: dict, library: str | Path | None = None):
        if desc.get("format") != TARGET_FORMAT:
            raise TargetError(f"descriptor format must be {TARGET_FORMAT!r}")
        self.desc = desc
        self.name = desc["name"]
        lib_path = Path(library or os.environ.get(f"RUNNER_LIB_{self.name.upper()}") or desc["library"])
        if not lib_path.is_absolute():
            lib_path = ROOT / lib_path
        if not lib_path.exists():
            raise TargetError(f"{lib_path} not found (build it first)")
        self.lib_path = lib_path
        self.lib = ctypes.CDLL(str(lib_path))
        problems = layout_mismatches(self.lib, desc)
        if problems:
            raise TargetError("descriptor does not match C layout: " + "; ".join(problems))
        self.Input = make_struct("Input", desc["structs"]["input"])
        self.State = make_struct("State", desc["structs"]["state"])
        self.Output = make_struct("Output", desc["structs"]["output"])
        self.fields = {k: {f["name"]: f for f in desc["structs"][k]} for k in ("input", "state", "output")}
        self.enums: dict[str, dict[str, int]] = desc.get("enums", {})
        self._init = getattr(self.lib, desc["functions"]["init"])
        self._init.argtypes = [ctypes.POINTER(self.State)]
        self._init.restype = None
        self._step = getattr(self.lib, desc["functions"]["step"])
        self._step.argtypes = [ctypes.POINTER(self.State), ctypes.POINTER(self.Input), ctypes.POINTER(self.State)]
        self._step.restype = self.Output

    def init(self):
        s = self.State()
        self._init(ctypes.byref(s))
        return s

    def step(self, prev, inp):
        nxt = self.State()
        out = self._step(ctypes.byref(prev), ctypes.byref(inp), ctypes.byref(nxt))
        return out, nxt

    def enum_name(self, enum: str, value: int) -> str:
        for k, v in self.enums[enum].items():
            if v == value:
                return k
        return f"<{enum} {value}>"


_cache: dict[tuple[str, str | None], Target] = {}


def load_target(name: str, library: str | Path | None = None) -> Target:
    key = (name, str(library) if library else None)
    if key not in _cache:
        if name not in TARGETS:
            raise ScenarioError(f"unknown target {name!r} (known: {sorted(TARGETS)})")
        desc = json.loads((ROOT / TARGETS[name]).read_text(encoding="utf-8"))
        _cache[key] = Target(desc, library)
    return _cache[key]


# ---- result ----------------------------------------------------------------

@dataclass
class Failure:
    step: int
    cycle: int
    where: str
    check: dict
    req: str | None
    actual: object
    message: str


@dataclass
class Result:
    test_id: str
    verifies: list[str]
    origin: str
    outcome: str = "pass"          # pass | fail | error (C1-4)
    cycles: int = 0
    failures: list[Failure] = field(default_factory=list)
    error: str | None = None

    def summary(self) -> str:
        if self.outcome == "error":
            return f"{self.test_id}: ERROR (scenario defect): {self.error}"
        lines = [f"{self.test_id}: {self.outcome.upper()} ({self.cycles} cycles)"]
        for f in self.failures:
            lines.append(f"  step {f.step} cycle {f.cycle} {f.where}"
                         f"{' [' + f.req + ']' if f.req else ''}: {f.message}")
        return "\n".join(lines)


# ---- scenario checks -------------------------------------------------------

def _value_for(target: Target, kind: str, name: str, value, where: str):
    """Convert a scenario value for struct field `kind.name` to a C value."""
    f = target.fields[kind].get(name)
    if f is None:
        raise ScenarioError(f"{where}: unknown {kind} field {name!r}")
    if "enum" in f:
        if not isinstance(value, str) or value not in target.enums[f["enum"]]:
            raise ScenarioError(f"{where}: {name} needs a {f['enum']} name, got {value!r}")
        return target.enums[f["enum"]][value]
    if f["type"] == "bool":
        if not isinstance(value, bool):
            raise ScenarioError(f"{where}: {name} is bool, got {value!r}")
        return value
    if value == NAN_TOKEN and kind == "input" and f["type"] in FLOAT_TYPES:
        return math.nan
    if isinstance(value, float) and not math.isfinite(value):
        raise ScenarioError(f"{where}: {name}: non-finite number {value!r} "
                            f"(write NaN as the string {NAN_TOKEN!r}, float inputs only; no infinity)")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ScenarioError(f"{where}: {name} is {f['type']}, got {value!r}")
    if f["type"] not in FLOAT_TYPES and not float(value).is_integer():
        raise ScenarioError(f"{where}: {name} is {f['type']}, got non-integer {value!r}")
    return value if f["type"] in FLOAT_TYPES else int(value)


def _finite(x) -> bool:
    return not isinstance(x, bool) and isinstance(x, (int, float)) and math.isfinite(x)


def _validate_check(target: Target, chk, where: str) -> None:
    if not isinstance(chk, dict):
        raise ScenarioError(f"{where}: check must be an object")
    if "expr" in chk:
        raise ScenarioError(f"{where}: 'expr' checks are not supported by this runner (C1 D-1)")
    unknown = set(chk) - CHECK_KEYS
    if unknown:
        raise ScenarioError(f"{where}: unknown check key(s) {sorted(unknown)}")
    ops = [k for k in (*SUPPORTED_OPS, *UNSUPPORTED_OPS) if k in chk]
    if len(ops) != 1:
        raise ScenarioError(f"{where}: exactly one operator required, got {ops or 'none'}")
    op = ops[0]
    if op in UNSUPPORTED_OPS:
        raise ScenarioError(f"{where}: {op!r} is not supported by this runner (C1 D-1)")
    name = chk.get("out")
    f = target.fields["output"].get(name) if isinstance(name, str) else None
    if f is None:
        raise ScenarioError(f"{where}: unknown output field {name!r}")
    v = chk[op]
    is_num = f["type"] not in ("bool",) and "enum" not in f
    if op in ("eq", "ne"):
        _value_for(target, "output", name, v, where)
    elif not is_num:
        raise ScenarioError(f"{where}: {op!r} needs a numeric output, {name} is not")
    elif op == "in":
        if (not isinstance(v, list) or len(v) != 2 or not all(_finite(x) for x in v) or v[0] > v[1]):
            raise ScenarioError(f"{where}: 'in' needs [lo, hi] with finite lo <= hi, got {v!r}")
    elif not _finite(v):
        raise ScenarioError(f"{where}: {op!r} needs a finite number, got {v!r}")
    if "tol" in chk:
        t = chk["tol"]
        if not is_num or not _finite(t) or t < 0:
            raise ScenarioError(f"{where}: 'tol' must be a number >= 0 on a numeric output")


def _judge(target: Target, chk: dict, out) -> tuple[bool, object, str]:
    """Return (ok, actual, message). Tolerance only ever makes a check more lenient."""
    name = chk["out"]
    f = target.fields["output"][name]
    raw = getattr(out, name)
    op = next(k for k in SUPPORTED_OPS if k in chk)
    v = chk[op]
    if "enum" in f:
        actual = target.enum_name(f["enum"], raw)
        ok = (actual == v) if op == "eq" else (actual != v)
        return ok, actual, f"{name} = {actual}, expected {op} {v}"
    if f["type"] == "bool":
        ok = (raw == v) if op == "eq" else (raw != v)
        return ok, raw, f"{name} = {raw}, expected {op} {v}"
    tol = chk.get("tol", DEFAULT_TOL if f["type"] in FLOAT_TYPES else 0)
    x = raw
    if isinstance(x, float) and math.isnan(x):
        return False, "NaN", f"{name} = NaN, expected {op} {v}"
    ok = {
        "eq": lambda: abs(x - v) <= tol,
        "ne": lambda: x != v,                      # no tolerance: only exact equality fails
        "lt": lambda: x < v + tol,
        "le": lambda: x <= v + tol,
        "gt": lambda: x > v - tol,
        "ge": lambda: x >= v - tol,
        "in": lambda: v[0] - tol <= x <= v[1] + tol,
    }[op]()
    return ok, x, f"{name} = {x!r}, expected {op} {v} (tol {tol:g})"


def _validate(target: Target, scn: dict) -> None:
    """Semantic validation before the first cycle; any problem is a scenario `error`."""
    if not isinstance(scn, dict) or scn.get("format") != SCENARIO_FORMAT:
        raise ScenarioError(f"format must be {SCENARIO_FORMAT!r}")
    unknown = set(scn) - SCENARIO_KEYS
    if unknown:
        raise ScenarioError(f"unknown top-level key(s) {sorted(unknown)}")
    if scn.get("origin") == "ai" and scn.get("initial_state"):
        raise ScenarioError("initial_state is not allowed in an AI scenario (C1-6)")
    for k, v in (scn.get("initial_state") or {}).items():
        _value_for(target, "state", k, v, "initial_state")
    for k, v in (scn.get("defaults") or {}).items():
        _value_for(target, "input", k, v, "defaults")
    steps = scn.get("steps")
    if not isinstance(steps, list) or not steps:
        raise ScenarioError("steps must be a non-empty list")
    for i, st in enumerate(steps):
        if not isinstance(st, dict):
            raise ScenarioError(f"step {i}: must be an object")
        unknown = set(st) - STEP_KEYS
        if unknown:
            raise ScenarioError(f"step {i}: unknown key(s) {sorted(unknown)}")
        rep = st.get("repeat", 1)
        if isinstance(rep, bool) or not isinstance(rep, int) or rep < 1:
            raise ScenarioError(f"step {i}: repeat must be an integer >= 1, got {rep!r}")
        for key in ("in", "pulse"):
            for k, v in (st.get(key) or {}).items():
                _value_for(target, "input", k, v, f"step {i} {key}")
        for w in WHERES:
            for j, chk in enumerate(st.get(w) or []):
                _validate_check(target, chk, f"step {i} {w}[{j}]")
    first = {**(scn.get("defaults") or {}), **(steps[0].get("in") or {})}
    missing = [n for n in target.fields["input"] if n not in first]
    if missing:
        raise ScenarioError(f"inputs unset before the first cycle: {missing} (C1-2)")


def run_scenario(scn: dict, library: str | Path | None = None) -> Result:
    res = Result(test_id=str(scn.get("id", "?")) if isinstance(scn, dict) else "?",
                 verifies=list(scn.get("verifies", [])) if isinstance(scn, dict) else [],
                 origin=scn.get("origin", "?") if isinstance(scn, dict) else "?")
    try:
        target = load_target(scn.get("target") if isinstance(scn, dict) else None, library)
        _validate(target, scn)
    except (ScenarioError, TargetError) as e:
        res.outcome, res.error = "error", str(e)
        return res

    state = target.init()
    for k, v in (scn.get("initial_state") or {}).items():
        setattr(state, k, _value_for(target, "state", k, v, "initial_state"))
    held = {k: _value_for(target, "input", k, v, "defaults") for k, v in (scn.get("defaults") or {}).items()}
    cycle = 0
    for i, st in enumerate(scn["steps"]):
        held.update({k: _value_for(target, "input", k, v, "in") for k, v in (st.get("in") or {}).items()})
        pulse = {k: _value_for(target, "input", k, v, "pulse") for k, v in (st.get("pulse") or {}).items()}
        rep = st.get("repeat", 1)
        seen = [False] * len(st.get("expect_eventually") or [])
        for r in range(rep):
            inp = target.Input(**{**held, **(pulse if r == 0 else {})})
            out, state = target.step(state, inp)
            checks = [("expect", c) for c in st.get("expect") or []]
            if r == rep - 1:
                checks += [("expect_last", c) for c in st.get("expect_last") or []]
            for where, chk in checks:
                ok, actual, msg = _judge(target, chk, out)
                if not ok:
                    res.failures.append(Failure(i, cycle, where, chk, chk.get("req"), actual, msg))
            for j, chk in enumerate(st.get("expect_eventually") or []):
                if not seen[j] and _judge(target, chk, out)[0]:
                    seen[j] = True
            cycle += 1
        for j, chk in enumerate(st.get("expect_eventually") or []):
            if not seen[j]:
                _, actual, msg = _judge(target, chk, out)
                res.failures.append(Failure(i, cycle - 1, "expect_eventually", chk, chk.get("req"), actual,
                                            f"never true in {rep} cycle(s); last: {msg}"))
    res.cycles = cycle
    res.outcome = "fail" if res.failures else "pass"
    return res


def _reject_constant(name: str):
    raise ScenarioError(f"non-standard JSON constant {name} (write NaN as the string {NAN_TOKEN!r})")


def loads_strict(text: str):
    """Standard JSON only: bare NaN / Infinity / -Infinity are rejected."""
    return json.loads(text, parse_constant=_reject_constant)


def load_scenario(path: str | Path) -> dict:
    path = Path(path)
    scn = loads_strict(path.read_text(encoding="utf-8"))
    if isinstance(scn, dict) and scn.get("id") and path.stem != scn["id"]:
        raise ScenarioError(f"{path.name}: file name must be <id>.json ({scn['id']}.json)")
    return scn
