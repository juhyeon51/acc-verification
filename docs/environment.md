# 개발/검증 환경

확인일: 2026-11-24 (WSL2, Ubuntu 24.04 noble). `make env` 로 다시 확인할 수 있다.

## 도구 버전

| 도구 | 버전 | 비고 |
|---|---|---|
| gcc | 13.3.0 (Ubuntu 13.3.0-6ubuntu2~24.04.1) | `-fcondition-coverage` 미지원 (GCC 14부터) |
| gcovr | 8.8 | `.venv` 에 설치 |
| GNU Make | 4.3 | `.NOTPARALLEL: <target>` 형태 미지원 (4.4부터) |
| Cppcheck | 2.13.0 | |
| Python | 3.12.3 | `.venv` |
| pytest | 9.2.0 | `.venv` |

## gcovr 8.8 옵션 확인 결과 (`gcovr --help`)

| 옵션 | 용도 | Makefile 사용 |
|---|---|---|
| `--txt-metric {line,branch,condition,decision}` | 텍스트 리포트 메트릭. 여러 번 지정하면 한 표에 함께 출력 | `--txt-metric line --txt-metric branch` |
| `--txt [OUTPUT]` | 텍스트 리포트 (OUTPUT 생략 시 stdout) | 사용 |
| `-s`, `--txt-summary` | lines / functions / branches (+decisions) 요약을 stdout에 출력 | 사용 (출력 마지막 줄) |
| `--html-details [OUTPUT]` | 소스별 실행 여부가 표시된 상세 HTML | `reports/coverage/index.html` |
| `--json [OUTPUT]`, `--json-pretty` | 추적성 도구용 JSON | `reports/coverage/coverage.json` |
| `--decisions` | decision 커버리지 계산 (HTML/JSON/요약) | 미사용 |
| `--fail-under-line/branch MIN` | 기준 미달 시 실패 종료 | 미사용 |

- 예전 버전의 `-b` / `--branches` 옵션은 8.8에는 없다.

## 커버리지 메트릭 동작 확인 (gcc 13.3)

- **line / branch**: 정상 동작. branch는 gcc가 `.gcno/.gcda`에 기록한 분기 실행 횟수를 사용한다.
- **condition**: 0개로 표시된다. gcc 14의 `-fcondition-coverage` 데이터가 있어야 계산된다.
- **decision**: 동작은 한다. 다만 **MC/DC가 아니다**.
  - 원리: gcovr가 소스 줄을 텍스트로 읽어 `if`/`while`/`for`/`switch`·`case` 같은 결정문을 찾는다.
    그 줄의 gcov 분기 횟수를 결정 전체의 참(`count_true`)과 거짓(`count_false`)으로 대응시킨다.
    분기 구조가 해석되지 않는 줄은 `uncheckable`로 표시하고 계산에서 뺀다.
    컴파일러가 따로 계측하는 것이 아니고 휴리스틱이다.
  - 한계 예시: `if (a > 0 && b > 0)` 에 `f(1,1)`, `f(0,1)` 만 실행하면
    decision 100% (2/2) 이지만 branch 는 75% (3/4) 이다. `b > 0`이 거짓인 경우는 한 번도 시험되지 않았다.
    개별 조건이 결과에 독립적으로 영향을 주는지는 보지 않는다.
