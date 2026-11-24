# ACC 검증 프로젝트

## 응답 규칙
- 설명은 한국어로 한다. 코드의 식별자와 주석은 영어로 쓴다.
- 변경 전에 무엇을 왜 바꾸는지 먼저 설명한다.

## 프로젝트 개요
- src/: 단순화된 ACC의 C 구현. 핵심은 순수 함수 acc_step().
- 요구사항: requirements/acc_requirements.yaml (ID: REQ-ACC-NNN)
- Python에서 ctypes로 build/libacc.so를 호출해 테스트한다.
- src/에는 검증 대상 제품 코드만 둔다. 측정 도구용 C 코드(예: gcov 제어 래퍼)는 traceability/csrc/에 둔다.

## 명령
- 빌드: make build / 커버리지: make coverage / 정적분석: make lint
- 기준 테스트: pytest tests/baseline

## C 코딩 규칙
- 전역 변수, 동적 메모리 할당 금지
- 요구사항을 구현한 함수에는 /* @implements REQ-ACC-NNN */ 태그
- 실수는 == 로 비교하지 않는다. 출력 가속도는 항상 clamp 한다.
- -Wall -Wextra 경고 0개 유지

## 절대 하지 말 것 (실험 독립성)
- gen/runs/ 의 파일을 수정하거나 생성하지 않는다. (API 실험 결과 원본)
- AI 테스트 케이스, 오라클 A/B의 기대값을 직접 작성하지 않는다.
  이것들은 반드시 gen/ 스크립트를 통해 API로만 생성한다.
- 테스트를 통과시키려고 requirements/ 를 수정하지 않는다.
- 테스트 생성 프롬프트에 src/ 코드를 포함시키지 않는다.
- .env 를 읽지 않는다.