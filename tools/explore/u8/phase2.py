"""U8 phase 2: open outputs/ only now; compare model vs implementation and write results.

    .venv/bin/python tools/explore/u8/phase2.py

Reads build-explore/u8/phase1.json (verdicts, fixed before this script runs) and
build-explore/u8/outputs/*.csv. Comparison of the 7 outputs uses the same rule as
sample_check_model/phase2.py (floats |x - y| <= 1e-6, others exact). Implementation pass of
an expect item uses judge_ext.check_ext (= runner semantics incl. ne and per-check tol).
Writes results/explore/u8/{verdicts.csv, model_vs_impl.csv, summary.md, u8_run.json}.
"""
from __future__ import annotations

import csv
import difflib
import inspect
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import judge_ext as J  # noqa: E402
import ref_model as R  # noqa: E402

OUTS = ["mode", "target_accel", "time_gap", "fault_indicator", "deactivation_notice",
        "vehicle_detected", "takeover_request"]
RANGE_REQS, EXACT_REQS = C.RANGE_REQS, C.EXACT_REQS
OPS = {"eq": "=", "le": "≤", "lt": "<", "ge": "≥", "gt": ">", "in": "∈", "ne": "≠"}


def norm(v):  # same as sample_check_model/phase2.py
    if v in ("True", "true"):
        return True
    if v in ("False", "false"):
        return False
    try:
        return float(v)
    except ValueError:
        return v


def same(x, y) -> bool:
    if isinstance(x, float) and not isinstance(x, bool):
        return isinstance(y, float) and abs(x - y) <= 1e-6
    return x == y


def fmt(x):
    if isinstance(x, bool):
        return str(x).lower()
    if isinstance(x, float):
        return f"{x:.6g}"
    if isinstance(x, list):
        return "[" + ", ".join(fmt(y) for y in x) + "]"
    return "" if x is None else str(x)


def compare_diff() -> str:
    parts = []
    for a, b in ((R.check, J.check_ext), (R.main, J.main_ext)):
        parts += difflib.unified_diff(inspect.getsource(a).splitlines(), inspect.getsource(b).splitlines(),
                                      f"ref_model.py::{a.__name__}", f"judge_ext.py::{b.__name__}", lineterm="")
    return "\n".join(parts)


def main() -> None:
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    p1 = json.loads(C.PHASE1.read_text(encoding="utf-8"))
    scns = p1["scenarios"]
    orig = json.loads((C.ROOT / "results" / "gates_run.json").read_text(encoding="utf-8"))["gate2"]["original"]
    orig_by_id = {Path(k).stem: v for k, v in orig.items()}

    verdict_rows, mism_rows, pbw = [], [], []
    impl_outcome = {}
    for sid, v in scns.items():
        with (C.OUTPUTS / f"{sid}.csv").open(encoding="utf-8") as f:
            rows = {int(r["cycle"]): r for r in csv.DictReader(f)}
        for c in v["calc"]:
            r = rows[c["cycle"]]
            for k in OUTS:
                y = norm(r["out." + k])
                x = None if c["out"] is None else c["out"][k]
                if c["out"] is None or not same(x, y):
                    mism_rows.append({"그룹": v["group"], "테스트": sid, "cycle": c["cycle"], "out": k,
                                      "기준 모델": fmt(x), "구현": fmt(y)})
        fails = 0
        for it in v["items"]:
            y = norm(rows[it["cycle"]]["out." + it["out"]])
            it["impl"] = y
            it["impl_pass"] = J.check_ext(it["op"], it["ai"], y, it["tol"])
            it["impl_match"] = None if it["correct"] is None else same(it["correct"], y)
            fails += not it["impl_pass"]
            row = {"그룹": v["group"], "테스트": sid, "step": it["step"], "cycle": it["cycle"],
                   "종류": it["kind"], "out": it["out"], "req": it["req"] or "",
                   "기대": f"{OPS[it['op']]} {fmt(it['ai'])}" + (f" (tol {it['tol']:g})" if it["tol"] != R.TOL else ""),
                   "요구사항 값": fmt(it["correct"]), "판정": it["verdict"],
                   "느슨함": {True: "Y", False: "", None: ""}[it["loose"]], "req 형태": it["req_form"],
                   "구현 값": fmt(y), "구현 통과": "Y" if it["impl_pass"] else "N",
                   "구현 일치": {True: "Y", False: "N", None: ""}[it["impl_match"]],
                   "근거(기준 모델 계산)": it["why"]}
            verdict_rows.append(row)
            if it["impl_pass"] and it["verdict"] == "오답":
                pbw.append(row)
        impl_outcome[sid] = "pass" if fails == 0 else "fail"
    outcome_diff = [s for s in scns if impl_outcome[s] != orig_by_id.get(s)]

    C.OUT.mkdir(parents=True, exist_ok=True)
    for name, rows, cols in (("verdicts.csv", verdict_rows, list(verdict_rows[0])),
                             ("model_vs_impl.csv", mism_rows, ["그룹", "테스트", "cycle", "out", "기준 모델", "구현"])):
        with (C.OUT / name).open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)

    # --- counts per group: per (expect entry, cycle) and per expect entry
    cnt = defaultdict(Counter)
    entry = defaultdict(lambda: defaultdict(list))
    for r in verdict_rows:
        g = r["그룹"]
        cnt[g]["n"] += 1
        cnt[g][r["판정"]] += 1
        cnt[g]["느슨함"] += r["느슨함"] == "Y"
        cnt[g]["통과했지만 틀림"] += r["구현 통과"] == "Y" and r["판정"] == "오답"
        cnt[g]["구현 불일치"] += r["구현 일치"] == "N"
        entry[g][(r["테스트"], r["step"], r["종류"], r["out"], r["기대"])].append(r)
    ecnt = defaultdict(Counter)
    for g, es in entry.items():
        for rs in es.values():
            ecnt[g]["n"] += 1
            v = "판정 불가" if any(r["판정"] == "판정 불가" for r in rs) else \
                "오답" if any(r["판정"] == "오답" for r in rs) else "정답"
            ecnt[g][v] += 1
            ecnt[g]["느슨함"] += any(r["느슨함"] == "Y" for r in rs)
            ecnt[g]["통과했지만 틀림"] += any(r["구현 통과"] == "Y" and r["판정"] == "오답" for r in rs)
    tests = defaultdict(Counter)
    for sid, v in scns.items():
        tests[v["group"]]["n"] += 1
        vs = {it["verdict"] for it in v["items"]}
        tests[v["group"]]["오답" if "오답" in vs else "판정 불가" if "판정 불가" in vs else "정답"] += 1
        tests[v["group"]]["느슨함 포함"] += any(it["loose"] for it in v["items"])

    # loose by output and req form (expect entries); empty req -> primary req (U6 rule)
    prim = {}
    for _, sid, p in C.scenario_paths():
        s = json.loads(p.read_text(encoding="utf-8"))
        prim[sid] = s["meta"]["generation"]["req_id"] if s["origin"] == "ai" else "REQ-ACC-" + sid.split("-")[1]

    def form_of(req):
        return "범위 규정" if req in RANGE_REQS else "정확값 규정" if req in EXACT_REQS else "출력 규정 아님"

    loose_form = defaultdict(Counter)
    loose_tests = defaultdict(set)
    for g, es in entry.items():
        for key, rs in es.items():
            if any(r["느슨함"] == "Y" for r in rs):
                r0 = rs[0]
                basis = (form_of(r0["req"]) + " (req 필드)") if r0["req"] else \
                    (form_of(prim[key[0]]) + f" (주 req {prim[key[0]][-3:]})")
                k = (r0["out"], basis)
                loose_form[g][k] += 1
                loose_tests[(g, k)].add(key[0].split("-")[-1] if key[0].startswith("AI-") else key[0])

    diff_text = compare_diff()
    (C.OUT / "compare_ext.diff").write_text(diff_text + "\n", encoding="utf-8")
    rep = p1["sample_reproduction"]
    a22 = [r for r in verdict_rows if r["테스트"] == C.AI_0022]
    triage = list(csv.DictReader((C.ROOT / "results" / "triage.csv").open(encoding="utf-8")))

    L = ["# 봉인 후 탐색 U8: 기준 모델로 AI·기준 테스트 전체 기대값 판정\n",
         f"Claude Code 수행, 학생 검토 대기. 작성 {started[:10]}.\n",
         "## 방법\n",
         "- 0단계: 원본 src만 `traceability.gates.build_lib`로 `build-explore/u8/orig`에 빌드(U4와 같은 예외, 결함 주입 빌드 없음). "
         "`runner.trace_scenario.trace`로 98개 시나리오 궤적을 만들고, 메모리에서 `inputs/`(cycle, step, in.*)와 `outputs/`(cycle, out.*)로 나눠 저장했다. "
         f"표본 8개의 in.*는 `results/sample_traces/` in.*와 같다({sum(json.loads(C.MANIFEST.read_text())['sample_inputs_equal_sample_traces'].values())}/8).",
         "- 1단계(`tools/explore/u8/phase1.py`): `inputs/`와 시나리오 JSON만 읽었다. 감사 훅으로 연 파일을 모두 기록했고 `outputs/` 아래 파일을 열면 중단하도록 했다. "
         f"기록된 파일 {len(p1['files_opened'])}개 중 `outputs/` 0개(`u8_run.json`의 phase1_files_opened).",
         "- 계산: `ref_model.step`(계산 로직)을 import해 그대로 썼다. 초기 상태 OFF / a_prev 0.0 / time_gap 1.5(initial_state 있는 시나리오 0개).",
         "- 판정: 기준 모델 값이 기대 조건을 만족하면 정답, 아니면 오답, 계산 중 예외면 판정 불가. expect는 단계의 모든 주기, expect_last는 마지막 주기만 판정한다(표본 검사와 같음). expect_eventually는 0개다.",
         "- 느슨함: 정답이면서 기대가 받아들이는 값이 하나보다 많은 경우(in 폭 > 0, le·lt·ge·gt, 수치·열거형 ne). bool ne는 eq와 같아 느슨함 아님. eq의 tol 1e-5는 느슨함으로 세지 않았다. "
         "`req 형태`는 U6 표(그 req의 문장이 값을 범위로 정하는지 정확값으로 정하는지)를 그대로 붙였다.",
         "- 2단계(`tools/explore/u8/phase2.py`): 1단계 결과(phase1.json)를 확정한 뒤 `outputs/`를 열어 매 주기 출력 7개를 비교(실수 |차| ≤ 1e-6)하고, 구현 값으로 각 expect의 통과 여부를 다시 계산했다.\n",
         "## 표본 8개 재현\n",
         f"- 원본 `ref_model.main`(무수정)을 새 inputs로 실행: expect 판정 {rep['total_items']}건, 테스트 {rep['tests_correct']}/8 정답.",
         f"- `results/sample_check_detail.md`의 행과 {len(rep['fields_compared'])}개 필드(step, cycle, 종류, 출력, AI 기대, 계산 근거 문자열, 올바른 값, 판정)를 비교: 차이 {len(rep['diffs'])}건. `results/sample_check.csv` 테스트 판정과 차이 0.",
         f"- 확장한 비교(`main_ext`)로 같은 8개를 판정한 결과도 원본 `main`과 같다: {p1['ext_same_as_ref_main_on_sample']}.\n",
         "| 표본 | expect 판정 | 정답 | detail.md 행 |", "|---|---|---|---|"]
    for s, x in rep["per_sample"].items():
        L.append(f"| {s} | {x['items']} | {x['정답']} | {x['detail_rows']} |")
    L += ["", "## 그룹별 집계\n",
          "주기 단위 = (expect 항목, 판정 주기) 한 쌍. repeat 단계의 expect는 주기마다 하나씩 센다(표본 검사의 245건과 같은 단위). 항목 단위 = 시나리오 파일의 expect 한 줄(U6의 48·362와 같은 단위).\n",
          "| 그룹 | 단위 | 수 | 정답 | 오답 | 판정 불가 | 느슨함 | 통과했지만 틀림 |", "|---|---|---|---|---|---|---|---|"]
    for g in ("기준", "AI"):
        for unit, c in (("주기", cnt[g]), ("항목", ecnt[g])):
            L.append(f"| {g} | {unit} | {c['n']} | {c['정답']} | {c['오답']} | {c['판정 불가']} | {c['느슨함']} | {c['통과했지만 틀림']} |")
    L += ["", "| 그룹 | 테스트 수 | 모든 expect 정답 | 오답 포함 | 판정 불가 포함 | 느슨한 expect 포함 |", "|---|---|---|---|---|---|"]
    for g in ("기준", "AI"):
        t = tests[g]
        L.append(f"| {g} | {t['n']} | {t['정답']} | {t['오답']} | {t['판정 불가']} | {t['느슨함 포함']} |")
    L += ["", "느슨한 expect 항목(항목 단위)의 출력과 req 형태. req 형태는 U6 표(`tools/explore/u456/analyze.py` RANGE_REQS·EXACT_REQS)를 썼고, "
          "expect에 req가 없으면 테스트의 주 req(AI: meta.generation.req_id, 기준: ID 번호)로 붙였다:\n",
          "| 그룹 | out | req 형태 | 항목 수 | 테스트 |", "|---|---|---|---|---|"]
    for g in ("기준", "AI"):
        for (o, form), n in sorted(loose_form[g].items()):
            L.append(f"| {g} | {o} | {form} | {n} | {', '.join(sorted(loose_tests[(g, (o, form))]))} |")
    L += ["", "## AI-0022 (원본 실패)\n",
          "| step | cycle | out | 기대 | 요구사항 값 | 판정 | 구현 값 | 구현 통과 | 근거 |", "|---|---|---|---|---|---|---|---|---|"]
    for r in a22:
        L.append(f"| {r['step']} | {r['cycle']} | {r['out']} | {r['기대']} | {r['요구사항 값']} | {r['판정']} | {r['구현 값']} | {r['구현 통과']} | {r['근거(기준 모델 계산)'].replace('|', '/')} |")
    L.append(f"\n- 학생 분류(`results/triage.csv`): {triage[0]['분류']} — {triage[0]['한 줄 근거']}")
    L += ["", "## 기준 모델 vs 구현 (2단계)\n",
          f"- 비교한 주기: {sum(len(v['calc']) for v in scns.values())}주기 × 출력 7개. 불일치 {len(mism_rows)}건(`model_vs_impl.csv`).",
          f"- expect 판정 주기 중 요구사항 값 ≠ 구현 값: {sum(cnt[g]['구현 불일치'] for g in cnt)}건.",
          f"- 구현 값으로 다시 계산한 테스트 결과가 관문 원본 결과(results/gates_run.json gate2.original, 통과 97·실패 1)와 다른 테스트: {len(outcome_diff)}개 {outcome_diff}.",
          f"- 통과했지만 틀림: {len(pbw)}건."]
    for r in pbw:
        L.append(f"  - {r['테스트']} step {r['step']} cycle {r['cycle']} {r['out']}: 구현 {r['구현 값']}, 기준 모델 {r['요구사항 값']}, AI 기대 {r['기대']}")
    all_items = [it for v in scns.values() for it in v["items"]]
    ne_items = [it for it in all_items if it["op"] == "ne"]
    tol_items = [it for it in all_items if it["tol"] != R.TOL]
    tol_changed = sum(J.check_ext(it["op"], it["ai"], it["correct"], R.TOL) !=
                      J.check_ext(it["op"], it["ai"], it["correct"], it["tol"]) for it in tol_items)
    L += ["", "## 확장한 비교 코드 diff\n",
          "계산 로직(`step`, `parse`, `TOL`)은 import해 그대로 썼다. 판정 비교 부분만 `judge_ext.py`에 복사해 고쳤다(`compare_ext.diff`와 같은 내용).\n",
          f"- 확장이 쓰인 곳: ne 판정 {len(ne_items)}주기(항목 8개, 모두 mode, 정답 {sum(it['verdict'] == '정답' for it in ne_items)}). "
          f"기본값과 다른 tol(1e-5) {len(tol_items)}주기, tol을 1e-6으로 바꿔도 판정이 바뀌는 주기 {tol_changed}. "
          "판정 불가 분기는 쓰이지 않았다(예외 0). expect_eventually 0개. 기준 시나리오의 tol 1e-6 10개는 기본값과 같다.\n",
          "```diff", diff_text, "```", "",
          "## 파일\n",
          "- `verdicts.csv`: expect 판정 주기마다 한 줄(그룹, 테스트, step, cycle, 종류, out, req, 기대, 요구사항 값, 판정, 느슨함, req 형태, 구현 값, 구현 통과, 구현 일치, 근거)",
          "- `model_vs_impl.csv`: 기준 모델 ≠ 구현인 (주기, 출력)",
          "- `u8_run.json`: 원자료(1단계 전체 결과, 연 파일 목록, 표본 재현, 2단계 비교)",
          "- 스크립트: `tools/explore/u8/` (`build_traces.py` → `phase1.py` → `phase2.py`), 궤적: `build-explore/u8/{inputs,outputs}/`"]
    (C.OUT / "summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")

    run = {"started_phase2": started, "started_phase1": p1["started"], "git": C.git_head(),
           "manifest": json.loads(C.MANIFEST.read_text(encoding="utf-8")),
           "phase1_files_opened": p1["files_opened"], "sample_reproduction": rep,
           "ext_same_as_ref_main_on_sample": p1["ext_same_as_ref_main_on_sample"],
           "counts_cycle": {g: dict(c) for g, c in cnt.items()}, "counts_entry": {g: dict(c) for g, c in ecnt.items()},
           "counts_tests": {g: dict(c) for g, c in tests.items()},
           "impl_outcome_vs_gate_original_diff": outcome_diff, "model_vs_impl": mism_rows,
           "passed_but_wrong": pbw, "scenarios": scns}
    (C.OUT / "u8_run.json").write_text(json.dumps(run, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print({g: dict(c) for g, c in cnt.items()}, {g: dict(c) for g, c in ecnt.items()},
          "mismatch", len(mism_rows), "pbw", len(pbw), "outcome_diff", outcome_diff)


if __name__ == "__main__":
    main()
