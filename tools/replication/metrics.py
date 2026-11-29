"""U22 metrics M1..M10, reference values, and hypothesis verdicts (docs/protocol-replication.md 5, 5-1, 6, 8).

    .venv/bin/python tools/replication/metrics.py

Run after, for K = 0..3:  m7_u8.py K traces|phase1|phase2,  m8_u456.py K,  ref_u3.py K.

Inputs (read only)
  R0: results/{summary,mutants,gate1}.csv, results/gates_run.json, results/generation/<pilot>.csv,
      gen/runs/<pilot>/; R1..R3: results/replication/run-K/ and gen/runs/<round.json run_id>/.
  Baseline scores: results/summary.csv (fixed). AI-only 18: results/explore/u2/ai_only_causes.csv.
  Equivalent 8: results/explore/u1/equivalence.csv.
  Tool outputs: build-replication/metrics/{u8,u456,u3}/r<K>/ (tools under tools/explore/ unchanged).

[0] positive control on R0 runs first; on any difference nothing is written and the exit code is 1.
Writes results/replication/metrics/{summary.md, metrics.json, r<K>/*.csv}.
"""
from __future__ import annotations

import csv
import filecmp
import json
import shutil
import sys
from collections import Counter
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rep_common as RC  # noqa: E402

U3 = RC.load_module("u3_analyze", RC.EXPLORE / "u3" / "analyze.py")   # killers, frac (unchanged)

ROOT = RC.ROOT
REQS = RC.TARGET_REQS
H1_REQS = ["REQ-ACC-004", "REQ-ACC-007", "REQ-ACC-016", "REQ-ACC-027", "REQ-ACC-031"]
H2_REQS = ["REQ-ACC-005", "REQ-ACC-025"]
H4_IDS = ["M0089", "M0113", "M0114", "M0115", "M0117", "M0151", "M0155", "M0158"]
M5_IDS = ["M0044", "M0146"]
M3_EXCLUDE = "REQ-ACC-023"


def read_csv(p: Path) -> list[dict]:
    with p.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(p: Path, rows: list[dict], fields: list[str] | None = None) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    fields = fields or (list(rows[0]) if rows else ["(empty)"])
    with p.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows({k: ("" if v is None else v) for k, v in r.items()} for r in rows)


def fnum(s):
    return None if s in ("", None) else float(s)


def short(tid: str) -> str:
    return tid.split("-")[-1] if tid.startswith("AI-") else tid


def ids_in(cell: str) -> list[str]:
    return [t.split("(")[0] for t in cell.split()]


PILOT_SUMMARY = {r["req_id"]: r for r in read_csv(ROOT / "results" / "summary.csv")}
AI_ONLY_18 = sorted({r["id"] for r in read_csv(ROOT / "results" / "explore" / "u2" / "ai_only_causes.csv")})
EQUIV = sorted({r["id"] for r in read_csv(ROOT / "results" / "explore" / "u1" / "equivalence.csv")})


# ---- per-run computation -----------------------------------------------------------

def u3_rows(run: RC.Run, mutants: list[dict], gate1: list[dict]) -> list[dict]:
    """tools/explore/u3/analyze.py [1] per-requirement rows (same formulas, U3.killers / U3.frac).
    A requirement whose candidate pool has fewer tests than k has no combination: n/a (5-1)."""
    ms_all = [dict(m) for m in mutants if m["status"] == "ran"]
    for m in ms_all:
        m["_targets"] = set(m["targets"].split())
        m["_kill"] = U3.killers(m["killed_by_base"]) | U3.killers(m["killed_by_ai"])
    gen = json.loads((run.gen_dir / "results.json").read_text(encoding="utf-8"))["records"]
    failed = {r["test_id"] for r in gate1 if r["scenario_outcome"] != "pass"}
    linked = {(g, q): sorted({r["test_id"] for r in gate1 if r["group"] == g and r["req_id"] == q
                              and r["test_id"] not in failed}) for g in ("base", "ai") for q in REQS}
    generated = {q: sorted(r["test_id"] for r in gen if r["req_id"] == q and r["outcome"] == "pass"
                           and r["test_id"] not in failed) for q in REQS}

    def ms_for(q, drop=frozenset()):
        return [m for m in ms_all if q in m["_targets"] and m["id"] not in drop]

    def killed(ms, tests):
        s = set(tests)
        return sum(bool(m["_kill"] & s) for m in ms)

    out = []
    for q in REQS:
        ms, ms_ne = ms_for(q), ms_for(q, set(EQUIV))
        base = linked[("base", q)]
        k = len(base)
        b_k, b_k_ne = killed(ms, base), killed(ms_ne, base)
        for name, cand in (("A", generated), ("B", {q2: linked[("ai", q2)] for q2 in REQS})):
            pool = cand[q]
            rows = []
            for c in combinations(pool, k):
                rows.append((killed(ms, c), killed(ms_ne, c), killed(ms, set(base) | set(c)) == len(ms) and bool(ms)))
            n, nm, nne = len(rows), len(ms), len(ms_ne)
            sc, sc_ne = [r[0] for r in rows], [r[1] for r in rows]
            ok = bool(nm) and n > 0
            out.append({
                "req_id": q, "set": name, "k": k, "pool": len(pool), "combinations": n, "mutants": nm,
                "base_score": U3.frac(b_k, nm),
                "ai_min": U3.frac(min(sc), nm) if ok else None,
                "ai_mean": round(sum(sc) / n / nm, 4) if ok else None,
                "ai_max": U3.frac(max(sc), nm) if ok else None,
                "ai_ge_base": U3.frac(sum(a >= b_k for a in sc), n) if ok else None,
                "ai_gt_base": U3.frac(sum(a > b_k for a in sc), n) if ok else None,
                "merged_all_ratio": U3.frac(sum(r[2] for r in rows), n) if ok else None,
                "mutants_wo_equiv": nne,
                "base_score_wo_equiv": U3.frac(b_k_ne, nne),
                "ai_mean_wo_equiv": round(sum(sc_ne) / n / nne, 4) if (nne and n) else None,
                "ai_ge_base_wo_equiv": U3.frac(sum(a >= b_k_ne for a in sc_ne), n) if (nne and n) else None,
            })
    return out


def compute(run: RC.Run) -> dict:
    gd = run.gates_dir
    summary = {r["req_id"]: r for r in read_csv(gd / "summary.csv")}
    mutants = read_csv(gd / "mutants.csv")
    gate1 = read_csv(gd / "gate1.csv")
    gates = json.loads((gd / "gates_run.json").read_text(encoding="utf-8"))["gate2"]
    gen_rows = read_csv(run.gen_csv)
    ai_prefix = str(run.ai_dir) + "/"
    scn = {}
    for p in sorted(run.ai_dir.glob("*.json")):
        s = json.loads(p.read_text(encoding="utf-8"))
        scn[s["id"]] = s
    ran = [m for m in mutants if m["status"] == "ran"]
    R = {"label": run.label, "run_id": run.run_id, "ai_tests": len(scn)}

    # M1 / M2 (+ recompute check from mutants.csv)
    m1 = []
    for q in REQS:
        s, b = summary[q], PILOT_SUMMARY[q]
        ms = [m for m in ran if q in m["targets"].split()]
        n_ai = int(s["ai_tests_passing_original"])
        k_ai = sum(bool(m["killed_by_ai"]) for m in ms)
        recompute = round(k_ai / len(ms), 4) if ms and n_ai else None
        ai, base = fnum(s["ai_mutation_score"]), fnum(b["base_mutation_score"])
        same = (recompute is None and ai is None) or (recompute is not None and ai is not None and abs(recompute - ai) < 1e-9)
        if ai is None or base is None:
            cmp_ = "n/a"
        else:
            ka, kb = int(s["ai_killed"]), int(b["base_killed"])   # same denominator (mutants of q)
            cmp_ = ">" if ka > kb else "=" if ka == kb else "<"
        m1.append({"req_id": q, "mutants": len(ms), "ai_tests_passing_original": n_ai,
                   "ai_killed": s["ai_killed"], "ai_mutation_score": s["ai_mutation_score"],
                   "base_killed_pilot": b["base_killed"], "base_mutation_score_pilot": b["base_mutation_score"],
                   "M2": cmp_, "recompute_from_mutants_csv": recompute, "recompute_equal": same})
    R["M1"] = m1
    R["M2_counts"] = dict(Counter(r["M2"] for r in m1))

    # M3
    m3 = []
    for q in REQS:
        if q == M3_EXCLUDE:
            continue
        ms = [m for m in ran if q in m["targets"].split()]
        if not ms:
            continue
        missed = [m["id"] for m in ms if not (m["killed_by_base"] or m["killed_by_ai"])]
        m3.append({"req_id": q, "mutants": len(ms), "missed_by_base_and_ai": " ".join(missed),
                   "all_killed": not missed,
                   "ai_na_base_only": summary[q]["ai_mutation_score"] == ""})
    R["M3"] = m3
    R["M3_value"] = f"{sum(r['all_killed'] for r in m3)}/{len(m3)}"

    # M4 / M5
    by_id = {m["id"]: m for m in mutants}

    def det(mid):
        m = by_id[mid]
        k = ids_in(m["killed_by_ai"])
        return {"id": mid, "targets": m["targets"], "status": m["status"], "tests_run_ai": m["tests_run_ai"],
                "detected_by_ai": bool(k), "ai_killers": " ".join(short(t) for t in k)}
    R["M4"] = [det(i) for i in AI_ONLY_18]
    R["M4_value"] = f"{sum(r['detected_by_ai'] for r in R['M4'])}/{len(AI_ONLY_18)}"
    R["M5"] = [det(i) for i in M5_IDS]

    # M6
    orig_fail = sorted(Path(p).stem for p, v in gates["original"].items() if p.startswith(ai_prefix) and v != "pass")
    gen_nonpass = sorted(r["test_id"] for r in json.loads((run.gen_dir / "results.json").read_text())["records"]
                         if r["outcome"] != "pass")
    R["M6"] = {"e3_invalid": sum(int(r["e3_invalid"]) for r in gen_rows),
               "e3_unparsed_response": sum(int(r["e3_unparsed_response"]) for r in gen_rows),
               "missing": sum(int(r["missing"]) for r in gen_rows),
               "e3_by_req": {r["req_id"]: int(r["e3_invalid"]) for r in gen_rows if int(r["e3_invalid"])},
               "original_fail": orig_fail, "original_fail_n": len(orig_fail),
               "generation_results_nonpass": gen_nonpass}

    # M7 (U8 outputs)
    ub = RC.BUILD / "u8" / f"r{run.K}"
    u8 = json.loads((ub / "out" / "u8_run.json").read_text(encoding="utf-8"))
    p1 = json.loads((ub / "phase1.json").read_text(encoding="utf-8"))
    verd = read_csv(ub / "out" / "verdicts.csv")
    mism = read_csv(ub / "out" / "model_vs_impl.csv")
    ai_scn = {sid: v for sid, v in u8["scenarios"].items() if v["group"] == "AI"}
    wrong_tests = sorted(sid for sid, v in ai_scn.items() if any(it["verdict"] == "오답" for it in v["items"]))
    undecidable_tests = sorted(sid for sid, v in ai_scn.items() if any(it["verdict"] == "판정 불가" for it in v["items"]))
    # implementation outcome recomputed from verdicts.csv vs THIS run's gates_run.json original
    impl_fail = {r["테스트"] for r in verd if r["구현 통과"] == "N"}
    orig_by_id = {Path(k).stem: v for k, v in gates["original"].items()}
    outcome_diff = sorted(sid for sid in u8["scenarios"]
                          if ("fail" if sid in impl_fail else "pass") != orig_by_id.get(sid))
    prim = {sid: s["meta"]["generation"]["req_id"] for sid, s in scn.items()}

    def basis(r):   # phase2.py loose_form rule: req field, else primary req
        req = r["req"] or prim.get(r["테스트"], "")
        return "정확값 규정" if req in RC_EXACT else "범위 규정" if req in RC_RANGE else "출력 규정 아님"
    entries = {}
    for r in verd:
        if r["그룹"] != "AI":
            continue
        key = (r["테스트"], r["step"], r["종류"], r["out"], r["기대"])
        entries.setdefault(key, []).append(r)
    loose_exact = [{"test_id": k[0], "step": k[1], "kind": k[2], "out": k[3], "expect": k[4],
                    "req": rs[0]["req"], "basis": ("req 필드" if rs[0]["req"] else f"주 req {prim.get(k[0], '')[-3:]}")}
                   for k, rs in entries.items()
                   if any(x["느슨함"] == "Y" for x in rs) and basis(rs[0]) == "정확값 규정"]
    u6 = read_csv(RC.BUILD / "u456" / f"r{run.K}" / "out" / "u6_expect_forms.csv")
    u6_exact_range = [r for r in u6 if r["group"] == "ai" and
                      (r["range_but_exact_req"] == "True" or r["range_req_empty_primary_exact"] == "True")]
    R["M7"] = {
        "ai_tests": len(ai_scn),
        "wrong_tests": wrong_tests, "wrong_tests_n": len(wrong_tests),
        "wrong_entries": u8["counts_entry"].get("AI", {}).get("오답", 0),
        "wrong_cycles": u8["counts_cycle"].get("AI", {}).get("오답", 0),
        "undecidable_tests": undecidable_tests,
        "passed_but_wrong_cycles": len(u8["passed_but_wrong"]),
        "passed_but_wrong_entries": u8["counts_entry"].get("AI", {}).get("통과했지만 틀림", 0),
        "exact_req_range_expect_entries_u8": len(loose_exact),
        "exact_req_range_expect_items_u6": len(u6_exact_range),
        "model_vs_impl_rows": len(mism),
        "model_vs_impl_cycles": len({(r["테스트"], r["cycle"]) for r in mism}),
        "cycles_compared": sum(len(v["calc"]) for v in u8["scenarios"].values()),
        "baseline_wrong_tests": sorted(sid for sid, v in u8["scenarios"].items() if v["group"] == "기준"
                                       and any(it["verdict"] == "오답" for it in v["items"])),
        "impl_outcome_vs_this_run_gates_original_diff": outcome_diff,
        "phase1_opened_outputs": [p for p in p1["files_opened"] if "/outputs/" in "/" + p],
        "phase1_audit_hook_blocks_outputs": p1.get("audit_hook_blocks_outputs", "R0: phase1.main as is"),
        "counts_entry_ai": u8["counts_entry"].get("AI", {}), "counts_tests_ai": u8["counts_tests"].get("AI", {}),
    }
    R["_m7_loose_exact"] = loose_exact
    R["_m7_u6_exact_range"] = u6_exact_range

    # M8 (U4 rows)
    u4 = read_csv(RC.BUILD / "u456" / f"r{run.K}" / "out" / "u4_density.csv")
    ai4 = [r for r in u4 if r["group"] == "ai"]
    ok = [r for r in ai4 if r["event_status"] == "ok"]
    pre = sum(int(r["pre_cycles"]) for r in ok)
    prem = sum(int(r["pre_cycles_with_mode_expect"]) for r in ok)
    R["M8"] = {"num": prem, "den": pre, "ratio": round(prem / pre, 4) if pre else None,
               "scenarios_decidable": len(ok), "scenarios_undecidable": len(ai4) - len(ok),
               "undecidable_by_status": dict(Counter(r["event_status"] for r in ai4 if r["event_status"] != "ok")),
               "undecidable_by_req": dict(Counter(r["req"] for r in ai4 if r["event_status"] != "ok")),
               "base_num_den": [sum(int(r["pre_cycles_with_mode_expect"]) for r in u4 if r["group"] == "base" and r["event_status"] == "ok"),
                                sum(int(r["pre_cycles"]) for r in u4 if r["group"] == "base" and r["event_status"] == "ok")]}

    # M9 (gate 1)
    g1ai = [r for r in gate1 if r["group"] == "ai"]
    undec = [r for r in g1ai if r["gate1"] not in ("pass", "fail")]
    dec = [r for r in g1ai if r["gate1"] in ("pass", "fail")]
    fails = [r for r in dec if r["gate1"] == "fail"]
    R["M9"] = {"pass": sum(r["gate1"] == "pass" for r in dec), "fail": len(fails), "decidable_rows": len(dec),
               "rate": round(sum(r["gate1"] == "pass" for r in dec) / len(dec), 4) if dec else None,
               "undecidable_rows": len(undec),
               "undecidable_reqs": sorted({r["req_id"] for r in undec}),
               "undecidable_reqs_match_5": sorted({r["req_id"] for r in undec}) == sorted(RC.GATE1_UNDECIDABLE)
               and not any(r["req_id"] in RC.GATE1_UNDECIDABLE for r in dec),
               "error_outcome_rows": sum(r["scenario_outcome"] == "error" for r in g1ai),
               "base_fail": sum(r["group"] == "base" and r["gate1"] == "fail" for r in gate1)}
    R["_m9_fails"] = [{"test_id": r["test_id"], "short": short(r["test_id"]), "req_id": r["req_id"],
                       "title": scn.get(r["test_id"], {}).get("title", ""),
                       "verifies": " ".join(scn.get(r["test_id"], {}).get("verifies", [])),
                       "tagged_functions": r["tagged_functions"], "hit_functions": r["hit_functions"],
                       "remaining_lines": r["remaining_lines"], "scenario_outcome": r["scenario_outcome"]}
                      for r in fails]

    # M10 (U5 rows)
    u5 = read_csv(RC.BUILD / "u456" / f"r{run.K}" / "out" / "u5_zero_kill.csv")
    ai5 = [r for r in u5 if r["group"] == "ai"]
    zero = [r for r in ai5 if r["category"] == "0"]
    R["M10"] = {"zero_n": len(zero), "categories": dict(Counter(r["category"] for r in ai5)),
                "zero": [{"test_id": r["test_id"], "verifies": r["verifies"], "title": r["title"],
                          "mutants_run": r["mutants_run"]} for r in zero]}
    u456_run = json.loads((RC.BUILD / "u456" / f"r{run.K}" / "out" / "u456_run.json").read_text())
    R["u456_checks"] = u456_run["checks"]

    # reference: U1 equivalent excluded (full test sets), U3 equal count
    ref1 = []
    for q in REQS:
        ms = [m for m in ran if q in m["targets"].split() and m["id"] not in EQUIV]
        n_ai = int(summary[q]["ai_tests_passing_original"])
        ka = sum(bool(m["killed_by_ai"]) for m in ms)
        kb = sum(bool(m["killed_by_base"]) for m in ms)
        ref1.append({"req_id": q, "mutants_wo_equiv": len(ms),
                     "ai_score_wo_equiv": round(ka / len(ms), 4) if ms and n_ai else None,
                     "base_score_wo_equiv": round(kb / len(ms), 4) if ms else None})
    R["ref_equiv"] = ref1
    R["ref_u3"] = u3_rows(run, mutants, gate1)
    return R


RC_RANGE = {f"REQ-ACC-{n}" for n in ("011", "020", "023", "024", "025", "036")}   # = u8 common / u456
RC_EXACT = {f"REQ-ACC-{n}" for n in ("009", "017", "022", "026", "027", "028", "029", "034", "035")}


# ---- positive control ----------------------------------------------------------------

def same_file(a: Path, b: Path) -> bool:
    return a.exists() and b.exists() and filecmp.cmp(a, b, shallow=False)


def u3_csv_equal(rows: list[dict], path: Path) -> bool:
    if not path.exists():
        return False
    ref = read_csv(path)
    mine = [{k: ("" if v is None else str(v)) for k, v in r.items()} for r in rows]
    return mine == ref


def control(R0: dict, all_runs: dict[int, dict]) -> list[tuple[str, bool, str]]:
    B, E = RC.BUILD, ROOT / "results" / "explore"
    m7 = R0["M7"]
    c = [
        ("M1: AI 점수 재계산 = results/summary.csv (12)", all(r["recompute_equal"] for r in R0["M1"]),
         ", ".join(f"{r['req_id'][-3:]} {r['ai_mutation_score'] or 'n/a'}" for r in R0["M1"])),
        ("M3 = 7/11", R0["M3_value"] == "7/11", R0["M3_value"]),
        ("M4: U2 AI만 잡은 18개 모두 AI 검출", R0["M4_value"] == "18/18", R0["M4_value"]),
        ("M5: M0044·M0146 AI 미검출(protocol.md 7절)", not any(r["detected_by_ai"] for r in R0["M5"]),
         ", ".join(f"{r['id']} {r['detected_by_ai']}" for r in R0["M5"])),
        ("M6: E3 0, 원본 실패 1(0022)", R0["M6"]["e3_invalid"] == 0 and R0["M6"]["original_fail"] == [f"AI-{RC.PILOT_RUN}-0022"],
         f"E3 {R0['M6']['e3_invalid']}, 원본 실패 {R0['M6']['original_fail']}"),
        ("M7: U8 재실행 verdicts.csv·model_vs_impl.csv = results/explore/u8",
         same_file(B / "u8/r0/out/verdicts.csv", E / "u8/verdicts.csv") and same_file(B / "u8/r0/out/model_vs_impl.csv", E / "u8/model_vs_impl.csv"), ""),
        ("M7: U8 AI 오답 테스트 1·기준 0, 통과했지만 틀림 0, 모델≠구현 0, 표본 재현 245·8/8",
         m7["wrong_tests_n"] == 1 and not m7["baseline_wrong_tests"] and m7["passed_but_wrong_cycles"] == 0
         and m7["model_vs_impl_rows"] == 0 and m7["impl_outcome_vs_this_run_gates_original_diff"] == [],
         f"오답 {m7['wrong_tests']}, 기준 오답 {m7['baseline_wrong_tests']}, pbw {m7['passed_but_wrong_cycles']}, 불일치 {m7['model_vs_impl_rows']}"),
        ("M8: U4 AI 94/120, 판정 불가 25; u4_density.csv = results/explore/u456",
         (R0["M8"]["num"], R0["M8"]["den"], R0["M8"]["scenarios_undecidable"]) == (94, 120, 25)
         and same_file(B / "u456/r0/out/u4_density.csv", E / "u456/u4_density.csv"),
         f"{R0['M8']['num']}/{R0['M8']['den']}, 판정 불가 {R0['M8']['scenarios_undecidable']}"),
        ("M9: 관문 ① AI fail 4·기준 3(protocol.md 7절), 판정 불가 5개 요구사항",
         R0["M9"]["fail"] == 4 and R0["M9"]["base_fail"] == 3 and R0["M9"]["undecidable_reqs_match_5"],
         f"AI {R0['M9']['pass']}/{R0['M9']['decidable_rows']}, fail {R0['M9']['fail']}, 기준 fail {R0['M9']['base_fail']}"),
        ("M10: U5 AI 0개 1; u5_zero_kill.csv = results/explore/u456",
         R0["M10"]["zero_n"] == 1 and same_file(B / "u456/r0/out/u5_zero_kill.csv", E / "u456/u5_zero_kill.csv"),
         f"{R0['M10']['zero_n']} {[z['test_id'] for z in R0['M10']['zero']]}"),
        ("참고 U3: 재계산 = results/explore/u3/equal_count.csv, U3 재실행 = 원본",
         u3_csv_equal(R0["ref_u3"], E / "u3/equal_count.csv") and same_file(B / "u3/r0/equal_count.csv", E / "u3/equal_count.csv"), ""),
    ]
    # the U3 re-computation must equal tools/explore/u3 itself wherever u3 ran to the end
    for k, R in all_runs.items():
        p = B / "u3" / f"r{k}" / "equal_count.csv"
        if k and not (B / "u3" / f"r{k}" / "error.txt").exists() and p.exists() and \
                json.loads((B / "u3" / f"r{k}" / "u3_run.json").read_text())["started"]:
            c.append((f"참고 U3 R{k}: 재계산 = U3 실행 결과", u3_csv_equal(R["ref_u3"], p), ""))
    return c


# ---- verdicts --------------------------------------------------------------------------

def mark(v):
    return {True: "✓", False: "✗", None: "n/a"}[v]


def verdict_rows(runs: dict[int, dict]) -> list[dict]:
    rows = []

    def add(name, per):   # per: {K: True/False/None}
        r123 = [per[k] for k in (1, 2, 3)]
        holds = sum(v is True for v in r123)
        avail = sum(v is not None for v in r123)
        holds_ex = sum(v is True for v in r123 if v is not None)
        rows.append({"hypothesis": name, "R0": mark(per[0]), "R1": mark(per[1]), "R2": mark(per[2]), "R3": mark(per[3]),
                     "holds_n_as_not": f"{holds}/3", "verdict": "반복 유지" if holds >= 2 else "반복 안 됨",
                     "holds_excluding_na": f"{holds_ex}/{avail}",
                     "verdict_excluding_na": ("반복 유지" if holds_ex >= 2 else "반복 안 됨") if avail else "n/a"})

    def cmp(k, q):
        return next(r["M2"] for r in runs[k]["M1"] if r["req_id"] == q)
    for q in H1_REQS:
        add(f"H1 {q[-3:]} AI > 기준", {k: None if cmp(k, q) == "n/a" else cmp(k, q) == ">" for k in runs})
    for q in H2_REQS:
        add(f"H2 {q[-3:]} 기준 > AI", {k: None if cmp(k, q) == "n/a" else cmp(k, q) == "<" for k in runs})
    add("H3 AI 사건 전 mode 비율 > 0",
        {k: None if runs[k]["M8"]["ratio"] is None else runs[k]["M8"]["ratio"] > 0 for k in runs})
    add("H5 기대값 오류 ≤ 2", {k: runs[k]["H5_errors_n"] <= 2 for k in runs})
    return rows


# ---- output ----------------------------------------------------------------------------

def table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join("" if x is None else str(x) for x in r) + " |" for r in rows]
    return "\n".join(out)


def fmt(v):
    return "n/a" if v in (None, "") else v


def render(runs, ctrl, vrows, h4) -> str:
    K = [0, 1, 2, 3]
    L = ["# U22 지표 (M1~M10, 참고, 가설 판정)", "",
         f"작성: `tools/replication/metrics.py` (Claude Code, 학생 지시). git HEAD {RC.git_head()['head'][:7]}. "
         "정의: docs/protocol-replication.md 5·5-1·6절, n/a 처리: 같은 문서 8절. R0 = 파일럿(판정에 쓰지 않음).", "",
         "| 회차 | run_id | AI 시나리오 |", "|---|---|---|"]
    L += [f"| R{k} | {runs[k]['run_id']} | {runs[k]['ai_tests']} |" for k in K]
    L += ["", "## [0] 양성 대조 (R0 재계산 = 기존 결과)", "",
          table(["항목", "결과", "값"], [[n, "같음" if ok else "다름", v] for n, ok, v in ctrl]), ""]

    L += ["## M1 요구사항별 AI 변이 점수 / M2 기준 대비", "",
          "기준 = results/summary.csv base_mutation_score(고정). M2는 같은 분모의 잡은 수(ai_killed vs base_killed)로 비교.", ""]
    rows = []
    for i, q in enumerate(REQS):
        b = PILOT_SUMMARY[q]
        rows.append([q[-3:], b["mutants"], fmt(b["base_mutation_score"])] +
                    [f"{fmt(runs[k]['M1'][i]['ai_mutation_score'])} ({runs[k]['M1'][i]['M2']})" for k in K])
    L += [table(["req", "결함 주입", "기준", "R0 AI (M2)", "R1 AI (M2)", "R2 AI (M2)", "R3 AI (M2)"], rows), ""]
    L += ["M2 개수: " + "; ".join(f"R{k} " + ", ".join(f"{c} {n}" for c, n in sorted(runs[k]["M2_counts"].items())) for k in K), ""]

    L += ["## M3 기준 ∪ AI로 결함 주입을 전부 잡은 요구사항 수 (/11, 023 제외)", ""]
    rows = []
    for i, r0 in enumerate(runs[0]["M3"]):
        q = r0["req_id"]
        cells = []
        for k in K:
            r = runs[k]["M3"][i]
            cells.append(("전부" if r["all_killed"] else "놓침 " + r["missed_by_base_and_ai"]) + (" (AI n/a, 기준만)" if r["ai_na_base_only"] else ""))
        rows.append([q[-3:], r0["mutants"]] + cells)
    rows.append(["계", ""] + [runs[k]["M3_value"] for k in K])
    L += [table(["req", "결함 주입", "R0", "R1", "R2", "R3"], rows), ""]

    L += ["## M4 파일럿에서 AI만 잡은 결함 주입 18개 (U2)", ""]
    rows = []
    for i, mid in enumerate(AI_ONLY_18):
        rows.append([mid, runs[0]["M4"][i]["targets"].replace("REQ-ACC-", "")] +
                    [("✓ " + runs[k]["M4"][i]["ai_killers"]) if runs[k]["M4"][i]["detected_by_ai"] else "✗" for k in K])
    rows.append(["검출 수", ""] + [runs[k]["M4_value"] for k in K])
    L += [table(["결함 주입", "targets", "R0", "R1", "R2", "R3"], rows), ""]

    L += ["## M5 M0044·M0146", ""]
    rows = [[mid, runs[0]["M5"][i]["targets"].replace("REQ-ACC-", "")] +
            [("✓ " + runs[k]["M5"][i]["ai_killers"]) if runs[k]["M5"][i]["detected_by_ai"] else "✗" for k in K]
            for i, mid in enumerate(M5_IDS)]
    L += [table(["결함 주입", "targets", "R0", "R1", "R2", "R3"], rows), ""]

    L += ["## M6 AI 테스트 오류", ""]
    rows = [["E3(시나리오 형식 오류)"] + [f"{runs[k]['M6']['e3_invalid']}" + (f" {runs[k]['M6']['e3_by_req']}" if runs[k]['M6']['e3_by_req'] else "") for k in K],
            ["응답 단위 실패(e3_unparsed_response)"] + [runs[k]["M6"]["e3_unparsed_response"] for k in K],
            ["missing"] + [runs[k]["M6"]["missing"] for k in K],
            ["원본 구현에서 실패"] + [f"{runs[k]['M6']['original_fail_n']} " + " ".join(short(t) for t in runs[k]["M6"]["original_fail"]) for k in K]]
    L += [table(["항목", "R0", "R1", "R2", "R3"], rows), ""]

    L += ["## M7 기준 모델 판정 (U8 절차)", "",
          "오답 = 기준 모델 값이 AI 기대를 만족하지 않는 expect가 있는 테스트. 정확값 규정인데 범위 기대: U8 = 느슨함(정답) 항목 중 req 형태가 정확값 규정인 것(phase2 표 규칙), U6 = 판정과 무관하게 정확값 규정 + 범위 연산자인 항목.", ""]
    keys = [("AI 테스트 수", "ai_tests"), ("기대값 오답 테스트 수", "wrong_tests_n"), ("기대값 오답 항목 수", "wrong_entries"),
            ("기대값 오답 주기 수", "wrong_cycles"), ("통과했지만 틀림(주기)", "passed_but_wrong_cycles"),
            ("통과했지만 틀림(항목)", "passed_but_wrong_entries"),
            ("정확값 규정인데 범위 기대(U8 항목)", "exact_req_range_expect_entries_u8"),
            ("정확값 규정인데 범위 기대(U6 항목)", "exact_req_range_expect_items_u6"),
            ("기준 모델 ≠ 구현 (주기, 출력) 쌍", "model_vs_impl_rows"), ("기준 모델 ≠ 구현 주기 수", "model_vs_impl_cycles"),
            ("비교한 주기(기준+AI)", "cycles_compared")]
    rows = [[n] + [runs[k]["M7"][key] for k in K] for n, key in keys]
    rows.append(["오답 테스트"] + [" ".join(short(t) for t in runs[k]["M7"]["wrong_tests"]) or "-" for k in K])
    rows.append(["판정 불가 테스트"] + [" ".join(short(t) for t in runs[k]["M7"]["undecidable_tests"]) or "-" for k in K])
    rows.append(["기준 테스트 오답"] + [" ".join(runs[k]["M7"]["baseline_wrong_tests"]) or "-" for k in K])
    rows.append(["구현 재계산 결과 ≠ 그 회차 관문 원본 결과"] + [len(runs[k]["M7"]["impl_outcome_vs_this_run_gates_original_diff"]) for k in K])
    rows.append(["1단계에서 outputs/ 연 파일"] + [len(runs[k]["M7"]["phase1_opened_outputs"]) for k in K])
    rows.append(["1단계 감사 훅이 outputs/ 열기를 막음(자체 확인)"] + [runs[k]["M7"]["phase1_audit_hook_blocks_outputs"] for k in K])
    L += [table(["항목", "R0", "R1", "R2", "R3"], rows), ""]
    for k in K:
        le = runs[k]["_m7_loose_exact"]
        if le:
            L.append(f"- R{k} 정확값 규정인데 범위 기대(U8): " + "; ".join(f"{short(x['test_id'])} step {x['step']} {x['out']} {x['expect']} ({x['basis']})" for x in le))
    L += [""]

    L += ["## M8 AI 주 사건 전 mode 검사 비율 (U2 EVENT_RULES, U4 방식)", ""]
    rows = [["mode expect 있는 사건 전 주기 / 사건 전 주기"] + [f"{runs[k]['M8']['num']}/{runs[k]['M8']['den']}" for k in K],
            ["비율"] + [fmt(runs[k]["M8"]["ratio"]) for k in K],
            ["판정 가능 시나리오"] + [runs[k]["M8"]["scenarios_decidable"] for k in K],
            ["판정 불가 시나리오"] + [f"{runs[k]['M8']['scenarios_undecidable']} {runs[k]['M8']['undecidable_by_status']}" for k in K],
            ["판정 불가의 대표 요구사항"] + [", ".join(f"{q[-3:]} {n}" for q, n in sorted(runs[k]["M8"]["undecidable_by_req"].items())) for k in K],
            ["(기준) 사건 전 mode"] + [f"{runs[k]['M8']['base_num_den'][0]}/{runs[k]['M8']['base_num_den'][1]}" for k in K]]
    L += [table(["항목", "R0", "R1", "R2", "R3"], rows), ""]

    L += ["## M9 관문 ① (판정 불가 5개 요구사항 제외)", ""]
    rows = [["AI 통과율"] + [f"{runs[k]['M9']['pass']}/{runs[k]['M9']['decidable_rows']} = {runs[k]['M9']['rate']}" for k in K],
            ["AI fail 건"] + [runs[k]["M9"]["fail"] for k in K],
            ["판정 불가 행 / 요구사항이 5개와 같음"] + [f"{runs[k]['M9']['undecidable_rows']} / {runs[k]['M9']['undecidable_reqs_match_5']}" for k in K],
            ["원본 error 행"] + [runs[k]["M9"]["error_outcome_rows"] for k in K],
            ["(기준) fail 건"] + [runs[k]["M9"]["base_fail"] for k in K]]
    L += [table(["항목", "R0", "R1", "R2", "R3"], rows), "", "실패 건 목록(오탐 여부 미판정, 학생 검토용):", ""]
    rows = [[f"R{k}", f["short"], f["req_id"][-3:], f["title"], f["verifies"].replace("REQ-ACC-", ""), f["hit_functions"], f["remaining_lines"]]
            for k in K for f in runs[k]["_m9_fails"]]
    L += [table(["회차", "테스트", "req", "제목", "verifies", "hit_functions", "남는 줄"], rows), ""]

    L += ["## M10 관문 ②에서 결함 주입을 하나도 못 잡은 AI 테스트 (U5)", ""]
    rows = [["0개 테스트 수"] + [runs[k]["M10"]["zero_n"] for k in K],
            ["분류"] + [", ".join(f"{c} {n}" for c, n in sorted(runs[k]["M10"]["categories"].items())) for k in K]]
    L += [table(["항목", "R0", "R1", "R2", "R3"], rows), ""]
    rows = [[f"R{k}", short(z["test_id"]), z["verifies"].replace("REQ-ACC-", ""), z["title"], z["mutants_run"]] for k in K for z in runs[k]["M10"]["zero"]]
    L += [table(["회차", "테스트", "verifies", "제목", "실행된 결함 주입"], rows), ""]

    L += ["## 참고: U1 동등 결함 주입 8개를 뺀 점수", "", "동등 8개: " + ", ".join(EQUIV), ""]
    rows = []
    for i, q in enumerate(REQS):
        rows.append([q[-3:], runs[0]["ref_equiv"][i]["mutants_wo_equiv"], fmt(runs[0]["ref_equiv"][i]["base_score_wo_equiv"])] +
                    [fmt(runs[k]["ref_equiv"][i]["ai_score_wo_equiv"]) for k in K])
    L += [table(["req", "결함 주입(동등 제외)", "기준", "R0 AI", "R1 AI", "R2 AI", "R3 AI"], rows), ""]

    L += ["## 참고: U3 같은 수 비교 (k = 기준 테스트 수; A = 생성 대상 AI 테스트, B = gate1 연결 AI 테스트)", ""]
    for name in ("A", "B"):
        rows = []
        for q in REQS:
            line = [q[-3:]]
            for k in K:
                r = next(x for x in runs[k]["ref_u3"] if x["req_id"] == q and x["set"] == name)
                line.append(f"{fmt(r['ai_mean'])} / {fmt(r['ai_ge_base'])}")
            rows.append(line)
        L += [f"집합 {name}: AI 평균 / AI ≥ 기준 비율", "",
              table(["req", "R0", "R1", "R2", "R3"], rows), ""]

    L += ["## 가설 판정 (6절, R1~R3)", "",
          "✓ 성립, ✗ 성립 안 함, n/a = 점수 n/a. 판정: n/a를 성립 안 함으로 셈(8절). n/a 제외 판정: 남은 회차에 같은 '2회 이상' 기준 적용.", "",
          table(["가설", "R0", "R1", "R2", "R3", "성립(n/a=✗)", "판정", "성립(n/a 제외)", "판정(n/a 제외)"],
                [[r["hypothesis"], r["R0"], r["R1"], r["R2"], r["R3"], r["holds_n_as_not"], r["verdict"],
                  r["holds_excluding_na"], r["verdict_excluding_na"]] for r in vrows]), ""]
    L += ["H3 값: " + ", ".join(f"R{k} {fmt(runs[k]['M8']['ratio'])}" for k in K),
          "H5 기대값 오류(원본 실패 ∪ 기준 모델 오답, 테스트 수): " +
          ", ".join(f"R{k} {runs[k]['H5_errors_n']} {[short(t) for t in runs[k]['H5_errors']]}" for k in K), ""]
    L += ["H4: 8개 중 R1~R3에서 한 번이라도 검출 안 된 결함 주입이 있으면 성립.", "",
          table(["결함 주입", "R0", "R1", "R2", "R3", "R1~R3 검출 회차 수"],
                [[x["id"], x["R0"], x["R1"], x["R2"], x["R3"], x["detected_runs"]] for x in h4["rows"]]), "",
          f"H4: {'성립' if h4['holds'] else '성립 안 함'} (검출 안 된 회차가 있는 결함 주입 {h4['not_always']})", ""]
    L += ["## 파일", "",
          "- `metrics.json`: 위 값 전부(회차별 원자료 포함)",
          "- `r<K>/`: m1_m2_scores.csv, m3_merged.csv, m4_m5_mutants.csv, m6_original_fail.csv, m7_verdicts.csv, m7_model_vs_impl.csv, "
          "m7_exact_req_range_u8.csv, m7_exact_req_range_u6.csv, m8_u4_density.csv, m9_gate1_fail.csv, m10_u5_zero_kill.csv, ref_equiv.csv, ref_u3_equal_count.csv",
          "- 스크립트: `tools/replication/` (m7_u8.py → m8_u456.py → ref_u3.py → metrics.py), 빌드·궤적: `build-replication/metrics/`"]
    return "\n".join(L) + "\n"


def main() -> int:
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rs = RC.runs()
    runs = {k: compute(r) for k, r in rs.items()}
    for k, R in runs.items():
        errs = sorted(set(R["M6"]["original_fail"]) | set(R["M7"]["wrong_tests"]))
        R["H5_errors"], R["H5_errors_n"] = errs, len(errs)

    ctrl = control(runs[0], runs)
    bad = [c for c in ctrl if not c[1]]
    for n, ok, v in ctrl:
        print(("ok   " if ok else "DIFF ") + n + (f"  [{v}]" if v else ""))
    if bad:
        print("positive control differs: nothing written")
        return 1

    h4rows = []
    for mid in H4_IDS:
        d = {f"R{k}": mark(next(x for x in runs[k]["M4"] if x["id"] == mid)["detected_by_ai"]) for k in runs}
        h4rows.append({"id": mid, **d, "detected_runs": sum(d[f"R{k}"] == "✓" for k in (1, 2, 3))})
    h4 = {"rows": h4rows, "not_always": [x["id"] for x in h4rows if x["detected_runs"] < 3]}
    h4["holds"] = bool(h4["not_always"])
    vrows = verdict_rows(runs)

    RC.OUT.mkdir(parents=True, exist_ok=True)
    for k, R in runs.items():
        d = RC.OUT / f"r{k}"
        ub, u4b = RC.BUILD / "u8" / f"r{k}" / "out", RC.BUILD / "u456" / f"r{k}" / "out"
        write_csv(d / "m1_m2_scores.csv", R["M1"])
        write_csv(d / "m3_merged.csv", R["M3"])
        write_csv(d / "m4_m5_mutants.csv", [{"set": "M4 AI-only 18", **x} for x in R["M4"]] + [{"set": "M5", **x} for x in R["M5"]])
        write_csv(d / "m6_original_fail.csv", [{"test_id": t} for t in R["M6"]["original_fail"]], ["test_id"])
        shutil.copyfile(ub / "verdicts.csv", d / "m7_verdicts.csv")
        shutil.copyfile(ub / "model_vs_impl.csv", d / "m7_model_vs_impl.csv")
        write_csv(d / "m7_exact_req_range_u8.csv", R["_m7_loose_exact"],
                  ["test_id", "step", "kind", "out", "expect", "req", "basis"])
        write_csv(d / "m7_exact_req_range_u6.csv", R["_m7_u6_exact_range"] or [], list(R["_m7_u6_exact_range"][0]) if R["_m7_u6_exact_range"] else ["(none)"])
        shutil.copyfile(u4b / "u4_density.csv", d / "m8_u4_density.csv")
        write_csv(d / "m9_gate1_fail.csv", R["_m9_fails"],
                  ["test_id", "short", "req_id", "title", "verifies", "tagged_functions", "hit_functions", "remaining_lines", "scenario_outcome"])
        shutil.copyfile(u4b / "u5_zero_kill.csv", d / "m10_u5_zero_kill.csv")
        write_csv(d / "ref_equiv.csv", R["ref_equiv"])
        write_csv(d / "ref_u3_equal_count.csv", R["ref_u3"])

    (RC.OUT / "summary.md").write_text(render(runs, ctrl, vrows, h4), encoding="utf-8")
    (RC.OUT / "metrics.json").write_text(json.dumps({
        "started": started, "git": RC.git_head(), "protocol": "docs/protocol-replication.md",
        "runs": {f"R{k}": {"run_id": rs[k].run_id, "gates_dir": str(rs[k].gates_dir.relative_to(ROOT)),
                           "gen_dir": str(rs[k].gen_dir.relative_to(ROOT))} for k in rs},
        "positive_control": [{"item": n, "equal": ok, "value": v} for n, ok, v in ctrl],
        "metrics": {f"R{k}": {kk: vv for kk, vv in R.items()} for k, R in runs.items()},
        "hypotheses": vrows, "H4": h4,
        "tools": {"M7": "tools/replication/m7_u8.py (tools/explore/u8 unchanged)",
                  "M8_M10": "tools/replication/m8_u456.py (tools/explore/u456, u2 unchanged)",
                  "ref_U3": "tools/replication/ref_u3.py + metrics.u3_rows (tools/explore/u3 helpers)"},
    }, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf-8")
    print("wrote", RC.OUT.relative_to(ROOT))
    for r in vrows:
        print(r)
    print("H4", h4)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
