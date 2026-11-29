"""Post-seal exploration U4 (check density), U5 (tests that killed no mutant), U6 (expect forms).

    python3 tools/explore/u456/analyze.py

Inputs (read only):
  tests/baseline/acc/scenarios/*.json            baseline (38)
  gen/runs/20261126T152900Z-856565/scenarios     AI (60, AI-...-0022 flagged, included)
  results/mutants.csv                            status, targets, tests_run_*, killed_by_*
  results/gates_run.json                         gate2.original (outcome on the original build)
  results/gate1_review.csv                       gate-1 false-positive review
  requirements/requirements.yaml                 requirement texts (U6 range / exact classes)

Execution: none of the mutants is run and no verdict is recomputed for the record. The ONLY
execution is the original library (src/ built by traceability.gates.build_lib into
build-explore/u456/orig, like gate 2; build/ is untouched) to get the per-cycle trajectory the
U2 main-event rules need (tools/explore/u2/common.py: trajectory, EVENT_RULES, main_event,
reused as is). Cycle counts follow the runner's step semantics (repeat default 1; expect on
every cycle of the step, expect_last on its last cycle, expect_eventually on every cycle).

Writes results/explore/u456/{u4_density.csv, u5_zero_kill.csv, u6_expect_forms.csv,
summary.md, u456_run.json}.
"""
from __future__ import annotations

import csv
import json
import statistics
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools" / "explore" / "u2"))
import common as u2  # noqa: E402  (tools/explore/u2/common.py)

from runner.scenario_runner import WHERES, load_scenario  # noqa: E402
from traceability.gates import build_lib  # noqa: E402

RUN_ID = "20261126T152900Z-856565"
BASE_DIR = ROOT / "tests" / "baseline" / "acc" / "scenarios"
AI_DIR = ROOT / "gen" / "runs" / RUN_ID / "scenarios"
MUTANTS_CSV = ROOT / "results" / "mutants.csv"
GATES_RUN = ROOT / "results" / "gates_run.json"
GATE1_REVIEW = ROOT / "results" / "gate1_review.csv"
BUILD = ROOT / "build-explore" / "u456"
OUT = ROOT / "results" / "explore" / "u456"

AI_0022 = f"AI-{RUN_ID}-0022"
SAMPLE_RANGE = [f"AI-{RUN_ID}-{n}" for n in ("0021", "0036", "0041", "0056")]  # sample check
TARGET_REQS = u2.TARGET_REQS
REAL_OUTS = ("target_accel", "time_gap")
OPS = ("eq", "ne", "lt", "le", "gt", "ge", "in")
RANGE_OPS = ("in", "le", "lt", "ge", "gt")
FORM_COLS = ["eq", "in", "le", "lt", "ge", "gt", "other"]

# Requirements whose text fixes a real output (target_accel / time_gap) by a range or an
# inequality, vs. by an exact value (requirements.yaml texts, checked by hand):
#   range: 011 (target_accel <= 0.0), 020 (<= 0.0), 023 (<= A_max), 024 (>= -D_max),
#          025 (target_accel in I; exact clamp only when I is empty), 036 (>= min(a_prev, 0))
#   exact: 009 (= 0.0), 017 / 035 (time_gap =), 022 (a_k =), 026 (= 0.0), 027 (a_k =),
#          028 (= 0.0), 029 (= 0.0), 034 (a_k =)
RANGE_REQS = {f"REQ-ACC-{n}" for n in ("011", "020", "023", "024", "025", "036")}
EXACT_REQS = {f"REQ-ACC-{n}" for n in ("009", "017", "022", "026", "027", "028", "029", "034", "035")}


def short(tid: str) -> str:
    return tid.split("-")[-1] if tid.startswith("AI-") else tid


def op_of(chk: dict) -> str:
    return next(k for k in OPS if k in chk)


def form_of(chk: dict) -> str:
    op = op_of(chk)
    return op if op in FORM_COLS else "other"


def primary_req(scn: dict) -> str:
    if scn["origin"] == "ai":
        return scn["meta"]["generation"]["req_id"]
    return "REQ-ACC-" + scn["id"].split("-")[1]


def load_all() -> list[tuple[str, Path, dict]]:
    out = [("base", p, load_scenario(p)) for p in sorted(BASE_DIR.glob("*.json"))]
    out += [("ai", p, load_scenario(p)) for p in sorted(AI_DIR.glob("*.json"))]
    return out


def checks(scn: dict):
    """(step, where, check) for every check item in the scenario file."""
    for i, st in enumerate(scn["steps"]):
        for w in WHERES:
            for chk in st.get(w) or []:
                yield i, w, chk


def git_head() -> str:
    r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    d = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True)
    return r.stdout.strip() + (" (dirty)" if d.stdout.strip() else "")


def stats(xs: list[float]) -> tuple:
    if not xs:
        return ("", "", "", 0)
    return (sum(xs), round(statistics.mean(xs), 3), statistics.median(xs), len(xs))


# ---- U4 --------------------------------------------------------------------------

def u4_row(group: str, scn: dict, traj: list[dict], orig_outcome: str) -> dict:
    cyc_expect, cyc_mode, n_eval = Counter(), Counter(), 0
    cycle = 0
    for i, st in enumerate(scn["steps"]):
        rep = st.get("repeat", 1)
        for r in range(rep):
            any_chk = mode_chk = False
            for w in WHERES:
                if w == "expect_last" and r != rep - 1:
                    continue
                for chk in st.get(w) or []:
                    n_eval += 1
                    any_chk = True
                    mode_chk |= chk["out"] == "mode"
            cyc_expect[cycle] = any_chk
            cyc_mode[cycle] = mode_chk
            cycle += 1
    total = cycle
    assert total == len(traj), scn["id"]
    items = list(checks(scn))
    verifies = set(scn["verifies"])
    req_out = sum(1 for _, _, c in items if c.get("req") and c["req"] not in verifies)
    req_empty = sum(1 for _, _, c in items if not c.get("req"))

    ev_req = primary_req(scn)
    if ev_req not in u2.EVENT_RULES:
        ev, rule, status = None, "", "판정 불가(규칙 없음)"
    else:
        ev, rule = u2.main_event(ev_req, traj)
        status = "판정 불가(사건 없음)" if ev is None else "판정 불가(사건 전 주기 0)" if ev == 0 else "ok"
    pre = list(range(ev)) if status == "ok" else []
    pre_mode = sum(cyc_mode[c] for c in pre)
    return {
        "group": group, "test_id": scn["id"], "short": short(scn["id"]), "req": ev_req,
        "verifies": " ".join(scn["verifies"]), "title": scn["title"],
        "flag": "AI-0022(원본 fail)" if scn["id"] == AI_0022 else "",
        "orig_outcome": orig_outcome, "steps": len(scn["steps"]), "cycles": total,
        "cycles_with_expect": sum(cyc_expect.values()), "cycles_with_mode_expect": sum(cyc_mode.values()),
        "expect_items": len(items), "expect_item_cycle_evals": n_eval,
        "expect_items_expect": sum(w == "expect" for _, w, _ in items),
        "expect_items_expect_last": sum(w == "expect_last" for _, w, _ in items),
        "expect_items_eventually": sum(w == "expect_eventually" for _, w, _ in items),
        "event_req": ev_req, "event_cycle": "" if ev is None else ev, "event_rule": rule,
        "event_status": status, "pre_cycles": len(pre) if status == "ok" else "",
        "pre_cycles_with_mode_expect": pre_mode if status == "ok" else "",
        "pre_mode_ratio": round(pre_mode / len(pre), 4) if status == "ok" else status,
        "req_outside_verifies": req_out, "req_empty": req_empty,
        "traj_all_checks_ok": all(ch["ok"] for row in traj for ch in row["checks"]),
    }


# ---- U5 --------------------------------------------------------------------------

def kill_ids(cell: str) -> set[str]:
    return {tok.split("(")[0] for tok in cell.split()}


def u5_rows(scns, mutants, eligible: set[str], g1_review: dict, u4: dict) -> tuple[list[dict], dict]:
    ran = [m for m in mutants if m["status"] == "ran"]
    killers = {m["id"]: kill_ids(m["killed_by_base"]) | kill_ids(m["killed_by_ai"]) for m in ran}
    elig_scn = {s["id"]: (g, s) for g, p, s in scns if str(p) in eligible}
    # check: recomputed "tests run per mutant" == tests_run_* of mutants.csv
    mismatch = []
    for m in ran:
        tg = set(m["targets"].split())
        for g in ("base", "ai"):
            n = sum(1 for gg, s in elig_scn.values() if gg == g and set(s["verifies"]) & tg)
            if n != int(m[f"tests_run_{g}"]):
                mismatch.append((m["id"], g, n, m[f"tests_run_{g}"]))
    rows = []
    for g, p, s in scns:
        tid = s["id"]
        vs = set(s["verifies"])
        run_on = [m for m in ran if vs & set(m["targets"].split())]
        is_elig = str(p) in eligible
        killed = [m["id"] for m in run_on if tid in killers[m["id"]]] if is_elig else []
        if not is_elig:
            cat = "제외(원본 통과 아님)"
        elif not run_on:
            cat = "판정 불가(실행된 결함 주입 0)"
        else:
            n = len(killed)
            cat = "0" if n == 0 else "1" if n == 1 else "2~4" if n <= 4 else "5 이상"
        others_same = others_any = None
        if is_elig and run_on:
            def others(groups):
                hit = 0
                for m in run_on:
                    ks = {k for k in killers[m["id"]] if k != tid and elig_scn.get(k, ("", None))[0] in groups}
                    hit += bool(ks)
                return hit
            others_same = others({g})
            others_any = others({"base", "ai"})
        real = [c for _, _, c in checks(s) if c["out"] in REAL_OUTS]
        all_items = [c for _, _, c in checks(s)]
        rows.append({
            "group": g, "test_id": tid, "short": short(tid), "req": primary_req(s),
            "verifies": " ".join(s["verifies"]), "title": s["title"],
            "flag": "AI-0022(원본 fail)" if tid == AI_0022 else "",
            "eligible": is_elig, "mutants_run": len(run_on), "mutants_killed": len(killed),
            "killed_ids": " ".join(killed), "category": cat,
            "gate1_review": g1_review.get(tid, ""),
            "only_range_all": bool(all_items) and all(op_of(c) in RANGE_OPS for c in all_items),
            "real_out_items": len(real),
            "real_out_only_range": bool(real) and all(op_of(c) in RANGE_OPS for c in real),
            "others_same_group_killed": "" if others_same is None else f"{others_same}/{len(run_on)}",
            "others_same_group_all": "" if others_same is None else others_same == len(run_on),
            "others_any_group_killed": "" if others_any is None else f"{others_any}/{len(run_on)}",
            "others_any_group_all": "" if others_any is None else others_any == len(run_on),
            "pre_mode_ratio": u4[tid]["pre_mode_ratio"],
        })
    return rows, {"tests_run_mismatch": mismatch}


# ---- U6 --------------------------------------------------------------------------

def basis_class(req: str | None) -> str:
    if not req:
        return "req 없음"
    if req in RANGE_REQS:
        return "범위 규정"
    if req in EXACT_REQS:
        return "정확값 규정"
    return "출력 규정 아님"


def u6_rows(scns) -> list[dict]:
    rows = []
    for g, _, s in scns:
        prim = primary_req(s)
        for i, w, c in checks(s):
            op = op_of(c)
            real = c["out"] in REAL_OUTS
            req = c.get("req") or ""
            rows.append({
                "group": g, "test_id": s["id"], "short": short(s["id"]), "primary_req": prim,
                "step": i, "where": w, "out": c["out"], "form": form_of(c), "op": op,
                "value": json.dumps(c[op]), "tol": c.get("tol", ""), "req": req,
                "req_in_verifies": "" if not req else req in s["verifies"],
                "is_range": op in RANGE_OPS,
                "basis_req_field": basis_class(req) if real else "",
                "basis_primary_req": basis_class(prim) if real else "",
                "range_but_exact_req": real and op in RANGE_OPS and basis_class(req) == "정확값 규정",
                "range_req_empty_primary_exact": real and op in RANGE_OPS and not req and basis_class(prim) == "정확값 규정",
                "sample_range_flag": s["id"] in SAMPLE_RANGE,
                "flag": "AI-0022(원본 fail)" if s["id"] == AI_0022 else "",
                "note": c.get("note", ""),
            })
    return rows


# ---- output ----------------------------------------------------------------------

def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def md_table(head: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    return "\n".join(out)


def main() -> int:
    t0 = time.perf_counter()
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    OUT.mkdir(parents=True, exist_ok=True)
    scns = load_all()
    gates = json.loads(GATES_RUN.read_text(encoding="utf-8"))["gate2"]
    original, eligible = gates["original"], set(gates["eligible"])
    with MUTANTS_CSV.open(encoding="utf-8") as f:
        mutants = list(csv.DictReader(f))
    with GATE1_REVIEW.open(encoding="utf-8") as f:
        g1_review = {r["test_id"]: r["관문1 판정"] for r in csv.DictReader(f)}

    lib, err = build_lib(u2.u1.target_build(), BUILD / "orig")
    if lib is None:
        raise SystemExit(f"original build failed:\n{err}")

    # U4
    u4 = []
    for g, p, s in scns:
        traj = u2.trajectory(s, lib)
        u4.append(u4_row(g, s, traj, original.get(str(p), "")))
    u4_by = {r["test_id"]: r for r in u4}
    outcome_mismatch = [r["test_id"] for r in u4
                        if (r["orig_outcome"] == "pass") != r["traj_all_checks_ok"]]
    write_csv(OUT / "u4_density.csv", u4)

    # U5
    u5, u5_checks = u5_rows(scns, mutants, eligible, g1_review, u4_by)
    write_csv(OUT / "u5_zero_kill.csv", u5)

    # U6
    u6 = u6_rows(scns)
    write_csv(OUT / "u6_expect_forms.csv", u6)

    md = render(u4, u5, u6, outcome_mismatch, u5_checks)
    (OUT / "summary.md").write_text(md, encoding="utf-8")
    run = {"started": started, "git_head": git_head(), "seconds": round(time.perf_counter() - t0, 2),
           "inputs": {"baseline": str(BASE_DIR.relative_to(ROOT)), "ai": str(AI_DIR.relative_to(ROOT)),
                      "mutants": str(MUTANTS_CSV.relative_to(ROOT)), "gates_run": str(GATES_RUN.relative_to(ROOT)),
                      "gate1_review": str(GATE1_REVIEW.relative_to(ROOT))},
           "execution": "original library only (build-explore/u456/orig), for U2 main-event trajectories",
           "event_rules": {k: [v[0], v[2]] for k, v in u2.EVENT_RULES.items()},
           "range_reqs": sorted(RANGE_REQS), "exact_reqs": sorted(EXACT_REQS),
           "checks": {"trajectory_vs_gate2_original_outcome_mismatch": outcome_mismatch, **u5_checks},
           "counts": {"base": sum(g == "base" for g, _, _ in scns), "ai": sum(g == "ai" for g, _, _ in scns)}}
    (OUT / "u456_run.json").write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding="utf-8")
    print(md)
    return 0


def render(u4, u5, u6, outcome_mismatch, u5_checks) -> str:
    L = ["# U4·U5·U6 (봉인 후 탐색)", "",
         f"생성: tools/explore/u456/analyze.py. git HEAD {git_head()}. 실행은 원본 라이브러리 궤적(U2 주 사건 규칙용)뿐, 결함 주입 실행·판정 재계산 없음.",
         f"검사: 궤적의 모든 expect 참 ⇔ gates_run.json 원본 pass 불일치 {len(outcome_mismatch)}건 {outcome_mismatch}; "
         f"테스트별 실행 결함 주입 재계산 vs mutants.csv tests_run 불일치 {len(u5_checks['tests_run_mismatch'])}건.",
         "AI-0022(원본 fail)는 U4·U6에 포함, U5에서는 원본 통과 아님으로 제외.", ""]

    # ---- U4
    L += ["## U4 검사 밀도", "",
          "주기: runner 의미(repeat 기본 1). expect 있는 주기 = expect(모든 주기) 또는 expect_last(마지막 주기)가 하나라도 있는 주기. expect_eventually 사용 0건.",
          "expect 항목 = 파일의 조건 항목 수(expect + expect_last). 주 사건 = U2 EVENT_RULES, 사건 요구사항 = 대표 요구사항(기준: ID, AI: meta.generation.req_id).", ""]
    cols = [("cycles", "총 주기"), ("cycles_with_expect", "expect 있는 주기"),
            ("cycles_with_mode_expect", "mode expect 주기"), ("expect_items", "expect 항목")]
    rows = []
    for g in ("base", "ai"):
        rs = [r for r in u4 if r["group"] == g]
        for k, name in cols:
            s, m, md_, n = stats([r[k] for r in rs])
            rows.append([g, name, n, s, m, md_])
        ratios = [r["pre_mode_ratio"] for r in rs if r["event_status"] == "ok"]
        s, m, md_, n = stats(ratios)
        rows.append([g, "주 사건 전 mode expect 비율(판정 가능)", n, round(s, 3) if ratios else "", m, md_])
        pre = sum(r["pre_cycles"] for r in rs if r["event_status"] == "ok")
        prem = sum(r["pre_cycles_with_mode_expect"] for r in rs if r["event_status"] == "ok")
        rows.append([g, "주 사건 전 주기 합계 / mode expect 있는 것", n, f"{pre} / {prem}", round(prem / pre, 4) if pre else "", ""])
        rows.append([g, "expect 있는 주기 / 총 주기 (합계 비)", len(rs),
                     f"{sum(r['cycles_with_expect'] for r in rs)} / {sum(r['cycles'] for r in rs)}",
                     round(sum(r['cycles_with_expect'] for r in rs) / sum(r['cycles'] for r in rs), 4), ""])
        rows.append([g, "mode expect 주기 / 총 주기 (합계 비)", len(rs),
                     f"{sum(r['cycles_with_mode_expect'] for r in rs)} / {sum(r['cycles'] for r in rs)}",
                     round(sum(r['cycles_with_mode_expect'] for r in rs) / sum(r['cycles'] for r in rs), 4), ""])
    L += [md_table(["그룹", "항목", "n", "합계", "평균", "중앙값"], rows), ""]

    st = Counter((r["group"], r["event_status"]) for r in u4)
    L += ["주 사건 판정 상태: " + ", ".join(f"{g} {s} {n}" for (g, s), n in sorted(st.items()))]
    kind = Counter((r["group"], r["event_rule"].split(":")[0]) for r in u4 if r["event_status"] == "ok")
    L += ["판정 가능한 것의 규칙 종류: " + ", ".join(f"{g} {k} {n}" for (g, k), n in sorted(kind.items())), ""]

    rows = []
    for req in TARGET_REQS:
        line = [req[-3:]]
        for g in ("base", "ai"):
            rs = [r for r in u4 if r["group"] == g and r["req"] == req]
            ok = [r["pre_mode_ratio"] for r in rs if r["event_status"] == "ok"]
            line += [len(rs)] + [round(statistics.mean(r[k] for r in rs), 2) if rs else "" for k, _ in cols]
            line += [f"{round(statistics.mean(ok), 3)} ({len(ok)})" if ok else
                     (Counter(r["event_status"] for r in rs).most_common(1)[0][0] if rs else "")]
        rows.append(line)
    head = ["req"] + [f"{g} {h}" for g in ("기준", "AI") for h in ("n", "주기", "expect 주기", "mode 주기", "항목", "사건 전 mode 비율(n)")]
    L += ["### 요구사항별 평균 (대표 요구사항 기준)", "", md_table(head, rows), ""]

    for g in ("base", "ai"):
        rs = [r for r in u4 if r["group"] == g]
        L += [f"{g}: expect 항목 {sum(r['expect_items'] for r in rs)}, req 필드가 verifies 밖 "
              f"{sum(r['req_outside_verifies'] for r in rs)}, req 필드 비어 있음 {sum(r['req_empty'] for r in rs)}"]
    out_reqs = Counter(c["req"] for c in u6 if c["group"] == "ai" and c["req_in_verifies"] is False)
    L += ["", "AI의 verifies 밖 req 값별: " + ", ".join(f"{k[-3:]} {v}" for k, v in sorted(out_reqs.items())), ""]

    # ---- U5
    L += ["## U5 결함 주입을 하나도 못 잡은 테스트", "",
          "protocol.md 5절 RQ2: \"관문 ① 실패 수, 관문 ②에서 변이체를 하나도 못 죽인 테스트 수를 함께 보고한다.\"",
          "대상: gates_run.json 원본 pass(eligible)이고, verifies ∩ targets ≠ ∅ 인 status=ran 결함 주입(관문 ②의 실행 규칙)이 1개 이상. "
          "잡은 수 = 그 결함 주입 중 killed_by_base/killed_by_ai에 이 테스트가 있는 수.", ""]
    rows = []
    for g in ("base", "ai"):
        c = Counter(r["category"] for r in u5 if r["group"] == g)
        rows.append([g, sum(1 for r in u5 if r["group"] == g)] +
                    [c.get(k, 0) for k in ("0", "1", "2~4", "5 이상", "판정 불가(실행된 결함 주입 0)", "제외(원본 통과 아님)")])
    L += [md_table(["그룹", "전체", "0", "1", "2~4", "5 이상", "판정 불가(결함 주입 0)", "제외(원본 통과 아님)"], rows), ""]
    und = [r for r in u5 if r["category"].startswith("판정 불가")]
    L += ["판정 불가: " + ", ".join(f"{r['short']}({r['verifies'].replace('REQ-ACC-', '')})" for r in und), ""]
    exc = [r for r in u5 if r["category"].startswith("제외")]
    L += ["제외: " + ", ".join(f"{r['short']}" for r in exc), ""]
    zero = [r for r in u5 if r["category"] == "0"]
    rows = [[r["group"], r["short"], r["verifies"].replace("REQ-ACC-", ""), r["title"], r["mutants_run"],
             r["gate1_review"] or "-", "예" if r["only_range_all"] else "아니오",
             f"{'예' if r['real_out_only_range'] else '아니오'} ({r['real_out_items']})",
             f"{r['others_same_group_killed']} {'예' if r['others_same_group_all'] else '아니오'}",
             f"{r['others_any_group_killed']} {'예' if r['others_any_group_all'] else '아니오'}"] for r in zero]
    L += ["### 0개인 테스트", "",
          "범위만(전체) = 모든 expect가 in/le/lt/ge/gt. 범위만(실수) = target_accel·time_gap expect가 모두 범위(괄호: 그 항목 수, 0이면 아니오). "
          "다른 테스트 = 이 테스트에서 실행된 결함 주입 중 같은 그룹(또는 두 그룹)의 다른 테스트가 잡은 수.", "",
          md_table(["그룹", "테스트", "verifies", "제목", "실행 결함 주입", "관문 ① 검토", "범위만(전체)", "범위만(실수)",
                    "같은 그룹 다른 테스트가 잡음(전부?)", "두 그룹 다른 테스트가 잡음(전부?)"], rows), ""]

    # ---- U6
    L += ["## U6 기대 형태", "", "형태: eq / in / le / lt / ge / gt / 그 밖(ne). expect + expect_last 항목 전부.", ""]
    outs = sorted({r["out"] for r in u6}, key=lambda o: u2.OUT_FIELDS.index(o))
    rows = []
    for g in ("base", "ai"):
        for o in outs:
            c = Counter(r["form"] for r in u6 if r["group"] == g and r["out"] == o)
            if c:
                rows.append([g, o] + [c.get(k, 0) for k in FORM_COLS] + [sum(c.values())])
        c = Counter(r["form"] for r in u6 if r["group"] == g)
        rows.append([g, "합계"] + [c.get(k, 0) for k in FORM_COLS] + [sum(c.values())])
    L += [md_table(["그룹", "out", *FORM_COLS, "계"], rows), ""]
    for g in ("base", "ai"):
        tol = Counter(str(r["tol"]) for r in u6 if r["group"] == g and r["tol"] != "")
        L += [f"{g}: tol 지정 항목 {sum(tol.values())} ({dict(tol)})"]
    L += [""]

    rows = []
    for g in ("base", "ai"):
        n = len({r["test_id"] for r in u6 if r["group"] == g} | {r["test_id"] for r in u4 if r["group"] == g})
        line = [g, n]
        for o in (*REAL_OUTS, "target_accel 또는 time_gap"):
            outs_ = REAL_OUTS if o.endswith("time_gap") and " " in o else (o,)
            has = {r["test_id"] for r in u6 if r["group"] == g and r["out"] in outs_}
            rng = {r["test_id"] for r in u6 if r["group"] == g and r["out"] in outs_ and r["is_range"]}
            line += [f"{len(rng)} / {len(has)}"]
        rows.append(line)
    L += ["### 실수 출력 범위 기대가 하나라도 있는 시나리오 수 (범위 있음 / 그 출력 expect 있음)", "",
          md_table(["그룹", "시나리오", "target_accel", "time_gap", "둘 중 하나"], rows), ""]

    rows = []
    real = [r for r in u6 if r["out"] in REAL_OUTS]
    for g in ("base", "ai"):
        for basis in ("범위 규정", "정확값 규정", "출력 규정 아님", "req 없음"):
            rs = [r for r in real if r["group"] == g and r["basis_req_field"] == basis]
            if not rs:
                continue
            rng = [r for r in rs if r["is_range"]]
            reqs = Counter(r["req"][-3:] if r["req"] else "-" for r in rng)
            rows.append([g, basis, len(rs), len(rng), len(rs) - len(rng),
                         ", ".join(f"{k} {v}" for k, v in sorted(reqs.items())) or "-"])
    L += ["### 실수 출력 expect의 근거 요구사항(req 필드) 분류", "",
          "범위 규정 = " + ", ".join(sorted(x[-3:] for x in RANGE_REQS)) + " / 정확값 규정 = " +
          ", ".join(sorted(x[-3:] for x in EXACT_REQS)) + " (requirements.yaml 문장 기준; 025는 I가 비면 정확값)", "",
          md_table(["그룹", "req 필드 근거", "항목", "범위 기대", "정확(eq·ne)", "범위 기대의 req"], rows), ""]

    rows = []
    for g in ("base", "ai"):
        for basis in ("범위 규정", "정확값 규정", "출력 규정 아님"):
            rs = [r for r in real if r["group"] == g and r["basis_req_field"] == "req 없음" and r["basis_primary_req"] == basis]
            if rs:
                rng = [r for r in rs if r["is_range"]]
                rows.append([g, basis, len(rs), len(rng), ", ".join(sorted({r["short"] for r in rng})) or "-"])
    L += ["req 필드가 없는 실수 출력 expect를 대표 요구사항으로 분류:", "",
          md_table(["그룹", "대표 요구사항 근거", "항목", "범위 기대", "범위 기대 시나리오"], rows), ""]
    for g in ("base", "ai"):
        a = sum(r["range_but_exact_req"] for r in real if r["group"] == g)
        b = sum(r["range_req_empty_primary_exact"] for r in real if r["group"] == g)
        L += [f"{g}: 요구사항(req 필드)이 정확값을 정하는데 범위 기대 {a}건; req 없음 + 대표 요구사항 정확값 + 범위 기대 {b}건"]
    L += [""]
    rows = [[r["group"], r["short"], r["step"], r["where"], f"{r['op']} {r['value']}", r["req"][-3:] or "-",
             r["primary_req"][-3:], "req 필드" if r["range_but_exact_req"] else "대표 요구사항", r["flag"] or "-"]
            for r in real if r["range_but_exact_req"] or r["range_req_empty_primary_exact"]]
    L += ["정확값 규정인데 범위 기대인 항목:", "",
          md_table(["그룹", "테스트", "step", "where", "기대", "req", "대표 req", "분류 근거", "표시"], rows), ""]

    rows = []
    for tid in SAMPLE_RANGE:
        rs = [r for r in u6 if r["test_id"] == tid]
        rr = [r for r in rs if r["out"] in REAL_OUTS]
        forms = Counter(r["form"] for r in rr)
        desc = "; ".join(f"{r['op']} {r['value']} req={r['req'][-3:] or '-'}({r['basis_req_field']})" for r in rr if r["is_range"])
        z = next(x for x in u5 if x["test_id"] == tid)
        rows.append([short(tid), next(x for x in u4 if x["test_id"] == tid)["verifies"].replace("REQ-ACC-", ""),
                     len(rs), len(rr), dict(forms), desc, z["category"]])
    L += ["### 표본 검사 범위 기대 4개", "",
          md_table(["테스트", "verifies", "expect 항목", "실수 출력 항목", "실수 출력 형태", "범위 기대(값, req, 근거 분류)", "U5 잡은 수 구간"], rows), ""]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    raise SystemExit(main())
