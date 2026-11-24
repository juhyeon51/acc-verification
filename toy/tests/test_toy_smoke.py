"""장난감 대상의 최소 동작 확인 (W0).

러너(W2)를 쓰지 않고 ctypes를 직접 호출한다. 목적은 두 가지다.
  1) 장난감 C 코드가 빌드되고 요구사항대로 움직이는지 확인
  2) thermo.target.json(대상 기술자)이 C 헤더의 구조체 배치와 일치하는지 확인
시나리오 파일(toy/scenarios/*.json) 실행은 W2 러너의 몫이다.
"""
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


def test_descriptor_matches_c_layout(lib):
    sizes = TARGET["sizeof"]
    assert ctypes.sizeof(Input) == getattr(lib, sizes["input"])()
    assert ctypes.sizeof(State) == getattr(lib, sizes["state"])()
    assert ctypes.sizeof(Output) == getattr(lib, sizes["output"])()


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
