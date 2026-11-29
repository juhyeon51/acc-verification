# 봉인 후 탐색 U13·U14 (2026-11-30)

- 수행: Claude Code. 본실험 파일(src/, tests/, gen/runs/, results/ 바로 아래)은 읽기만 했다.
- 관문 실행의 출력(`--out`)과 작업 디렉터리(`--work`)는 모두 `build-explore/u1314/` 아래다. 실행 뒤 results/·build-gates/·gen/·src/·tests/에서 새로 쓰인 파일은 0개였다(`find -newer`로 확인, results/explore/u1314/ 제외).
- 스크립트: `tools/explore/u1314/` (`u13_gate1.py`, `u14_make_sabotage.py`, `u14_gates_test.py`, `u14_collect.py`)

## 쓰기 위치 확인 (실행 전, traceability/gates.py)

| 쓰는 것 | 위치 | 코드 |
|---|---|---|
| 원본·trace·결함 주입 빌드, 결함 주입 소스 복사본 | `work/trace`, `work/orig`, `work/mut/<id>` | 82–84 `rmtree`/`mkdir`, 91–93 `src.write_text`, 138, 230, 245 |
| 관문 ① 테스트별 커버리지 원자료 | `work/gate1_raw.json` | 141, gate1_plugin.py 77 |
| `.gcda` 삭제·dump | trace 빌드 디렉터리(`lib.parent`) | gate1_plugin.py 38, 56–58 |
| gate1.csv, mutants.csv, summary.csv, gates_run.json | `--out` | 372–383 |

- `--work` 기본값은 `build-gates/`(45, 360)이고, `make gates`는 `--work`를 넘기지 않는다(mk/gates.mk 20–21). 그래서 `python3 -m traceability.gates ... --out build-explore/u1314/out --work build-explore/u1314/work`로 직접 호출했다.

---

## U13 관문 ① 판정 불가 5개의 근거

### 판정 불가를 정하는 코드 (traceability/gates.py)

```python
49  UNDECIDABLE = "판정 불가(항상 실행)"
```

중립 시나리오는 기준·AI와 같은 trace 빌드, 같은 pytest 세션에서 실행되고, 첫 그룹으로 들어간다.
```python
142     groups = [["neutral", str(tb.neutral)]] + [[g, ...] for g, f in (("base", base), ("ai", ai)) if f]
155     neutral = [t for t in tests.values() if t["group"] == "neutral"]
156     if len(neutral) != 1 or neutral[0].get("scenario_outcome") != "pass":
157         raise SystemExit(...)
```

중립 시나리오를 빼는 방식(줄 단위 집합 차)은 다음과 같다.
```python
161 def remaining_lines(tests: dict, tags: TagMap, reqs: list[str]) -> dict[str, dict[str, set]]:
162     """req -> {file: instrumented lines of its tagged functions that the neutral run did not execute}."""
163     (neutral,) = [t for t in tests.values() if t["group"] == "neutral"]
164     always, inst = neutral["coverage"], neutral["instrumented"]
...
168         for f in tags.for_req(req):
169             lines = {ln for ln in inst.get(f.path, []) if f.start_line <= ln <= f.end_line}
170             lines -= set(always.get(f.path, {}).get("lines", []))
171             rem.setdefault(f.path, set()).update(lines)
172         out[req] = {p: ls for p, ls in rem.items() if ls}
```
- `inst`는 중립 실행 때 gcovr 보고서의 계측된 줄 전체다(gate1_plugin.py 61–63). `always`는 중립 실행이 한 번 이상 실행한 줄이다.
- 분기(`branches`)는 커버리지 원자료에 있지만 169–170행은 줄(`lines`)만 쓴다.

판정에 쓰는 코드는 다음과 같다.
```python
190             status = ("untagged" if not fns else UNDECIDABLE if not rem else "pass" if hit else "fail")
...
307             undecidable = bool(fns) and not remaining.get(req)
308             row[f"{g}_gate1_pass_rate"] = (UNDECIDABLE if undecidable else ...
```
- 요구사항의 태그 함수 전체에서 남는 줄 집합이 비어 있으면(`not rem`) 테스트와 상관없이 판정 불가다.
- 망가뜨리기 시험은 `traceability/tests/test_gates.py::test_requirement_with_no_remaining_lines_is_undecidable`(181–196)이다.

### 중립 시나리오 (gates/neutral/NEUTRAL-ACC.json)

- 단계: ON 펄스 → SET 펄스 → 같은 입력 20주기. 모두 22주기이고 기대 조건은 0개다.
- 입력: v_ego 20.0, v_set 25.0, lead_detected false, range_valid false
- results/gates_run.json 기준으로 src/acc.c의 계측 줄 282개 중 218개를 실행했다.

### 태그 함수별 줄 수 (results/gates_run.json, 재계산 결과는 `u13_gate1.json`)

| 요구사항 | 태그 함수 (줄 범위) | 함수 줄 수 | 계측 줄 | 중립이 실행한 줄 | 남은 줄 | gates_run.json gate1_remaining_lines |
|---|---|---|---|---|---|---|
| 005 | rule_set_activate (237–246) | 10 | 6 | 6 | 0 | {} (0) |
| 011 | inhibit_low_speed (465–468) | 4 | 2 | 2 | 0 | {} (0) |
| 016 | resolve_transition (318–338) | 21 | 16 | 16 | 0 | {} (0) |
| 023 | apply_absolute_limits (433–440), 023·024 1:N | 8 | 5 | 5 | 0 | {} (0) |
| 025 | accel_step_limit (423–428), 022·025·027·034 1:N | 6 | 3 | 3 | 0 | {} (0) — 두 함수 합 |
| 025 | apply_rate_limit (478–483) | 6 | 3 | 3 | 0 | (위와 같음) |

- 함수 줄 수는 `end − start + 1`이다. 계측 줄은 그 범위 안에서 gcov가 세는 줄이다. 남은 줄은 "계측 줄 − 중립 실행 줄"(169–170행과 같은 계산)이다. 5개 모두 다시 계산한 값과 gates_run.json의 값이 같다(`match: true`).
- 범위 안의 계측되지 않은 줄(선언·빈 줄·중괄호): 005 238·240·244·246 / 011 466·468 / 016 319·320·321·334·338 / 023 434·438·440 / 025 424·426·428, 479·481·483

### 함수별 판정 불가 이유

모든 함수에서 계측 줄 전부를 중립이 실행했다. 남은 줄은 0이고 190행 `not rem` → UNDECIDABLE이다. 아래는 각 함수의 계측 줄과 분기 원자료(참고, 관문 ①은 쓰지 않음)다.

| 요구사항·함수 | 계측 줄을 중립이 모두 실행한 이유(코드) | 중립이 실행한 분기 수 | 중립은 실행하지 않았고 기준·AI 시나리오가 실행한 분기 |
|---|---|---|---|
| 005 rule_set_activate | `resolve_transition` 329행이 매 주기 호출한다. 중립의 SET 주기가 241–242행 조건을 모두 만족해 243행 `return TR_ACTIVE`를 실행하고, 나머지 주기는 245행 `return TR_NONE`을 실행한다. | 8 | 4개 (241#3, 241#5, 241#7, 242#1) |
| 011 inhibit_low_speed | 본문은 467행 `return v_ego <= V_LOW;` 한 줄이고 분기가 없다. 호출만 되면 실행된다. | 0 | 0개 |
| 016 resolve_transition | 322–332행의 `||` 사슬은 한 줄씩 계측되고, 중립의 주기들이 333행(규칙 성립)과 335–337행(`RULE_HOLD`)을 모두 실행한다. | 13 | 8개 (322#3, 323#3, 324#3, 325#3, 326#3, 328#3, 330#3, 332#2) |
| 023 apply_absolute_limits | 분기가 없는 4문장(435·436·437·439행)이다. 436·437행의 `v_valid ? … : …` 두 갈래는 같은 줄에 있다. | 2 | 2개 (436#1, 437#1) |
| 025 accel_step_limit | 425행 삼항 연산자(두 갈래 같은 줄)와 427행 `return`이다. | 1 | 1개 (425#2) |
| 025 apply_rate_limit | 480행 `inhibit ? min_d(a_prev, 0.0) : a_prev`(두 갈래 같은 줄)와 482행 `return`이다. | 1 | 1개 (480#0) |

- 분기 번호는 gcovr의 `[line, branchno]`다. "기준·AI 시나리오가 실행한 분기"는 본실험 gate1_coverage에서 base·ai 시나리오 98개가 실행한 분기의 합집합에서 중립이 실행한 분기를 뺀 것이다.

---

## U14 관문 ② 망가뜨리기 확인

### 이미 한 것

- `traceability/tests/test_gates.py::test_test_without_checks_scores_zero_in_gate2`(89–100): toy 대상으로 기대 조건 없는 AI 시나리오(`_heat(..., checks=False)`, 71–78)가 `ai_gate1_pass_rate == 1.0`, `ai_mutation_score == 0.0`이고 기준은 `> 0.0`인지 검사한다.
  ```python
  98     assert float(s["ai_gate1_pass_rate"]) == 1.0           # it does run the code ...
  99     assert float(s["ai_mutation_score"]) == 0.0           # ... but checks nothing
  ```
- git log: 6e16b01(2026-11-26) 커밋 메시지 "망가뜨리기(toy): 검사 없는 테스트 관문 ② 0점, 다른 요구사항 함수만 실행 → 관문 ① fail". 8365aee는 관문 ① 판정 불가 망가뜨리기를 추가했다.
- decisions.md 210행의 "16병렬로 빌드·실행 1.7초(기대 조건 없는 시나리오 2개 기준)"는 6e16b01에서 들어간 문장이다(`git log -S`). 같은 줄의 "태그 함수 38개, 변이체 202개, 빌드 오류 4개"(전체 태그 함수 기준) 규모를 잴 때, 기대 조건 없는 시나리오 2개를 관문 ②에 넣고 잰 실행 시간이다. 그 실행의 시나리오 파일·점수 기록은 저장소에 없다. ACC에서 기대 조건 없는 시나리오의 변이 점수를 확인한 기록은 git log와 test_gates.py에 없다(test_gates.py는 toy만 쓴다).

### make gates-test (`u14_gates_test.json`)

- 명령: `make gates-test GATES_PYTEST='python3 -m pytest -q -o addopts="" -p no:cacheprovider -rA'`(테스트 파일은 그대로, 캐시 미생성과 결과 목록 출력만 추가)
- 결과: 15 passed, returncode 0, 4.37 s(첫 실행 5.30 s). `test_test_without_checks_scores_zero_in_gate2` PASSED.
- 모든 `gates.main` 호출은 `--out`·`--work`를 pytest `tmp_path`로 준다(94–95, 126–127, 141–142, 149–150, 169–170).

### 실제 ACC 망가뜨리기 (`u14_sabotage_scenarios.json`, `sabotage_run/`, `u14_gate2.json`)

- 선택 규칙(실행 전에 정함): gen/runs AI 시나리오 중 ID 순서상 verifies에 REQ-ACC-010이 있는 앞의 2개 → AI-…-0016, AI-…-0017(둘 다 verifies = [REQ-ACC-010])
- 처리: `expect`·`expect_last`·`expect_eventually`를 모두 지웠다. 지운 검사는 0016 5개(8주기), 0017 4개(6주기)다. 입력·펄스·repeat·id·verifies는 그대로다. 복사본은 `build-explore/u1314/sabotage/`(사본 `sabotage_scenarios/`)에 있다.
- 러너는 기대 조건 실패와 관계없이 모든 단계를 실행한다(runner/scenario_runner.py 352–376: 실패는 `res.failures`에 쌓고 376행에서 outcome을 정한다).
- 실행: `python3 -m traceability.gates --base tests/baseline/acc/scenarios --ai build-explore/u1314/sabotage --reqs REQ-ACC-010 --target acc --out build-explore/u1314/out --work build-explore/u1314/work`
  출력 `gate 1: 5 rows (3.8s); gate 2: 4 mutants, 0 build errors (0.4s)`

summary.csv REQ-ACC-010:

| | 이 실행 (기준 + 망가뜨린 AI 2개) | 본실험 results/summary.csv |
|---|---|---|
| gate1_remaining_lines | 1 | 1 |
| 결함 주입 / 빌드 오류 | 4 / 0 | 4 / 0 |
| 기준 테스트 / 원본 통과 | 3 / 3 | 3 / 3 |
| 기준 관문 ① 통과율 | 0.3333 | 0.3333 |
| 기준 killed / 변이 점수 | 4 / **1.0** | 4 / **1.0** |
| AI 테스트 / 원본 통과 | 2 / 2 | 7 / 7 |
| AI 관문 ① 통과율 | **1.0** | 0.7143 |
| AI killed / 변이 점수 | 0 / **0.0** | 4 / 1.0 |

gate1.csv (망가뜨린 AI 2개):

| test_id | gate1 | remaining_lines | hit_functions | scenario_outcome |
|---|---|---|---|---|
| AI-…-0016 | pass | 1 | rule_low_speed | pass |
| AI-…-0017 | pass | 1 | rule_low_speed | pass |

- 망가뜨린 사본의 관문 ① 실행 줄은 본실험 원본과 같다: 0016 226줄 = 226줄, 0017 223줄 = 223줄(`coverage` 전체 일치). 관문 ①은 폴더 전체를 실행하므로 이 실행에도 기준 38개와 중립 1개가 들어 있고, 39개 모두 커버리지가 본실험과 같다.

결함 주입별(mutants.csv):

| id | 연산자 (230행) | 본실험과 같은 결함 주입 | 기준 킬러 (이 실행 = 본실험) | AI 실행 수 / 킬러 (이 실행) | AI 킬러 (본실험, 원본 시나리오) |
|---|---|---|---|---|---|
| M0033 | NEG | 예 | BL-010-02, BL-010-03 | 2 / 0 | 7개 (0016·0017·0018·0019·0020·0046·0050) |
| M0034 | LCR `&&`→`||` | 예 | BL-010-02 | 2 / 0 | 4개 (0016·0017·0020·0046) |
| M0035 | ROR `<`→`<=` | 예 | BL-010-02 | 2 / 0 | 1개 (0017) |
| M0036 | ROR `<`→`>=` | 예 | BL-010-01, BL-010-02 | 2 / 0 | 5개 (0016·0017·0020·0046·0050) |

- 죽음 판정 코드: 303행 `killed = sum(any(p in elig and o != "pass" ...) for m in built)`, 점수 311행 `killed / len(built)`. 망가뜨린 2개는 원본 통과(eligible)라 4개 결함 주입 모두에서 실행됐고(`tests_run_ai = 2`), outcome이 모두 pass였다.

### 관문 ②의 빌드 방식 (traceability/gates.py)

```python
47  CFLAGS = ["-std=c11", "-O0", "-fPIC", "-w"]   # -O0 keeps function boundaries (decision 004)
230     lib, err = build_lib(tb, work / "orig")                      # original, once
235     orig = run_worker(lib, [s.path for s in relevant], timeout=600)
245         mlib, err = build_lib(tb, work / "mut" / m.id, override=(rel, m.apply(sources[rel])))
249         res = run_worker(mlib, [s.path for s in tests], timeout)
250         shutil.rmtree(work / "mut" / m.id, ignore_errors=True)
253     with ThreadPoolExecutor(max_workers=jobs) as ex:
254         runs = dict(zip([m.id for m in mutants], ex.map(one, mutants)))
346     ap.add_argument("--jobs", type=int, default=os.cpu_count() or 4)
```
- 결함 주입마다 `work/mut/<id>/`를 지우고 새로 만든다(82–84). 결함 주입 소스를 그 안에 쓰고(91–93), `src/acc.c`(결함 주입 소스로 대체)와 `traceability/csrc/acc_layout.c` 두 파일을 `gcc -c`한 뒤 `gcc -shared`로 링크한다(89–103). `trace=False`라 `--coverage`가 붙지 않는다(86). 실행이 끝나면 디렉터리를 지운다(250).
- 병렬 수는 `--jobs`이고 `make gates`는 이 값을 넘기지 않는다(mk/gates.mk 20–21). 그래서 기본값 `os.cpu_count()`가 쓰인다. 이 머신에서는 16이다. 본실험 gates_run.json에는 jobs 값이 기록되어 있지 않다(`main_run_jobs_recorded: false`).
- 결함 주입 하나의 시나리오 실행은 별도 프로세스(`python -m mutation.worker`) 한 번이다(209–211).

### gates_run.json `gate2_sec` 1.27의 범위

```python
364     t0 = time.perf_counter()
365     g1_tests = run_gate1(tb, args.base, args.ai, work)
...
368     t1 = time.perf_counter()
369     mutants, runs, meta = run_gate2(tb, scns, tags, reqs, work, args.jobs)
370     t2 = time.perf_counter()
382         "gate1_sec": round(t1 - t0, 2), "gate2_sec": round(t2 - t1, 2), "gate2": meta,
```
- `gate2_sec`는 `run_gate2` 호출 전체의 벽시계 시간이다. 포함되는 것: 결함 주입 생성(229), 원본 빌드(230), 원본 시나리오 실행(235), 모든 결함 주입의 빌드·실행·디렉터리 삭제(245–250, 병렬). 관문 ①(trace 빌드, pytest, gcovr)과 CSV·JSON 쓰기(372–383)는 포함되지 않는다.
- `gate2.original_sec` 0.043은 원본 빌드로 시나리오를 실행한 시간만이다(234–236, 빌드 제외).

같은 입력으로 `run_gate2`를 다시 실행해 구간별로 잰 결과(`u14_gate2.json`, 12개 요구사항, 시나리오 98개, jobs 16, 3회). `build_lib`·`run_worker`를 감싸 호출마다 시간을 기록했고, 관문 코드는 바꾸지 않았다.

| 항목 | 1회 | 2회 | 3회 |
|---|---|---|---|
| run_gate2 전체 (gate2_sec와 같은 구간) | 1.468 s | 1.529 s | 1.591 s |
| 결함 주입 수 / 빌드 오류 | 98 / 1 | 98 / 1 | 98 / 1 |
| build_lib 호출 (원본 + 결함 주입) | 1 + 98 | 1 + 98 | 1 + 98 |
| 서로 다른 결함 주입 빌드 디렉터리 | 98 | 98 | 98 |
| 원본 빌드 시간 | 0.101 s | 0.152 s | 0.173 s |
| 원본 시나리오 실행 (original_sec) | 0.052 s | 0.052 s | 0.047 s |
| 결함 주입 빌드 시간 합 / 평균 | 14.07 s / 0.144 s | 13.77 s / 0.141 s | 14.30 s / 0.146 s |
| 결함 주입 worker 실행 합 / 평균 (97회) | 5.45 s / 0.056 s | 5.52 s / 0.057 s | 5.67 s / 0.058 s |
| 동시에 진행된 빌드 최대 수 | 16 | 16 | 16 |
| 실행 뒤 남은 `work/mut/<id>` | 0 | 0 | 0 |
| 결함 주입별 킬러가 results/mutants.csv와 같음 | 예 | 예 | 예 |

- 본실험 값: gate2_sec 1.27, original_sec 0.043
- 망가뜨리기 실행(REQS=010, 결함 주입 4개): gate1_sec 3.83, gate2_sec 0.38, original_sec 0.036
