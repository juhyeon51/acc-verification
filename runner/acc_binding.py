"""ctypes wrapper for build/libacc.so (src/acc.h).

Field order and types must match src/acc.h exactly; ctypes reads wrong values
silently on a mismatch (docs/interfaces.md C1 appendix A.3).
"""

import ctypes
import enum
import os
from pathlib import Path

_DEFAULT_LIB_PATH = Path(__file__).resolve().parent.parent / "build" / "libacc.so"
# ACC_LIB lets other builds (e.g. a trace build) load a different variant.
_LIB_PATH = Path(os.environ.get("ACC_LIB", _DEFAULT_LIB_PATH))


class AccMode(enum.IntEnum):
    OFF = 0
    STANDBY = 1
    ACTIVE_SPEED = 2
    ACTIVE_FOLLOW = 3
    FAULT = 4


class AccInput(ctypes.Structure):
    _fields_ = [
        ("v_ego", ctypes.c_double),
        ("v_set", ctypes.c_double),
        ("lead_detected", ctypes.c_bool),
        ("range_valid", ctypes.c_bool),
        ("c", ctypes.c_double),
        ("dv", ctypes.c_double),
        ("driver_brake", ctypes.c_bool),
        ("accel_override", ctypes.c_bool),
        ("btn_on", ctypes.c_bool),
        ("btn_off", ctypes.c_bool),
        ("btn_set", ctypes.c_bool),
        ("btn_cancel", ctypes.c_bool),
        ("btn_gap", ctypes.c_bool),
        ("sensor_valid", ctypes.c_bool),
        ("engine_fault", ctypes.c_bool),
        ("brake_fault", ctypes.c_bool),
    ]


class AccState(ctypes.Structure):
    _fields_ = [
        ("mode", ctypes.c_int),
        ("target_accel", ctypes.c_double),
        ("time_gap", ctypes.c_double),
        ("notice_remaining", ctypes.c_int),
    ]


class AccOutput(ctypes.Structure):
    _fields_ = [
        ("mode", ctypes.c_int),
        ("target_accel", ctypes.c_double),
        ("time_gap", ctypes.c_double),
        ("fault_indicator", ctypes.c_bool),
        ("deactivation_notice", ctypes.c_bool),
        ("vehicle_detected", ctypes.c_bool),
        ("takeover_request", ctypes.c_bool),
    ]


def _load_library() -> ctypes.CDLL:
    if not _LIB_PATH.exists():
        raise FileNotFoundError(f"{_LIB_PATH} not found; run `make build` first")
    lib = ctypes.CDLL(str(_LIB_PATH))
    lib.acc_init.argtypes = (ctypes.POINTER(AccState),)
    lib.acc_init.restype = None
    lib.acc_step.argtypes = (
        ctypes.POINTER(AccState),
        ctypes.POINTER(AccInput),
        ctypes.POINTER(AccState),
    )
    lib.acc_step.restype = AccOutput
    return lib


_lib = _load_library()


def initial_state() -> AccState:
    """Return definitions.initial_state as produced by acc_init()."""
    s = AccState()
    _lib.acc_init(ctypes.byref(s))
    return s


def step(prev: AccState, inp: AccInput) -> tuple[AccOutput, AccState]:
    """Run one cycle; returns (output, next state). prev is not modified."""
    nxt = AccState()
    out = _lib.acc_step(ctypes.byref(prev), ctypes.byref(inp), ctypes.byref(nxt))
    return out, nxt
