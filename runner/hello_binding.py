"""ctypes wrapper for build/libhello.so."""

import ctypes
import os
from pathlib import Path

_DEFAULT_LIB_PATH = Path(__file__).resolve().parent.parent / "build" / "libhello.so"
# HELLO_LIB lets the per-test coverage spike load the build-trace/ variant.
_LIB_PATH = Path(os.environ.get("HELLO_LIB", _DEFAULT_LIB_PATH))


def _load_library() -> ctypes.CDLL:
    if not _LIB_PATH.exists():
        raise FileNotFoundError(f"{_LIB_PATH} not found; run `make build` first")
    lib = ctypes.CDLL(str(_LIB_PATH))
    lib.clamp_int.argtypes = (ctypes.c_int, ctypes.c_int, ctypes.c_int)
    lib.clamp_int.restype = ctypes.c_int
    return lib


_lib = _load_library()


def clamp_int(value: int, lo: int, hi: int) -> int:
    """Return value limited to [lo, hi] using the C implementation."""
    return _lib.clamp_int(value, lo, hi)
