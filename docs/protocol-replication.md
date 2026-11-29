# 반복 생성 실험 프로토콜 (U22, 2026-11-30 봉인)

## 1. 목적

파일럿(태그 `protocol-pilot`)은 AI 테스트를 1회만 생성했다. 봉인 후 탐색(U2·U3)에서 AI의 일부 우위가 시나리오 하나에만 의존한다는 것이 드러났다. 같은 조건으로 AI 테스트를 3회 더 생성해, 파일럿에서 얻은 결론이 반복해도 유지되는지 확인한다.

- 파일럿 결과, 포스터 숫자, `docs/protocol.md`는 바꾸지 않는다. 이 실험의 결과는 따로 보고한다.
- 가설은 파일럿 1회(R0)에서 나왔으므로, 반복 유지 판정은 새로 생성한 3회(R1~R3)로만 한다. R0는 나란히 보여 주기만 한다.

## 2. 고정 조건 (파일럿과 같음)

| 항목 | 값 |
|---|---|
| 요구사항 | `requirements/requirements.yaml` (태그 req-v1.0), sha256 `d7e7952ddfab9bdd638b6386edd8dfae53696aa5d91c0d89d5e90fc7879068e0` |
| 대상 요구사항 | REQ-ACC-004, 005, 007, 010, 011, 013, 016, 023, 025, 027, 031, 034 (12개) |
| 구현 | `src/` — 파일럿 봉인 이후 변경 없음 확인(`git diff protocol-pilot..protocol-replication -- src` 비어 있음) |
| 기준 테스트 | `tests/baseline/acc/scenarios/` 38개 — 변경 없음 확인. 기준 점수는 파일럿 값(`results/summary.csv`)으로 고정 |
| AI 생성 스크립트 | `gen/generate_tests.py`, sha256 `dba4fe592336e8a5327b100eb27097f0449ca252af810f30c6fb1a2f060de3f5` |
| 생성 입력 | requirements.yaml 원문 + 대상 ID + `gen/prompts/system.md`, `gen/prompts/user_template.md`, `gen/prompts/c1_for_generation.md` (sha256 `4a5eba13b79fc30af06d9e95a9c37698a8a27fd5f5b33e3648d99112104bb85d`, `e0407da9a68b4b011d5824f1dc67e2730832e7aab58a5af4cecb4b7cb84a8c62`, `79120c3b297ce1a008256d7b6a1c221868f97cec62f8e1f1f1b42003b5aac9b3`). 코드·기준 테스트·이전 생성 결과는 주지 않는다 |
| 모델 | `claude-sonnet-5-5`, effort `high`, 온도 지정 없음(파일럿과 같음) |
| 생성 수 | 요구사항당 5개, 회차당 60개 |
| 관문 | `traceability/gates.py`, sha256 `96f614c19fd74617c9f0bf904f16a270f5b1515ffb89a9efb804378fc0d377b5`. REQS = 대상 12개. `--out results/replication/run-K/`, `--work build-replication/run-K/`, `--jobs 16` |
| 기대값 판정 모델 | `results/explore/sample_check_model/ref_model.py`의 `step`(무수정) + `tools/explore/u8/judge_ext.py` |
| 봉인 시점 커밋 | 태그 `protocol-replication`이 가리키는 커밋(이 문서를 처음 담은 커밋). 봉인 직전 코드 상태: `41c97fe` |

파일럿 봉인 이후의 변경(실험 조건에 영향 없음):
- `tests/baseline/acc/test_acc_baseline.py` 추가(f87f6d9): 시나리오를 pytest로 실행하는 연결 파일. 기대값·입력 없음, 관문은 쓰지 않음, protocol.md 7절에 기록. `tests/baseline/acc/scenarios/`는 변경 없음.
- `runner/trace_scenario.py` 추가(ff69015): 궤적 출력 도구. `runner/scenario_runner.py`는 변경 없음.
- `gen/protocol.json`: 7e64c98에서 대상 ID를 채움(protocol.md 7절). 현재 sha256 `6d13e6ff93739e5a0cc9fef4a6278f18ecfb8059b3410f9b450b8b5e7d57fdc8`이 파일럿 run.json의 기록과 같다.
- 생성 스크립트 해시는 파일럿 run.json에 기록되지 않았으나, 파일럿 실행 커밋 7e64c98 이후 변경이 없다.

## 3. 반복 방법

- 추가 생성 3회(R1, R2, R3)를 순차로 한다. 결과는 `gen/runs/<새 실행 ID>/`에 둔다. 파일럿 실행(R0 = `20261126T152900Z-856565`)은 건드리지 않는다.
- 생성 결과를 보고 다시 생성하지 않는다. API 오류로 생성 자체가 끝나지 않은 경우에만 같은 회차를 다시 시도하고 기록한다.
- 형식 오류 시나리오는 버리지 않고 E3로 센다.
- 회차마다 관문 ①②를 실행한다. 출력은 `results/replication/run-K/`이고 `results/` 바로 아래 파일은 덮어쓰지 않는다.
- 회차마다 git HEAD, 작업 트리 상태, jobs, 생성 시각, 토큰 사용량을 기록한다.
- 생성 명령에는 `--csv results/replication/run-K/generation.csv`를 주어 `results/generation/`에는 파일럿 기록만 남긴다.
- 관문 명령에는 반드시 `--out results/replication/run-K/`와 `--work build-replication/run-K/`를 준다(`--out` 기본값은 `results`라 빠뜨리면 파일럿 결과를 덮어쓴다).
- 생성 전 작업 트리는 깨끗해야 한다(run.json의 dirty가 false). 회차마다 생성 직후 확인한다.
- 일부 요구사항만 API 오류가 나도 그 회차 전체를 새 실행 ID로 다시 생성한다. 실패한 실행 폴더는 지우지 않고 커밋해 보존하고 8절에 기록한다. 같은 회차의 재시도는 2번까지 하고, 그래도 끝나지 않으면 멈추고 기록한다.
- API 키가 없어 생성이 시작되지 않은 경우(gen/runs/에 폴더가 생기지 않음)는 회차로 세지 않는다.
- 회차마다 생성 결과와 관문 결과를 커밋한 뒤 다음 회차를 생성한다(dirty false 유지). 생성 입력은 고정되어 있어 앞 회차 결과가 다음 생성에 들어가지 않는다.
- 회차마다 다음을 확인하고, 다르면 멈추고 8절에 기록한다: 응답 12개의 model 값이 claude-sonnet-5-5인지, 관문 결과의 결함 주입 목록(id·함수·줄·열·원본·치환·status)이 results/mutants.csv와 같은지, summary.csv의 기준 테스트 열이 results/summary.csv와 같은지.
- 회차마다 실행 환경(gcc·Python 버전), 관문의 jobs와 git HEAD를 results/replication/run-K/round.json에 기록한다.

## 4. 가설 (파일럿 봉인 후 탐색에서 나온 것)

- H1: 004·007·016·027·031에서 AI 변이 점수가 기준보다 높다(U3: 같은 수로도 AI가 거의 항상 높음).
- H2: 005·025에서 기준 점수가 AI보다 높다. 즉 M0044(005)와 M0146(025)을 AI가 놓친다(U3·U18).
- H3: AI 테스트의 주 사건 전 mode 검사 비율이 기준(0%)보다 높다(U4: AI 78%).
- H4: 파일럿에서 AI 시나리오 하나만 잡은 결함 주입 8개(M0089, M0113·0114·0115·0117, M0151·0155·0158)는 반복 회차에서 검출되지 않는 회차가 있다(U2·U3).
- H5: AI 테스트의 기대값 오류(구현 실패 + 기준 모델 오답)는 회차당 60개 중 0~2개 수준이다(파일럿 1개, U8).

## 5. 지표 (회차마다 R0~R3)

- M1 요구사항별 AI 변이 점수(전체 AI 테스트 기준, 관문 ② 정의 그대로)
- M2 요구사항별 AI > 기준 / AI = 기준 / AI < 기준 (기준은 파일럿 값 고정)
- M3 기준 ∪ AI로 결함 주입을 전부 잡은 요구사항 수(/11, 023 제외)
- M4 파일럿에서 AI만 잡은 결함 주입 18개 각각의 검출 여부
- M5 M0044·M0146의 검출 여부
- M6 AI 테스트 오류: 형식 오류(E3) 수, 원본 구현에서 실패한 테스트 수(분류는 학생이 E1/E2/D/A로)
- M7 기준 모델 판정: 기대값 오답 수, 통과했지만 틀림 수, 정확값 규정인데 범위로 기대한 항목 수
- M8 주 사건 전 mode 검사 비율(U2·U4 규칙 재사용)
- M9 관문 ① 통과율과 실패 건 수(오탐 여부는 학생 검토)
- M10 관문 ②에서 결함 주입을 하나도 잡지 못한 테스트 수(파일럿 5절 RQ2 지표, U5와 같은 대상·계산)
- 참고: U1 동등 결함 주입 8개를 뺀 점수, U3 방식의 같은 수 비교

### 5-1. 파일럿 규칙과의 대응
- 관문 ①·②의 판정과 점수 정의는 파일럿 protocol.md 5절을 그대로 따른다: 관문 ① 판정 불가 5개(005·011·016·023·025)는 관문 ① 분석에서 제외하고 판정 전 error는 fail로 센다. 관문 ②는 원본 구현에서 pass인 테스트만 결함 주입을 죽일 수 있고, 컴파일 실패는 제외, 동등 결함 주입은 포함, 1:N 함수의 결함 주입은 연결된 요구사항마다 넣으며, 원본 pass 테스트가 없는 칸은 0이 아니라 n/a다.
- M6의 분류는 파일럿 protocol.md 5절 RQ2의 규칙을 그대로 쓴다: E3 정의와 "응답 단위 실패" 구분, E1/E2/D/A, "기대값은 태그한 요구사항이 정하는 범위까지만 판정하고 다른 요구사항의 의무까지 검사해 실패하면 E2", 전제 규칙, A는 요구사항 문서 안에서 두 가지 이상의 기대값이 근거를 가질 때만. 6-1절 O-1~O-3과 7절의 태그 해석(AI 테스트의 태그 = verifies 목록)도 그대로 쓴다. 분류는 학생이 하고 results/replication/run-K/triage.csv에 적는다.
- M9의 오탐 판정은 파일럿 results/gate1_review.csv와 같은 기준을 쓴다: 우선순위에 밀림, 경계, 조건 불성립으로 "적용되지 않음"을 확인하는 테스트의 관문 ① 실패는 오탐이다.
- 파일럿 5절 RQ2의 표본 확인(통과한 AI 테스트 5~10개) 대신 M7로 전체를 판정한다. R0 값은 U8의 전체 판정 결과를 쓰고, 파일럿 표본 결과와는 비교하지 않는다.
- M7·M8은 파일럿 결과를 본 뒤 만든 도구(U8, U2·U4)를 계산 로직 수정 없이 쓰고, R0 값도 같은 도구로 낸 것이다. M8은 주 사건 판정 불가인 시나리오 수를 함께 보고한다.

## 6. 판정 규칙 (생성 전에 고정)

- 가설은 R1~R3 3회 중 2회 이상에서 성립하면 "반복 유지", 1회 이하면 "반복 안 됨"으로 판정한다.
  - H1·H2: 요구사항마다 따로 판정한다.
  - H3: 회차의 AI 사건 전 mode 검사 비율 > 0이면 그 회차에서 성립.
  - H4: 8개 중 R1~R3 가운데 한 번이라도 검출되지 않은 결함 주입이 있으면 성립. 결함 주입별 검출 회차 수(0~3)를 함께 보고한다.
  - H5: 회차의 기대값 오류 ≤ 2이면 그 회차에서 성립.
- 회차별 값과 R1~R3 범위를 함께 보고하고, R0 값은 나란히 적는다.
- 동등 결함 주입은 본 점수에 포함한다(파일럿과 같음). 제외한 값은 참고로만 쓴다.
- 3절의 회차 확인(결함 주입 목록, 기준 테스트 열)이 파일럿과 다른 회차는 판정하지 않고 8절에 기록한다.

## 7. 하지 않는 것

- 기준 테스트, 구현, 관문, 요구사항, 생성 프롬프트를 고치지 않는다.
- 회차 결과를 보고 지표·판정 규칙을 바꾸거나 회차를 늘리지 않는다.
- 이 실험의 결과로 파일럿 결과를 대체하지 않는다.

## 8. 봉인 후 기록

(봉인 후에 생긴 일은 고치지 않고 여기에 기록한다.)

- 2026-11-30 (KST): R1~R3 생성과 관문은 학생 지시에 따라 Claude Code가 실행했다(파일럿 4절은 학생이 생성을 실행했다. 생성 입력은 같다). 명령은 3절 그대로다. 생성은 `.venv/bin/python gen/generate_tests.py --csv results/replication/run-K/generation.csv`, 관문은 `--reqs`(대상 12개, 파일럿 gates_run.json의 reqs와 같음), `--out results/replication/run-K/`, `--work build-replication/run-K/`, `--jobs 16`이다. 회차마다 `results/replication/run-K/round.json`에 기록했다. 실행 환경: gcc 13.3.0, Python 3.12.3, anthropic 2.13.0.
- 실행 ID의 시각은 UTC(2026-11-29 18:47~19:19)이고 커밋 시각은 KST(2026-11-30 03:58~04:20)다. 봉인 커밋 55bf0aa는 2026-11-30 03:44 KST다. 회차 커밋: R1 2554e08(run 20261129T184701Z-92bbf3), R2 40ddc04(run 20261129T185837Z-6beb31), R3 da047b5(run 20261129T190930Z-92cdab).
- 세 회차 모두 api_error가 없어 재시도는 0회다. 응답 12개의 model은 세 회차 모두 claude-sonnet-5-5이고, run.json의 dirty는 모두 false다.
- R1의 REQ-ACC-027 응답에서 시나리오 5개가 모두 `format` 필드 누락으로 E3가 되었다(응답은 JSON으로 해석되었으므로 "응답 단위 실패"는 아니다). 3절에 따라 다시 생성하지 않았다. R1에는 027의 AI 테스트가 0개이고, run-1/summary.csv의 027 ai_mutation_score는 n/a다.
- 판정 해석(R1 결과를 본 뒤 정함): 6절은 점수가 n/a인 회차의 처리를 정하지 않았다. 보수적으로 "그 회차에서는 성립하지 않음"으로 세고, n/a 회차를 빼고 남은 회차로 판정한 결과도 함께 보고한다.
- 회차 확인: 세 회차 모두 결함 주입 목록 98행(id·함수·줄·열·원본·치환·status)이 results/mutants.csv와 같고(빌드 실패 M0037 1개도 같음), summary.csv의 기준 테스트 열 5개(base_tests, base_tests_passing_original, base_gate1_pass_rate, base_killed, base_mutation_score)가 12행 모두 results/summary.csv와 같다. 실행 지시에는 이 열이 "6개"로 적혀 있었으나 잘못 센 것이고, 실제 열 5개를 모두 비교했다. 관문 실행 뒤 results/ 바로 아래 파일과 그 밖의 추적 파일은 변경되지 않았다.
- 세 회차 모두 원본 구현에서 실패한 AI 테스트는 0개다(파일럿 R0는 1개).
- 확인에 쓴 스크립트(생성 확인, 관문 비교, round.json 작성, 보고)는 Claude Code 임시 폴더에서 만들었고, `tools/replication/checks/`로 옮겨 보존했다.
- push는 SSH 키 인증 문제(비대화형 셸)로 Claude Code가 하지 못해 학생이 했다.
- 2026-11-30 (KST) 지표 계산: `tools/replication/`(rep_common.py, m7_u8.py, m8_u456.py, ref_u3.py, metrics.py)가 기존 분석 도구를 수정 없이 import해 경로만 바꿔 계산했다. R0 양성 대조 13개 항목이 기존 결과와 모두 같았다. 결과는 `results/replication/metrics/`.
- 지표 계산 중 처리: (1) M4·M5의 R0 대조는 U2의 ai_only_causes.csv(18개)와 protocol.md 7절(M0044·M0146)로 했다. (2) U8 phase2.py가 파일럿 gates_run.json을 직접 참조해, R1~R3의 "구현 재계산 결과 ≠ 관문 원본 결과" 비교만 metrics.py에서 각 회차 gates_run.json으로 다시 했다(세 회차 모두 0건). 판정 계산은 바꾸지 않았다. (3) U3 스크립트는 AI 테스트 0개를 0.0으로 계산해 R1 027에서 summary의 n/a와 맞지 않으므로, 참고 지표인 같은 수 비교만 래퍼에서 같은 함수로 다시 계산했다(R0·R2·R3는 U3 출력과 같음). (4) M7 "정확값 규정인데 범위 기대"는 U8 방식(R0 5)과 U6 방식(R0 6, 차이는 오답인 0022)을 나란히 적었다. R1~R3는 두 방식이 같다(2, 4, 2). (5) n/a 회차를 뺀 판정에도 남은 회차에 "2회 이상" 기준을 적용했다(해당: H1 027). (6) H4는 6절 정의대로 R1~R3 전체로 판정했다.
- 관문 ① 실패 15건(R1 6, R2 5, R3 4)은 학생이 파일럿 gate1_review.csv와 같은 기준으로 판정했다(`results/replication/run-K/gate1_review.csv`): 모두 오탐(우선순위에 밀림 13, 경계 1, 우선순위에 밀림·조건 불성립 1).
