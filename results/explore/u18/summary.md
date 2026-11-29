# 봉인 후 탐색 U18: REQ-ACC-025 속성 검사기 (2026-11-30)

- 스크립트: `tools/explore/u18/prop025.py`(검사기), `tools/explore/u18/run_u18.py`(실행) — `.venv/bin/python tools/explore/u18/run_u18.py`
- 원자료: `u18_0_ta_checks.json`([0]), `u18_2_original_u8.json`([2]), `u18_3_mutants.json`·`u18_3_per_scenario.json`([3]), `u18_run.json`(실행 기록, HEAD b32e04d)
- 빌드·궤적: `build-explore/u18/{orig,M0135,M0144,M0145,M0146}/`, `build-explore/u18/traces/<lib>/<id>.csv`
- 수정한 기존 파일 0개 (`git status`: 새 디렉터리 `results/explore/u18/`, `tools/explore/u18/`만). Claude Code 수행, 학생 검토 2026-11-30.

## [0] 러너 한계의 근거

### 인용

`runner/scenario_runner.py`

| 줄 | 내용 |
|---|---|
| 7–8 | `Not supported yet (reported as `error`, never silently skipped):` / `` `converge` (unused by requirements v1.0, decision 002 D-24) and `expr`. `` |
| 43–44 | `SUPPORTED_OPS = ("eq", "ne", "lt", "le", "gt", "ge", "in")` / `UNSUPPORTED_OPS = ("converge",)` |
| 236–237 | `if "expr" in chk:` / `raise ScenarioError(f"{where}: 'expr' checks are not supported by this runner (C1 D-1)")` |
| 245–246 | `if op in UNSUPPORTED_OPS:` / `raise ScenarioError(f"{where}: {op!r} is not supported by this runner (C1 D-1)")` |
| 258–261 | `in`의 값은 유한 상수 `[lo, hi]`, 그 밖 연산자의 값은 유한 수여야 한다 (`_finite(v)`) |
| 268 | `def _judge(target: Target, chk: dict, out) -> tuple[bool, object, str]:` — 인자는 이번 주기 `out` 하나 |
| 272 | `raw = getattr(out, name)` |
| 358 | `out, state = target.step(state, inp)` — 직전 주기 `out`은 덮어써지고 따로 보관하지 않는다 |
| 363 | `ok, actual, msg = _judge(target, chk, out)` |

`docs/interfaces.md` C1

| 줄 | 내용 |
|---|---|
| 105–109 | (전체 C1) `converge`: "직전 주기 출력 p, 현재 출력 x일 때 …" |
| 113 | (전체 C1) `expr`에서 쓸 수 있는 이름: "`out.<필드>`(이번 주기 출력), `prev.<필드>`(직전 주기 출력) …" |
| 152 | (D-1) "조건 하나는 `{"out": <출력 필드>, <연산자>: <값>}`이다." |
| 154–160 | (D-1) 연산자 표: `eq ne lt le gt ge in`, 값은 수·불리언·열거형 이름·`[lo, hi]` |
| 164 | (D-1) "판정 대상은 출력뿐이다." |
| 171–173 | (D-1) "**지원하지 않음** (쓰면 `error`)" / "`converge`. 요구사항 v1.0은 쓰지 않는다(결정 002 D-24)." / "`expr`(식 조건)" |

`docs/protocol.md` 83: "러너는 C1의 부분집합만 지원한다(converge, expr 미지원). 그래서 직전 출력에 상대적인 요구사항(025)을 태그 범위 안에서 여러 주기에 걸쳐 판정할 수 없다. …"

### 025 테스트의 target_accel 검사 (시나리오 JSON의 steps·repeat로 계산)

"025 적용 주기" = 원본 궤적(U8)에서 out.mode ACTIVE ∧ ¬accel_override인 주기 수.

| 테스트 | 주기 | 025 적용 주기 | target_accel 검사 항목 | 검사 주기 | 형태 (주기: 연산자 값, req) |
|---|---|---|---|---|---|
| BL-025-01 | 2 | 1 | 1 | 1 | c1: in [−0.125, 0.125] |
| BL-025-02 | 8 | 6 | 1 | 1 | c7: in [−0.125, 0.125] |
| BL-025-03 | 8 | 6 | 1 | 1 | c7: in [−0.225, 0.0] |
| BL-025-04 | 33 | 32 | 1 | 1 | c32: eq 2.0 |
| AI-0041 | 21 | 20 | 4 | 20 | c1: in [−0.125, 0.125] · c2: in [−0.25, 0.25] · c3–5: in [−0.625, 0.625] · c6–20: in [−2.5, 2.0] (모두 025) |
| AI-0042 | 6 | 5 | 3 | 5 | c1: in [−0.125, 0.125] · c2: in [−0.25, 0.25] · c3–5: in [−0.625, 0.625] (025) |
| AI-0043 | 5 | 4 | 3 | 4 | c1: in [−0.1875, 0.1875] · c2: in [−0.375, 0.375] · c3–4: in [−0.75, 0.75] (025) |
| AI-0044 | 7 | 6 | 3 | 6 | c1: in [−0.2084, 0.2084] · c2: in [−0.434, 0.0] · c3–6: in [−1.334, 0.0] (025) |
| AI-0045 | 18 | 17 | 5 | 17 | c1: in [−0.2084, 0.2084] (025), eq −0.2083333 · c2–16: in [−3.834, 0.0] (025) · c16: eq −3.8333333 (last) · c17: eq −3.5 (025) |

- 기준 4개: 검사 주기 합 4 / 025 적용 주기 합 45. 범위 3, eq 1.
- AI 5개: 검사 주기 합 52 / 025 적용 주기 합 52. 0041~0043의 c2 이후 범위는 0.0 ± (활성 주기 수 × da_max) 형태다(예: 0041 c3–5 [−0.625, 0.625] = ±5 × 0.125, 0043 c3–4 [−0.75, 0.75] = ±4 × 0.1875).
- 기준 4개의 target_accel 검사에는 `req` 필드가 없다.

## [1] 025 속성 검사기

입력은 궤적 CSV의 `in.*`·`out.*`뿐이다(`prop025.py`는 `csv`·`math`·`dataclasses`만 import, src·러너·ctypes 참조 없음). 매 주기 a_prev = 직전 주기 `out.target_accel`.

근거 줄 (requirements/requirements.yaml)

| 줄 | 사용 |
|---|---|
| 610 | 적용 조건 "mode가 ACTIVE이고 accel_override가 false이면" — mode는 이번 주기 `out.mode`, accel_override는 `in.accel_override` |
| 611 | U = accel_inhibit이면 min(A_max, 0.0), 아니면 A_max |
| 612 | I = [a_ref − da_max, a_ref + da_max] ∩ [−D_max, U] → lo = max(a_ref − da_max, −D_max), hi = min(a_ref + da_max, U) |
| 613 | lo ≤ hi이면 lo − 1e-6 ≤ target_accel ≤ hi + 1e-6 |
| 614 | lo > hi이면 \|target_accel − clamp(a_ref, −D_max, U)\| ≤ 1e-6 |
| 98 | ACTIVE: mode가 ACTIVE_SPEED 또는 ACTIVE_FOLLOW |
| 125–127 | accel_inhibit: "mode가 ACTIVE이고 다음 중 하나 이상이 성립한다 [D-24]. v_ego ≤ v_low (REQ-ACC-011) / lead_detected ∧ ¬range_valid (REQ-ACC-020) / imminent (REQ-ACC-034)" |
| 124 | imminent: lead_detected ∧ range_valid ∧ dv < 0 ∧ TTC < ttc_th |
| 106–107 | TTC = c / (−dv), ttc_th = 2.5 |
| 100 | v_low = 8.33 |
| 128 | a_ref: accel_inhibit이면 min(a_prev, 0.0), 아니면 a_prev |
| 142–146 | lin, A_max = lin(v, 4.0, 2.0), D_max = lin(v, 5.0, 3.5), J_max = lin(v, 5.0, 2.5) (v_ego_valid 아니면 2.0·5.0·2.5), da_max = J_max × T |
| 110 | v_ego_valid: NaN이 아니고 0 ≤ v_ego ≤ 70 |
| 61 | T = 0.05 |
| 161 | tolerance 1.0e-6 |

- clamp는 정의되어 있지 않다(protocol 6-1 O-2). min(max(x, lo), hi)로 썼다. U ≥ 0 > −D_max라 하한 ≤ 상한이 항상 성립한다.
- 025는 imminent 주기(034 경로)에도 적용된다(610의 조건에 imminent 제외가 없음). 검사기는 imminent 주기도 판정한다.

### 첫 ACTIVE 주기의 a_prev

- 99행 `a_prev: prev.target_accel (최초 호출 시 0.0)`, 89행 `initial_state.target_accel: 0.0`. a_prev의 정의는 직전 주기의 mode와 무관하므로, 첫 ACTIVE 주기에도 직전 주기(STANDBY) 출력을 그대로 a_prev로 쓴다. 따로 처리하지 않는다.
- 최초 호출(cycle 0)은 a_prev = 0.0. cycle 0은 prev.mode = OFF라 ACTIVE가 될 수 없다(state_transitions 179–183행).
- 98개 시나리오 모두 `initial_state` 없음(U8 build_traces가 확인). 
- 원본 궤적 실측: ACTIVE 진입 주기 90개, 직전 mode 모두 STANDBY, 직전 출력(a_prev) 모두 0.0, 진입 주기 accel_override 0개. (187행: STANDBY → ACTIVE 조건에 a_prev ≥ 0, 648행 REQ-026: releasing이 아닌 STANDBY 출력 0.0.)

## [2] 원본 검증 (U8 궤적)

| 항목 | 값 |
|---|---|
| 시나리오 | 98 (`build-explore/u8/inputs` + `outputs`, cycle 열로 결합) |
| 025 적용 주기 | 612 |
| 그중 accel_inhibit | 146 |
| 그중 I가 빈 주기 | 4 (BL-023-02, BL-025-04, AI-0039, AI-0045 각 1) |
| **위반 주기** | **0** |

이 실행에서 새로 빌드한 원본(`build-explore/u18/orig`)의 98개 궤적은 U8 궤적과 in.*·out.* 모두 같다(98/98). 위반 0.

## [3] 결함 주입 4개

빌드: `mutation.mutants.generate`로 재생성해 mutants.csv와 함수·연산자·줄·열·원본·치환이 같음을 확인한 뒤 `traceability.gates.build_lib`(override 사본)로 빌드. (a) = 025 테스트 9개(BL-025-01~04, AI-0041~0045), (b) = 98개 전체.

| 결함 주입 | 함수 · 변경 | 본실험 기준 (실행/잡음) | 본실험 AI (실행/잡음) | (a) 검사기 잡음 | (a) 처음 위반 (테스트, cycle) | (b) 위반 시나리오 (기준/AI) | (b) 출력 차이 시나리오 | (b) 차이 있으나 위반 0 |
|---|---|---|---|---|---|---|---|---|
| M0135 | accel_step_limit · `*`→`/` (022·025·027·034) | 11 / 8 (025-01·02·03, 027-01·03·04, 034-01·02) | 15 / 15 | 9/9 | BL-025-01, c1 | 77 (34/43), 위반 주기 93 | 77 | 0 |
| M0144 | apply_rate_limit · `0.0`→`1.0` (025) | 4 / 0 | 5 / 0 | 0/9 | — | 2 (1/1): BL-011-03, AI-0024, 위반 주기 5 | 2 | 0 |
| M0145 | apply_rate_limit · `-`→`+` (482:33) (025) | 4 / 1 (BL-025-03) | 5 / 1 (0044) | 2/9 (BL-025-03, 0044) | BL-025-03, c7 | 13 (5/8), 위반 주기 52 | 34 | 21 |
| M0146 | apply_rate_limit · `+`→`-` (482:49) (025) | 4 / 1 (BL-025-04) | 5 / 0 | 0/9 | — | 0 | 75 | 75 |

(a)에서 출력이 원본과 다른 025 테스트: M0135 9, M0144 0, M0145 3(BL-025-03, 0042, 0044), M0146 7(BL-025-01·02·03·04, 0041, 0043, 0044).

### U1-M0144-01 (tests/explore/u1_killers)

| 라이브러리 | 025 적용 주기 | 위반 주기 | 위반 내용 |
|---|---|---|---|
| 원본 | 9 | 0 | — |
| M0144 | 9 | 1 | c9 ACTIVE_FOLLOW, a_prev 1.0, inhibit(lead ∧ ¬range_valid), a_ref 0.0, U 0.0, I [−0.125, 0.0], 출력 0.875 |
| M0135 | 9 | 1 | c1 ACTIVE_SPEED, a_prev 0.0, I [−0.125, 0.125], 출력 2.0 |
| M0145 | 9 | 1 | c9, I [−0.125, 0.0], 출력 0.125 |
| M0146 | 9 | 0 | 출력 차이 9주기, 위반 0 |

### 사례

- M0135 (a) 처음 위반: BL-025-01 c1(SET 주기), a_prev 0.0, v 20, da_max 0.125, I [−0.125, 0.125], 출력 2.0. BL-025-04 c1: v 10, I [−0.2083, 0.2083], 출력 3.3333(본실험에서 BL-025-04는 M0135를 잡지 못함, 검사 주기는 c32 하나).
- M0144 (b): BL-011-03 c6 — a_prev 0.625, inhibit, I [−0.225, 0.0], 출력 0.4. AI-0024 c7–10 — a_prev 1.0 → 출력 0.7667, 0.5333, 0.3, 0.0667 (I [−0.2333, 0.0], 4주기 연속 위반). 두 시나리오 모두 verifies에 025 없음.
- M0145 (a): BL-025-03 c7 — a_prev 0.0, inhibit, I [−0.225, 0.0], 출력 0.225. AI-0044 c2–6 — I [−0.225, 0.0], 출력 0.225 (5주기).
- M0145 차이 있으나 위반 0: AI-0042 c1–5 — ACTIVE_FOLLOW, v 20, 접근 중 선행차(c 20, dv −2.0), 원본 −0.125, −0.25, …, −0.625 → 결함 0.125, 0.25, …, 0.625. 각 주기 결함 값은 [a_prev − 0.125, a_prev + 0.125] ∩ [−3.5, 2.0] 안. (b)에서 이런 시나리오 21개.
- M0146: 98개 중 75개에서 출력이 달라졌고 위반 0. AI-0041 c1–20 — 원본 +0.125씩 증가해 2.0에서 멈춤, 결함 −0.125씩 감소해 −2.5(모든 주기 I 안). BL-025-04 c1–31 — 원본 +0.2083씩 증가해 3.3333, 결함 −0.2083씩 감소해 −4.5. c32(v 10 → 20) — 원본: a_prev 3.3333, I = [3.2083, 3.4583] ∩ [−3.5, 2.0] 빈 구간 → clamp = 2.0, 출력 2.0. 결함: a_prev −4.5, I = [−4.625, −4.375] ∩ [−3.5, 2.0] 빈 구간 → clamp = −3.5, 출력 −3.5. 두 궤적 모두 위반 0. 본실험 BL-025-04는 c32 `eq 2.0`으로 결함을 잡았다.
