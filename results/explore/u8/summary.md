# 봉인 후 탐색 U8: 기준 모델로 AI·기준 테스트 전체 기대값 판정

Claude Code 수행, 학생 검토 2026-11-30.

## 방법

- 0단계: 원본 src만 `traceability.gates.build_lib`로 `build-explore/u8/orig`에 빌드(U4와 같은 예외, 결함 주입 빌드 없음). `runner.trace_scenario.trace`로 98개 시나리오 궤적을 만들고, 메모리에서 `inputs/`(cycle, step, in.*)와 `outputs/`(cycle, out.*)로 나눠 저장했다. 표본 8개의 in.*는 `results/sample_traces/` in.*와 같다(8/8).
- 1단계(`tools/explore/u8/phase1.py`): `inputs/`와 시나리오 JSON만 읽었다. 감사 훅으로 연 파일을 모두 기록했고 `outputs/` 아래 파일을 열면 중단하도록 했다. 기록된 파일 210개 중 `outputs/` 0개(`u8_run.json`의 phase1_files_opened).
- 계산: `ref_model.step`(계산 로직)을 import해 그대로 썼다. 초기 상태 OFF / a_prev 0.0 / time_gap 1.5(initial_state 있는 시나리오 0개).
- 판정: 기준 모델 값이 기대 조건을 만족하면 정답, 아니면 오답, 계산 중 예외면 판정 불가. expect는 단계의 모든 주기, expect_last는 마지막 주기만 판정한다(표본 검사와 같음). expect_eventually는 0개다.
- 느슨함: 정답이면서 기대가 받아들이는 값이 하나보다 많은 경우(in 폭 > 0, le·lt·ge·gt, 수치·열거형 ne). bool ne는 eq와 같아 느슨함 아님. eq의 tol 1e-5는 느슨함으로 세지 않았다. `req 형태`는 U6 표(그 req의 문장이 값을 범위로 정하는지 정확값으로 정하는지)를 그대로 붙였다.
- 2단계(`tools/explore/u8/phase2.py`): 1단계 결과(phase1.json)를 확정한 뒤 `outputs/`를 열어 매 주기 출력 7개를 비교(실수 |차| ≤ 1e-6)하고, 구현 값으로 각 expect의 통과 여부를 다시 계산했다.

## 표본 8개 재현

- 원본 `ref_model.main`(무수정)을 새 inputs로 실행: expect 판정 245건, 테스트 8/8 정답.
- `results/sample_check_detail.md`의 행과 8개 필드(step, cycle, 종류, 출력, AI 기대, 계산 근거 문자열, 올바른 값, 판정)를 비교: 차이 0건. `results/sample_check.csv` 테스트 판정과 차이 0.
- 확장한 비교(`main_ext`)로 같은 8개를 판정한 결과도 원본 `main`과 같다: True.

| 표본 | expect 판정 | 정답 | detail.md 행 |
|---|---|---|---|
| 0004 | 8 | 8 | 8 |
| 0021 | 12 | 12 | 12 |
| 0036 | 43 | 43 | 43 |
| 0037 | 33 | 33 | 33 |
| 0041 | 22 | 22 | 22 |
| 0046 | 20 | 20 | 20 |
| 0051 | 101 | 101 | 101 |
| 0056 | 6 | 6 | 6 |

## 그룹별 집계

주기 단위 = (expect 항목, 판정 주기) 한 쌍. repeat 단계의 expect는 주기마다 하나씩 센다(표본 검사의 245건과 같은 단위). 항목 단위 = 시나리오 파일의 expect 한 줄(U6의 48·362와 같은 단위).

| 그룹 | 단위 | 수 | 정답 | 오답 | 판정 불가 | 느슨함 | 통과했지만 틀림 |
|---|---|---|---|---|---|---|---|
| 기준 | 주기 | 151 | 151 | 0 | 0 | 73 | 0 |
| 기준 | 항목 | 48 | 48 | 0 | 0 | 9 | 0 |
| AI | 주기 | 1054 | 1053 | 1 | 0 | 315 | 0 |
| AI | 항목 | 362 | 361 | 1 | 0 | 51 | 0 |

| 그룹 | 테스트 수 | 모든 expect 정답 | 오답 포함 | 판정 불가 포함 | 느슨한 expect 포함 |
|---|---|---|---|---|---|
| 기준 | 38 | 38 | 0 | 0 | 9 |
| AI | 60 | 59 | 1 | 0 | 22 |

느슨한 expect 항목(항목 단위)의 출력과 req 형태. req 형태는 U6 표(`tools/explore/u456/analyze.py` RANGE_REQS·EXACT_REQS)를 썼고, expect에 req가 없으면 테스트의 주 req(AI: meta.generation.req_id, 기준: ID 번호)로 붙였다:

| 그룹 | out | req 형태 | 항목 수 | 테스트 |
|---|---|---|---|---|
| 기준 | target_accel | 범위 규정 (주 req 011) | 3 | BL-011-01, BL-011-02, BL-011-03 |
| 기준 | target_accel | 범위 규정 (주 req 023) | 3 | BL-023-01, BL-023-02, BL-023-03 |
| 기준 | target_accel | 범위 규정 (주 req 025) | 3 | BL-025-01, BL-025-02, BL-025-03 |
| AI | mode | 출력 규정 아님 (req 필드) | 1 | 0029 |
| AI | mode | 출력 규정 아님 (주 req 010) | 2 | 0018, 0019 |
| AI | mode | 출력 규정 아님 (주 req 013) | 2 | 0029 |
| AI | mode | 출력 규정 아님 (주 req 031) | 3 | 0052 |
| AI | target_accel | 범위 규정 (req 필드) | 38 | 0021, 0023, 0024, 0025, 0036, 0037, 0038, 0039, 0040, 0041, 0042, 0043, 0044, 0045, 0057 |
| AI | target_accel | 정확값 규정 (req 필드) | 3 | 0024, 0056, 0057 |
| AI | target_accel | 정확값 규정 (주 req 027) | 2 | 0049, 0050 |

## AI-0022 (원본 실패)

| step | cycle | out | 기대 | 요구사항 값 | 판정 | 구현 값 | 구현 통과 | 근거 |
|---|---|---|---|---|---|---|---|---|
| 0 | 0 | mode | = STANDBY | STANDBY | 정답 | STANDBY | Y | prev.mode=OFF, rule REQ-ACC-001 -> STANDBY |
| 1 | 1 | mode | = ACTIVE_SPEED | ACTIVE_SPEED | 정답 | ACTIVE_SPEED | Y | prev.mode=STANDBY, rule REQ-ACC-005 -> ACTIVE_SPEED; 012: imminent=False, a_speed=0.4*(25.0-15.0)=4, a_gap=inf -> ACTIVE_SPEED |
| 2 | 2 | mode | = ACTIVE_SPEED | ACTIVE_SPEED | 정답 | ACTIVE_SPEED | Y | prev.mode=ACTIVE_SPEED, rule REQ-ACC-016(hold) -> ACTIVE_SPEED; 012: imminent=False, a_speed=0.4*(25.0-8.34)=6.664, a_gap=inf -> ACTIVE_SPEED |
| 2 | 2 | target_accel | ∈ [0.2, 0.25] | 0.388833 | 오답 | 0.388833 | N | 022: a_cmd=min(6.664,inf)=6.664, inhibit=False, a_lim=6.664, a_ref=0.166667, clamp(clamp(a_lim,-0.0555,0.388833),-4.666,3.55467)=0.388833; A_max=3.55467, D_max=4.666, da_max=0.222167 (v_ego=8.34) |

- 학생 분류(`results/triage.csv`): E1 — SET 주기(주기 1)도 ACTIVE라 a_prev가 0이 아닌데 0으로 가정해 022 기대 구간을 계산함. 구현 값은 요구사항대로이며 D 아님. 태그 해석(verifies 목록)은 protocol.md 7절

## 기준 모델 vs 구현 (2단계)

- 비교한 주기: 1104주기 × 출력 7개. 불일치 0건(`model_vs_impl.csv`).
- expect 판정 주기 중 요구사항 값 ≠ 구현 값: 0건.
- 구현 값으로 다시 계산한 테스트 결과가 관문 원본 결과(results/gates_run.json gate2.original, 통과 97·실패 1)와 다른 테스트: 0개 [].
- 통과했지만 틀림: 0건.

## 확장한 비교 코드 diff

계산 로직(`step`, `parse`, `TOL`)은 import해 그대로 썼다. 판정 비교 부분만 `judge_ext.py`에 복사해 고쳤다(`compare_ext.diff`와 같은 내용).

- 확장이 쓰인 곳: ne 판정 20주기(항목 8개, 모두 mode, 정답 20). 기본값과 다른 tol(1e-5) 2주기, tol을 1e-6으로 바꿔도 판정이 바뀌는 주기 0. 판정 불가 분기는 쓰이지 않았다(예외 0). expect_eventually 0개. 기준 시나리오의 tol 1e-6 10개는 기본값과 같다.

```diff
--- ref_model.py::check
+++ judge_ext.py::check_ext
@@ -1,16 +1,18 @@
-def check(op, exp, x):
+def check_ext(op, exp, x, tol=TOL):
     if op == "eq":
         if isinstance(x, float):
-            return abs(x - exp) <= TOL
+            return abs(x - exp) <= tol
         return x == exp
+    if op == "ne":
+        return x != exp
     if op == "le":
-        return x <= exp + TOL
+        return x <= exp + tol
     if op == "lt":
-        return x < exp + TOL
+        return x < exp + tol
     if op == "ge":
-        return x >= exp - TOL
+        return x >= exp - tol
     if op == "gt":
-        return x > exp - TOL
+        return x > exp - tol
     if op == "in":
-        return exp[0] - TOL <= x <= exp[1] + TOL
+        return exp[0] - tol <= x <= exp[1] + tol
     raise ValueError(op)
--- ref_model.py::main
+++ judge_ext.py::main_ext
@@ -1,13 +1,20 @@
-def main(scen_dir, trace_dir, ids, out_path):
+def main_ext(scen_paths, trace_dir, out_path):
     res = {}
-    for sid in ids:
-        sc = json.load(open(f"{scen_dir}/AI-20261126T152900Z-856565-{sid}.json"))
+    for sid, path in scen_paths:
+        sc = json.load(open(path))
         rows = list(csv.DictReader(open(f"{trace_dir}/{sid}.csv")))
         prev = {"mode": "OFF", "a": 0.0, "tg": 1.5, "k": None, "broken": False}
         calc = []
+        err = None
         for r in rows:
             i = {k[3:]: parse(v) for k, v in r.items() if k.startswith("in.")}
-            out, prev, notes = step(prev, i, int(r["cycle"]))
+            if err is None:
+                try:
+                    out, prev, notes = step(prev, i, int(r["cycle"]))
+                except Exception as e:  # noqa: BLE001
+                    err = f"cycle {r['cycle']}: {e!r}"
+            if err is not None:
+                out, notes = None, None
             calc.append({"cycle": int(r["cycle"]), "step": int(r["step"]), "in": i, "out": out, "notes": notes})
         items = []
         for si, s in enumerate(sc["steps"]):
@@ -20,7 +27,15 @@
             for kind, cs in groups:
                 for e in s.get(kind, []):
                     op = next(k for k in ("eq", "ne", "lt", "le", "gt", "ge", "in") if k in e)
+                    tol = e.get("tol", TOL)
                     for c in cs:
+                        if c["out"] is None:
+                            items.append({
+                                "step": si, "cycle": c["cycle"], "kind": kind, "out": e["out"],
+                                "op": op, "ai": e[op], "tol": tol, "req": e.get("req"),
+                                "correct": None, "verdict": "판정 불가", "why": err,
+                            })
+                            continue
                         x = c["out"][e["out"]]
                         key = "acc" if e["out"] == "target_accel" else e["out"]
                         why = c["notes"][key]
@@ -30,10 +45,10 @@
                             why += "; " + c["notes"]["lim"]
                         items.append({
                             "step": si, "cycle": c["cycle"], "kind": kind, "out": e["out"],
-                            "op": op, "ai": e[op], "req": e.get("req"),
-                            "correct": x, "verdict": "정답" if check(op, e[op], x) else "오답",
+                            "op": op, "ai": e[op], "tol": tol, "req": e.get("req"),
+                            "correct": x, "verdict": "정답" if check_ext(op, e[op], x, tol) else "오답",
                             "why": why,
                         })
-        res[sid] = {"id": sc["id"], "title": sc["title"], "verifies": sc["verifies"],
+        res[sid] = {"id": sc["id"], "title": sc["title"], "verifies": sc["verifies"], "error": err,
                     "calc": [{"cycle": c["cycle"], "out": c["out"]} for c in calc], "items": items}
     json.dump(res, open(out_path, "w"), ensure_ascii=False, indent=1, default=str)
```

## 파일

- `verdicts.csv`: expect 판정 주기마다 한 줄(그룹, 테스트, step, cycle, 종류, out, req, 기대, 요구사항 값, 판정, 느슨함, req 형태, 구현 값, 구현 통과, 구현 일치, 근거)
- `model_vs_impl.csv`: 기준 모델 ≠ 구현인 (주기, 출력)
- `u8_run.json`: 원자료(1단계 전체 결과, 연 파일 목록, 표본 재현, 2단계 비교)
- 스크립트: `tools/explore/u8/` (`build_traces.py` → `phase1.py` → `phase2.py`), 궤적: `build-explore/u8/{inputs,outputs}/`
