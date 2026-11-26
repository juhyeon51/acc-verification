"""C3 요구사항 로더 출력 형식.

로더 구현(YAML을 읽어 이 객체를 만드는 코드)은 W1이 한 곳에만 만든다.
나머지 코드는 이 객체만 사용하고 YAML 필드 이름을 직접 다루지 않는다.
요구사항 YAML 형식이 바뀌면 로더만 고치면 된다.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Iterator, Mapping

ASIL_LEVELS = ("QM", "A", "B", "C", "D")
STATUSES = ("proposed", "reviewed", "accepted", "verified")
KINDS = ("safety", "functional")
# How a requirement is verified (YAML meta.verification_field). Gate ② applies only to "test".
VERIFICATIONS = ("test", "analysis", "review")


@dataclass(frozen=True, kw_only=True)
class Requirement:
    id: str                         # REQ-ACC-007 (contracts.ids.REQ_ID_RE)
    title: str
    text: str                       # 요구사항 본문. 테스트 생성 AI(W4)에 주는 내용
    asil: str                       # ASIL_LEVELS 중 하나
    status: str                     # STATUSES 중 하나
    # KINDS 중 하나 또는 None. YAML의 'type'은 v0.3에서 바뀔 수 있어(R-023) 선택 필드로 둔다.
    # 파이프라인 핵심 로직(관문 ①②, 변이 점수)은 kind에 의존하지 않는다. 분석·리포트용.
    kind: str | None = None
    safety_goals: tuple[str, ...] = ()
    # VERIFICATIONS 중 하나 이상(필수, 비어 있으면 오류). 검증 관문 ②가 "test" 포함 여부로 대상을 고르므로
    # extra가 아니라 정식 필드로 둔다. 기본값 ()은 키워드 전용 필드 순서 때문일 뿐, 그대로 두면 __post_init__이 거부한다.
    verification: tuple[str, ...] = ()
    # 위 필드 외의 원본 필드(inputs, outputs, iso15622 ...). 읽기 전용.
    # 파이프라인 핵심 로직은 extra에 의존하지 않는다. 리포트 표시용으로만 쓴다.
    extra: Mapping[str, Any] = field(default_factory=lambda: MappingProxyType({}))

    def __post_init__(self) -> None:
        if self.kind is not None and self.kind not in KINDS:
            raise ValueError(f"{self.id}: kind={self.kind!r}")
        if self.asil not in ASIL_LEVELS:
            raise ValueError(f"{self.id}: asil={self.asil!r}")
        if self.status not in STATUSES:
            raise ValueError(f"{self.id}: status={self.status!r}")
        if not isinstance(self.verification, tuple) or not self.verification:
            raise ValueError(f"{self.id}: verification must be a non-empty tuple, got {self.verification!r}")
        bad = [v for v in self.verification if v not in VERIFICATIONS]
        if bad:
            raise ValueError(f"{self.id}: verification={bad!r} (allowed: {VERIFICATIONS})")


@dataclass(frozen=True)
class RequirementSet:
    version: str                    # 요구사항 문서 버전 (예: "1.0"). 결과 기록(C4)에 남긴다
    source: str                     # 읽은 파일의 저장소 기준 상대 경로
    items: tuple[Requirement, ...]

    def __post_init__(self) -> None:
        seen = set()
        for r in self.items:
            if r.id in seen:
                raise ValueError(f"요구사항 ID 중복: {r.id}")
            seen.add(r.id)

    def __iter__(self) -> Iterator[Requirement]:
        return iter(self.items)

    def __len__(self) -> int:
        return len(self.items)

    def __contains__(self, rid: object) -> bool:
        return any(r.id == rid for r in self.items)

    def get(self, rid: str) -> Requirement:
        for r in self.items:
            if r.id == rid:
                return r
        raise KeyError(rid)

    @property
    def ids(self) -> tuple[str, ...]:
        return tuple(r.id for r in self.items)
