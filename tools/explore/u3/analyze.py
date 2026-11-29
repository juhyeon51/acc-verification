"""Post-seal exploration U3: equal-count comparison of baseline vs AI mutation scores.

Uses existing result files only (no re-execution):
  results/mutants.csv    status, targets, killed_by_base, killed_by_ai (test IDs)
  results/gate1.csv      group, test_id, req_id (tests linked to each requirement via verifies)
  results/summary.csv    reference scores for reproduction check [0]
  gen/runs/<run>/results.json   generation target (req_id) and original outcome of each AI test
  results/explore/u1/equivalence.csv   8 equivalent mutants (reference column [3])
  results/explore/u2/summary.md        P-class mutant list (section [4], copied below)

Score definition (same as traceability.gates.summary_rows): for requirement R and a test
set S, killed = #{mutants m with R in m.targets, status=ran, killed_by(m) & S nonempty};
score = killed / #{such mutants}. Only tests that pass on the original are eligible
(AI-...-0022 failed the original and is excluded from every set).

Run: python3 tools/explore/u3/analyze.py
"""
from __future__ import annotations

import csv
import json
import re
import sys
from datetime import datetime, timezone
from fractions import Fraction
from itertools import combinations
from math import comb, prod
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RUN_ID = "20261126T152900Z-856565"
MUTANTS_CSV = ROOT / "results" / "mutants.csv"
GATE1_CSV = ROOT / "results" / "gate1.csv"
SUMMARY_CSV = ROOT / "results" / "summary.csv"
GEN_RESULTS = ROOT / "gen" / "runs" / RUN_ID / "results.json"
EQUIV_CSV = ROOT / "results" / "explore" / "u1" / "equivalence.csv"
OUT = ROOT / "results" / "explore" / "u3"

# results/explore/u2/summary.md, "18개 전체" table, class P (10 mutants)
U2_P = ["M0030", "M0089", "M0113", "M0114", "M0115", "M0117", "M0151", "M0155", "M0158", "M0181"]

TEST_ID = re.compile(r"([A-Z]+-[0-9A-Za-z-]+?)\((\w+)\)")


def read_csv(p: Path) -> list[dict]:
    with p.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def killers(field: str) -> set[str]:
    return {m.group(1) for m in TEST_ID.finditer(field) if m.group(2) != "pass"}


def short(t: str) -> str:
    return t.replace(f"AI-{RUN_ID}-", "AI-")


def frac(n: int, d: int) -> float | None:
    return round(n / d, 4) if d else None


def main() -> int:
    mutants = [r for r in read_csv(MUTANTS_CSV) if r["status"] == "ran"]
    for m in mutants:
        m["_targets"] = set(m["targets"].split())
        m["_kill"] = killers(m["killed_by_base"]) | killers(m["killed_by_ai"])
    gate1 = read_csv(GATE1_CSV)
    summary = {r["req_id"]: r for r in read_csv(SUMMARY_CSV)}
    gen = json.loads(GEN_RESULTS.read_text(encoding="utf-8"))["records"]
    failed_orig = {r["test_id"] for r in gate1 if r["scenario_outcome"] != "pass"}
    equiv = {r["id"] for r in read_csv(EQUIV_CSV)}
    reqs = list(summary)

    linked = {(g, q): sorted({r["test_id"] for r in gate1
                              if r["group"] == g and r["req_id"] == q and r["test_id"] not in failed_orig})
              for g in ("base", "ai") for q in reqs}
    generated = {q: sorted(r["test_id"] for r in gen if r["req_id"] == q and r["outcome"] == "pass"
                           and r["test_id"] not in failed_orig) for q in reqs}

    def ms_for(q: str, drop: set[str] = frozenset()) -> list[dict]:
        return [m for m in mutants if q in m["_targets"] and m["id"] not in drop]

    def killed(ms: list[dict], tests) -> int:
        s = set(tests)
        return sum(bool(m["_kill"] & s) for m in ms)

    # [0] reproduction ------------------------------------------------------------
    repro, ok = [], True
    for q in reqs:
        ms = ms_for(q)
        row = {"req_id": q, "mutants": len(ms)}
        for g in ("base", "ai"):
            k = killed(ms, linked[(g, q)])
            mine = frac(k, len(ms))
            ref = summary[q][f"{g}_mutation_score"]
            ref = float(ref) if ref else None
            same = (mine is None and ref is None) or (mine is not None and ref is not None
                                                     and abs(mine - ref) < 1e-9)
            ok &= same and (ref is None or int(summary[q][f"{g}_killed"]) == k)
            row.update({f"{g}_killed": k, f"{g}_score": mine, f"{g}_summary": ref, f"{g}_match": same})
        repro.append(row)
    if not ok:
        print("REPRODUCTION MISMATCH", json.dumps(repro, indent=1, ensure_ascii=False))
        return 1

    # [1]-[4] ----------------------------------------------------------------------
    sets = {"A": generated, "B": {q: linked[("ai", q)] for q in reqs}}
    per_req, raw = [], {}
    for q in reqs:
        ms = ms_for(q)
        ms_ne = ms_for(q, equiv)
        base = linked[("base", q)]
        k = len(base)
        b_k, b_k_ne = killed(ms, base), killed(ms_ne, base)
        raw[q] = {"k": k, "base_tests": base, "mutants": [m["id"] for m in ms],
                  "mutants_without_equivalent": [m["id"] for m in ms_ne],
                  "base_killed": b_k, "base_killed_without_equivalent": b_k_ne, "sets": {}}
        for name, cand in sets.items():
            pool = cand[q]
            combos = list(combinations(pool, k))
            rows = []
            for c in combos:
                a = killed(ms, c)
                a_ne = killed(ms_ne, c)
                merged = killed(ms, set(base) | set(c))
                rows.append({"tests": [short(t) for t in c], "ai_killed": a,
                             "ai_killed_without_equivalent": a_ne, "merged_killed": merged,
                             "merged_all": bool(ms) and merged == len(ms)})
            raw[q]["sets"][name] = {"pool": [short(t) for t in pool], "combinations": rows}
            n, nm, nne = len(combos), len(ms), len(ms_ne)
            sc = [r["ai_killed"] for r in rows]
            sc_ne = [r["ai_killed_without_equivalent"] for r in rows]
            per_req.append({
                "req_id": q, "set": name, "k": k, "pool": len(pool), "combinations": n,
                "mutants": nm,
                "base_score": frac(b_k, nm),
                "ai_min": frac(min(sc), nm) if nm else None,
                "ai_mean": round(sum(sc) / n / nm, 4) if nm else None,
                "ai_max": frac(max(sc), nm) if nm else None,
                "ai_ge_base": frac(sum(a >= b_k for a in sc), n) if nm else None,
                "ai_gt_base": frac(sum(a > b_k for a in sc), n) if nm else None,
                "merged_all_ratio": frac(sum(r["merged_all"] for r in rows), n) if nm else None,
                "mutants_wo_equiv": nne,
                "base_score_wo_equiv": frac(b_k_ne, nne),
                "ai_mean_wo_equiv": round(sum(sc_ne) / n / nne, 4) if nne else None,
                "ai_ge_base_wo_equiv": frac(sum(a >= b_k_ne for a in sc_ne), n) if nne else None,
            })

    # [2] merged: number of requirements fully killed, combos chosen independently per req
    merged = {}
    scored = [q for q in reqs if ms_for(q)]
    for name in sets:
        dist = {0: Fraction(1)}
        lo = hi = 0
        for q in scored:
            rows = raw[q]["sets"][name]["combinations"]
            p = Fraction(sum(r["merged_all"] for r in rows), len(rows))
            lo += p == 1
            hi += p > 0
            nd: dict[int, Fraction] = {}
            for v, w in dist.items():
                nd[v] = nd.get(v, 0) + w * (1 - p)
                nd[v + 1] = nd.get(v + 1, 0) + w * p
            dist = {v: w for v, w in nd.items() if w}
        mean = sum(v * w for v, w in dist.items())
        merged[name] = {"requirements": len(scored), "min": lo, "max": hi, "mean": round(float(mean), 4),
                        "distribution": {str(v): round(float(w), 6) for v, w in sorted(dist.items())},
                        "joint_combinations": prod(len(raw[q]["sets"][name]["combinations"]) for q in scored)}
    orig_merged = sum(killed(ms_for(q), linked[("base", q)] + linked[("ai", q)]) == len(ms_for(q))
                      for q in scored)

    # [4] U2 P-class mutants --------------------------------------------------------
    u2 = []
    by_id = {m["id"]: m for m in mutants}
    for mid in U2_P:
        m = by_id[mid]
        for q in [q for q in reqs if q in m["_targets"]]:
            k = raw[q]["k"]
            row = {"id": mid, "req_id": q, "k": k}
            for name, cand in sets.items():
                pool = cand[q]
                kl = sorted(set(pool) & m["_kill"])
                hit = sum(bool(set(c) & m["_kill"]) for c in combinations(pool, k))
                n = comb(len(pool), k)
                row[f"{name}_killers"] = [short(t) for t in kl]
                row[f"{name}_hit"] = hit
                row[f"{name}_combinations"] = n
                row[f"{name}_ratio"] = frac(hit, n)
            u2.append(row)

    # outputs ------------------------------------------------------------------------
    OUT.mkdir(parents=True, exist_ok=True)
    fields = list(per_req[0])
    with (OUT / "equal_count.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows({k: ("" if v is None else v) for k, v in r.items()} for r in per_req)
    (OUT / "u3_run.json").write_text(json.dumps({
        "started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "inputs": [str(p.relative_to(ROOT)) for p in
                   (MUTANTS_CSV, GATE1_CSV, SUMMARY_CSV, GEN_RESULTS, EQUIV_CSV)],
        "excluded_failed_original": sorted(failed_orig), "equivalent": sorted(equiv),
        "reproduction": repro, "per_requirement": per_req, "merged": merged,
        "merged_original_all_tests": orig_merged, "u2_p": u2, "raw": raw,
    }, indent=1, ensure_ascii=False), encoding="utf-8")
    write_md(repro, per_req, merged, orig_merged, u2, len(scored))
    print("ok", OUT)
    return 0


def fmt(v) -> str:
    return "—" if v is None else (f"{v:.4f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v))


def write_md(repro, per_req, merged, orig_merged, u2, nreq) -> None:
    L = ["# U3: 같은 수 비교 (봉인 후 탐색, 재실행 없음)", "",
         "입력: results/mutants.csv, results/gate1.csv, results/summary.csv, "
         f"gen/runs/{RUN_ID}/results.json, results/explore/u1/equivalence.csv. "
         "AI-0022(원본 실패)는 모든 집합에서 제외. 스크립트: tools/explore/u3/analyze.py", "",
         "## [0] 재현 (summary.csv와 비교)", "",
         "| req | 결함 주입 | 기준 잡음 | 기준 점수 | summary | AI 잡음 | AI 점수 | summary | 일치 |",
         "|---|---|---|---|---|---|---|---|---|"]
    for r in repro:
        L.append(f"| {r['req_id']} | {r['mutants']} | {r['base_killed']} | {fmt(r['base_score'])} | "
                 f"{fmt(r['base_summary'])} | {r['ai_killed']} | {fmt(r['ai_score'])} | "
                 f"{fmt(r['ai_summary'])} | {'예' if r['base_match'] and r['ai_match'] else '아니오'} |")
    L += ["", f"12개 중 일치 {sum(r['base_match'] and r['ai_match'] for r in repro)}.", ""]
    for name, desc in (("A", "생성 대상이 그 요구사항인 AI 테스트"),
                       ("B", "gate1.csv에서 그 요구사항에 연결된 AI 테스트 전부")):
        L += [f"## [1] 같은 수 비교 ({name}: {desc})", "",
              "| req | k | 후보 | 조합 | 결함 주입 | 기준 | AI 최소 | AI 평균 | AI 최대 | AI≥기준 | AI>기준 | 합침 전부 잡음 비율 |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in [r for r in per_req if r["set"] == name]:
            L.append(f"| {r['req_id']} | {r['k']} | {r['pool']} | {r['combinations']} | {r['mutants']} | "
                     f"{fmt(r['base_score'])} | {fmt(r['ai_min'])} | {fmt(r['ai_mean'])} | {fmt(r['ai_max'])} | "
                     f"{fmt(r['ai_ge_base'])} | {fmt(r['ai_gt_base'])} | {fmt(r['merged_all_ratio'])} |")
        L.append("")
    L += ["## [2] 합친 결과: 기준 ∪ AI(k개)로 결함 주입을 전부 잡는 요구사항 수", "",
          f"원래(전체 테스트): {orig_merged} / {nreq}. 요구사항마다 조합을 독립·균등하게 고른 경우의 정확한 분포.", "",
          "| 집합 | 최소 | 평균 | 최대 | 분포 (요구사항 수: 확률) | 전체 조합 수 |", "|---|---|---|---|---|---|"]
    for name, m in merged.items():
        d = ", ".join(f"{k}: {v:.4f}" for k, v in m["distribution"].items())
        L.append(f"| {name} | {m['min']} / {nreq} | {m['mean']} / {nreq} | {m['max']} / {nreq} | {d} | "
                 f"{m['joint_combinations']} |")
    L += ["", "## [3] 참고: U1 동등 결함 주입 8개를 분모에서 뺀 경우", "",
          "| req | 결함 주입 | 기준 | A 평균 | A AI≥기준 | B 평균 | B AI≥기준 |", "|---|---|---|---|---|---|---|"]
    by = {(r["req_id"], r["set"]): r for r in per_req}
    for q in [r["req_id"] for r in repro]:
        a, b = by[(q, "A")], by[(q, "B")]
        L.append(f"| {q} | {a['mutants_wo_equiv']} | {fmt(a['base_score_wo_equiv'])} | {fmt(a['ai_mean_wo_equiv'])} | "
                 f"{fmt(a['ai_ge_base_wo_equiv'])} | {fmt(b['ai_mean_wo_equiv'])} | {fmt(b['ai_ge_base_wo_equiv'])} |")
    L += ["", "## [4] U2 P 분류 결함 주입 10개: 잡는 AI 테스트를 포함하는 k개 조합의 비율", "",
          "| 결함 주입 | req | k | A 잡는 테스트 | A 비율 | B 잡는 테스트 | B 비율 |", "|---|---|---|---|---|---|---|"]
    for r in u2:
        L.append(f"| {r['id']} | {r['req_id']} | {r['k']} | {' '.join(r['A_killers']) or '—'} | "
                 f"{r['A_hit']}/{r['A_combinations']} | {' '.join(r['B_killers']) or '—'} | "
                 f"{r['B_hit']}/{r['B_combinations']} |")
    (OUT / "summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
