"""인터페이스 계약 (W0) — docs/interfaces.md를 코드로 옮긴 최소 모듈.

여러 작업(W1~W6)이 공유하는 상수와 자료형만 둔다. 동작(파서, 로더, 러너)은 각 작업 모듈이 구현한다.
이 패키지를 바꾸는 것은 계약을 바꾸는 것이다: docs/interfaces.md와 FORMAT 버전을 함께 고친다.
"""
from pathlib import Path

SCENARIO_FORMAT = "scenario/1"
TARGET_FORMAT = "target/1"
RESULT_FORMAT = "result/1"

SCHEMA_DIR = Path(__file__).resolve().parent / "schemas"

from .ids import (  # noqa: E402
    REQ_ID_PATTERN,
    REQ_ID_RE,
    IMPLEMENTS_RE,
    function_ref,
    parse_function_ref,
    extract_implements,
)
from .requirement import (  # noqa: E402
    ASIL_LEVELS, STATUSES, KINDS, VERIFICATIONS, Requirement, RequirementSet,
)

__all__ = [
    "SCENARIO_FORMAT", "TARGET_FORMAT", "RESULT_FORMAT", "SCHEMA_DIR",
    "REQ_ID_PATTERN", "REQ_ID_RE", "IMPLEMENTS_RE",
    "function_ref", "parse_function_ref", "extract_implements",
    "ASIL_LEVELS", "STATUSES", "KINDS", "VERIFICATIONS",
    "Requirement", "RequirementSet",
]
