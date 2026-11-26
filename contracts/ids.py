"""C2 태그 문법과 식별자 규칙 (docs/interfaces.md C2, C4 '식별자').

여기에는 '토큰 수준' 규칙만 둔다: 주석 하나에서 요구사항 ID를 뽑는 것까지.
주석이 어느 함수 정의에 붙는지 판정하는 배치 규칙(C2-3)은 W1 태그 파서가 구현한다.
"""
from __future__ import annotations

import re

# 요구사항 ID: REQ-<접두어>-<세 자리 숫자>. 예: REQ-ACC-007, REQ-TOY-001
REQ_ID_PATTERN = r"REQ-[A-Z][A-Z0-9]*-[0-9]{3}"
REQ_ID_RE = re.compile(rf"^{REQ_ID_PATTERN}$")

# 블록 주석 안의 태그 한 개: '@implements' 뒤에 쉼표로 구분한 ID 목록
IMPLEMENTS_RE = re.compile(
    rf"@implements[ \t]+({REQ_ID_PATTERN}(?:[ \t]*,[ \t]*{REQ_ID_PATTERN})*)"
)
_ANY_IMPLEMENTS_RE = re.compile(r"@implements\b")


def extract_implements(comment_text: str) -> list[str]:
    """블록 주석 본문에서 요구사항 ID를 등장 순서대로(중복 제거) 돌려준다.

    '@implements'가 있는데 문법에 맞는 ID 목록이 뒤따르지 않으면 ValueError.
    (오타 난 태그를 조용히 무시하면 추적성이 몰래 끊긴다.)
    """
    ids: list[str] = []
    matched_spans = []
    for m in IMPLEMENTS_RE.finditer(comment_text):
        matched_spans.append(m.start())
        for rid in m.group(1).split(","):
            rid = rid.strip()
            if rid not in ids:
                ids.append(rid)
    for m in _ANY_IMPLEMENTS_RE.finditer(comment_text):
        if m.start() not in matched_spans:
            line = comment_text[m.start():].splitlines()[0]
            raise ValueError(f"@implements 태그 문법 오류: {line.strip()!r}")
    return ids


def function_ref(path: str, name: str) -> str:
    """함수 식별자 '<저장소 기준 상대 경로>::<함수 이름>'. 예: 'toy/thermo.c::next_mode'

    static 함수는 파일마다 이름이 겹칠 수 있으므로 경로를 포함한다.
    경로 구분자는 항상 '/'.
    """
    path = path.replace("\\", "/")
    if path.startswith("./"):
        path = path[2:]
    if path.startswith("/") or "::" in path or not name.isidentifier():
        raise ValueError(f"잘못된 함수 식별자 구성: {path!r}, {name!r}")
    return f"{path}::{name}"


def parse_function_ref(ref: str) -> tuple[str, str]:
    path, sep, name = ref.rpartition("::")
    if not sep or not path or not name.isidentifier():
        raise ValueError(f"잘못된 함수 식별자: {ref!r}")
    return path, name
