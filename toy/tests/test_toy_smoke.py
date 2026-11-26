"""장난감 대상의 최소 동작 확인 (W0).

러너(W2)를 쓰지 않고 ctypes를 직접 호출한다. 목적은 두 가지다.
  1) 장난감 C 코드가 빌드되고 요구사항대로 움직이는지 확인
  2) thermo.target.json(대상 기술자)이 C 헤더의 구조체 배치와 일치하는지 확인
시나리오 파일(toy/scenarios/*.json) 실행은 W2 러너의 몫이다.
"""
import copy
import ctypes
import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
TARGET = json.loads((ROOT / "toy" / "thermo.target.json").read_text(encoding="utf-8"))
LIB_PATH = ROOT / TARGET["library"]

CTYPE = {
    "double": ctypes.c_double, "float": ctypes.c_float, "bool": ctypes.c_bool,
    "int8": ctypes.c_int8, "int16": ctypes.c_int16, "int32": ctypes.c_int32, "int64": ctypes.c_int64,
    "uint8": ctypes.c_uint8, "uint16": ctypes.c_uint16, "uint32": ctypes.c_uint32, "uint64": ctypes.c_uint64,
}


def make_struct(name, fields):
    return type(name, (ctypes.Structure,), {"_fields_": [(f["name"], CTYPE[f["type"]]) for f in fields]})


Input = make_struct("Input", TARGET["structs"]["input"])
State = make_struct("State", TARGET["structs"]["state"])
Output = make_struct("Output", TARGET["structs"]["output"])
MODE = TARGET["enums"]["ThermoMode"]


@pytest.fixture(scope="module")
def lib():
    if not LIB_PATH.exists():
        # 루트 pytest가 이 폴더까지 수집하는 경우(pytest.ini에 testpaths가 없을 때)를 위한 대비
        r = subprocess.run(["make", "-s", "toy"], cwd=ROOT, capture_output=True, text=True)
        if r.returncode != 0 or not LIB_PATH.exists():
            pytest.fail(f"`make toy` 실패:\n{r.stdout}{r.stderr}")
    lib = ctypes.CDLL(str(LIB_PATH))
    lib.thermo_init.argtypes = [ctypes.POINTER(State)]
    lib.thermo_init.restype = None
    lib.thermo_step.argtypes = [ctypes.POINTER(State), ctypes.POINTER(Input), ctypes.POINTER(State)]
    lib.thermo_step.restype = Output
    for fn in TARGET["sizeof"].values():
        getattr(lib, fn).restype = ctypes.c_size_t
    return lib


class Sim:
    def __init__(self, lib):
        self.lib = lib
        self.state = State()
        lib.thermo_init(ctypes.byref(self.state))

    def step(self, **kw):
        base = dict(temp=20.0, set_point=20.0, sensor_valid=True, btn_on=False, btn_off=False)
        base.update(kw)
        nxt = State()
        out = self.lib.thermo_step(ctypes.byref(self.state), ctypes.byref(Input(**base)), ctypes.byref(nxt))
        self.state = nxt
        return out


# ---- 대상 기술자 ↔ C 헤더 일치 검사 (docs/interfaces.md A.3) ---------------
# W2 러너가 이 검사를 runner/ 모듈로 옮겨 시나리오 실행 전에 항상 수행한다.

def c_layout(lib, fn_name):
    """C의 layout 함수에서 {필드 이름: (offset, size)}를 읽는다."""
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


def layout_mismatches(lib, target):
    """기술자로 만든 ctypes 구조체와 C의 실제 배치를 비교해 불일치 목록을 돌려준다.

    크기만 비교하면 정렬 패딩 때문에 int32→int64 같은 오류를 놓친다.
    그래서 필드마다 이름 기준으로 offset과 크기를 대조한다.
    """
    problems = []
    for kind in ("input", "state", "output"):
        st = make_struct(kind, target["structs"][kind])
        py = {f["name"]: (getattr(st, f["name"]).offset, getattr(st, f["name"]).size)
              for f in target["structs"][kind]}
        c = c_layout(lib, target["layout"][kind])
        for missing in sorted(set(c) - set(py)):
            problems.append(f"{kind}.{missing}: C에는 있고 기술자에는 없음")
        for extra in sorted(set(py) - set(c)):
            problems.append(f"{kind}.{extra}: 기술자에는 있고 C에는 없음")
        for nm in sorted(set(c) & set(py)):
            if c[nm] != py[nm]:
                problems.append(f"{kind}.{nm}: C (offset, size)={c[nm]}, 기술자={py[nm]}")
        c_size = getattr(lib, target["sizeof"][kind])()
        if ctypes.sizeof(st) != c_size:
            problems.append(f"{kind}: sizeof C={c_size}, 기술자={ctypes.sizeof(st)}")
    return problems


def test_descriptor_matches_c_layout(lib):
    assert layout_mismatches(lib, TARGET) == []


def _mutate(target, kind, fn):
    t = copy.deepcopy(target)
    fn(t["structs"][kind])
    return t


def _set_type(name, typ):
    def f(fields):
        next(x for x in fields if x["name"] == name)["type"] = typ
    return f


def _swap(a, b):
    def f(fields):
        i = next(k for k, x in enumerate(fields) if x["name"] == a)
        j = next(k for k, x in enumerate(fields) if x["name"] == b)
        fields[i], fields[j] = fields[j], fields[i]
    return f


@pytest.mark.parametrize("kind, mutation", [
    ("state", _set_type("invalid_count", "int64")),   # 크기는 같음(패딩) — 망가뜨리기 3
    ("input", _swap("temp", "set_point")),            # 같은 형끼리 순서 교환 — 망가뜨리기 4
    ("state", _set_type("power", "float")),           # 크기가 바뀜
    ("output", _set_type("fault", "int32")),          # 크기는 같음(패딩)
    ("input", lambda fs: fs.pop()),                   # 필드 누락
], ids=["int32→int64", "swap-same-type", "double→float", "bool→int32", "missing-field"])
def test_layout_check_detects_broken_descriptor(lib, kind, mutation):
    """검사기 자체의 망가뜨리기 시험: 틀린 기술자는 반드시 불일치로 보고되어야 한다."""
    assert layout_mismatches(lib, _mutate(TARGET, kind, mutation)) != []


def test_size_only_check_is_blind_to_padding(lib):
    """크기 비교만으로는 못 잡는 경우가 실제로 있음을 기록해 둔다 (A.3의 근거)."""
    broken = _mutate(TARGET, "state", _set_type("invalid_count", "int64"))
    st = make_struct("state", broken["structs"]["state"])
    assert ctypes.sizeof(st) == lib.thermo_sizeof_state()


def test_init_is_off(lib):
    s = State(mode=99, power=0.5, invalid_count=7)
    lib.thermo_init(ctypes.byref(s))
    assert (s.mode, s.power, s.invalid_count) == (MODE["OFF"], 0.0, 0)


def test_step_does_not_modify_prev(lib):
    """순수 함수 성질: prev와 in은 읽기만 한다."""
    prev = State(mode=MODE["HEATING"], power=0.5, invalid_count=0)
    snapshot = bytes(prev)
    nxt = State()
    lib.thermo_step(ctypes.byref(prev), ctypes.byref(Input(15.0, 20.0, True, False, False)), ctypes.byref(nxt))
    assert bytes(prev) == snapshot


def test_on_heat_rate_limit_and_off(lib):
    sim = Sim(lib)
    assert sim.step(btn_on=True).mode == MODE["IDLE"]              # REQ-TOY-001
    out = sim.step(temp=19.4)
    assert out.mode == MODE["HEATING"]                              # REQ-TOY-003
    assert out.power == pytest.approx(0.1)                          # REQ-TOY-005
    for _ in range(20):
        out = sim.step(temp=19.4)
    assert out.power == 1.0
    out = sim.step(btn_off=True)
    assert (out.mode, out.power, out.fault) == (MODE["OFF"], 0.0, False)  # REQ-TOY-002


def test_sensor_fault_latches(lib):
    sim = Sim(lib)
    sim.step(btn_on=True)
    sim.step(sensor_valid=False)
    assert sim.step(sensor_valid=False).mode == MODE["IDLE"]
    out = sim.step(sensor_valid=False)
    assert (out.mode, out.fault, out.power) == (MODE["FAULT"], True, 0.0)  # REQ-TOY-006
    assert sim.step(btn_on=True).mode == MODE["FAULT"]                    # REQ-TOY-007
    assert sim.step(btn_off=True).mode == MODE["OFF"]                     # REQ-TOY-002
