"""U2: where AI tests caught, and why baseline tests missed, the 18 AI-only mutants.

    python tools/explore/u2/analyze.py

Task 1: run each killed_by_ai test on the mutant library; record its first failing cycle and
        check (out, form, expected, actual, req field) and the phase vs. the main event.
Task 2: for each baseline test of the mutant's pilot targets, feed the same inputs to the
        original and the mutant, compare all 7 outputs every cycle, classify:
          P        no output ever differs
          Q-pre    differs only on cycles before the main event, no check on that output there
          Q-post   same, only after the main event
          Q-other  differs only where no check on that output exists (otherwise)
          R        some differing (cycle, output) has a check, which passed with the mutant value
Task 3: positive controls M0012, M0014, M0029, M0030 (expected Q-pre, Q-pre, Q-pre, Q-post).
Writes results/explore/u2/ai_only_causes.csv, summary.md, ai_only_run.json.
"""
from __future__ import annotations

import csv
import json
import math
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as c  # noqa: E402

from runner.scenario_runner import run_scenario  # noqa: E402

FIELDS = ["id", "req", "function", "operator", "change", "ai_killer", "ai_fail_cycle", "ai_fail_out",
          "ai_expect", "ai_actual", "ai_expect_req", "ai_fail_phase",
          "base_test", "base_class", "first_diff_cycle", "diff_out", "orig_value", "mut_value",
          "base_expect_at_diff",
          # extra columns (not in the requested list)
          "role", "event_req", "event_cycle", "event_rule", "note"]

CLASS_KEY = {"Q-pre": "Q-전", "Q-post": "Q-후", "Q-other": "Q-기타", "P": "P", "R": "R"}


def same(a, b) -> bool:
    return a == b or (isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b))


def fmt(v) -> str:
    return repr(v) if isinstance(v, float) else str(v)


def killer_ids(cell: str) -> list[str]:
    return [tok.split("(")[0] for tok in cell.split()]


def base_ids(targets: list[str]) -> list[Path]:
    out = []
    for p in sorted(c.BASE_DIR.glob("BL-*.json")):
        s = c.load(p)
        if set(s["verifies"]) & set(targets) & set(c.TARGET_REQS):
            out.append(p)
    return out


def ai_task(m, mrow, path: Path, orig: Path, mlib: Path) -> dict:
    scn = c.load(path)
    r_orig = run_scenario(scn, orig)
    r_mut = run_scenario(scn, mlib)
    ev_req = c.event_req(scn, m.targets)
    traj = c.trajectory(scn, orig)
    ev, rule = c.main_event(ev_req, traj)
    rec = {"test": scn["id"], "title": scn["title"], "verifies": scn["verifies"],
           "orig_outcome": r_orig.outcome, "mut_outcome": r_mut.outcome,
           "event_req": ev_req, "event_cycle": ev, "event_rule": rule,
           "failures": [{"step": f.step, "cycle": f.cycle, "where": f.where, "check": f.check,
                         "req": f.req, "actual": fmt(f.actual)} for f in r_mut.failures]}
    if r_mut.outcome != "fail" or r_orig.outcome != "pass":
        rec["mismatch"] = True
        return rec
    first = min(r_mut.failures, key=lambda f: f.cycle)
    same_cycle = [f for f in r_mut.failures if f.cycle == first.cycle]
    rec["first"] = {"cycle": first.cycle, "out": first.check["out"], "where": first.where,
                    "form": c.expect_form(first.check), "actual": fmt(first.actual),
                    "req": first.req or "", "phase": c.phase(first.cycle, ev),
                    "n_failures_same_cycle": len(same_cycle),
                    "orig_value_at_cycle": fmt(traj[first.cycle]["out"][first.check["out"]])}
    return rec


def base_task(path: Path, m, orig: Path, mlib: Path) -> dict:
    scn = c.load(path)
    to, tm = c.trajectory(scn, orig), c.trajectory(scn, mlib)
    ev_req = c.event_req(scn, m.targets)
    ev, rule = c.main_event(ev_req, to)
    outcome = {"orig": run_scenario(scn, orig).outcome, "mut": run_scenario(scn, mlib).outcome}
    diffs = []   # (cycle, out, orig, mut, checks on that out at that cycle)
    for a, b in zip(to, tm):
        for n in c.OUT_FIELDS:
            if not same(a["out"][n], b["out"][n]):
                chks = [{"where": x["where"], "form": c.expect_form(x["chk"]), "req": x["chk"].get("req", ""),
                         "ok_mut": y["ok"]}
                        for x, y in zip(a["checks"], b["checks"]) if x["chk"]["out"] == n]
                diffs.append({"cycle": a["cycle"], "step": a["step"], "out": n, "orig": fmt(a["out"][n]),
                              "mut": fmt(b["out"][n]), "checks": chks, "phase": c.phase(a["cycle"], ev)})
    if not diffs:
        cls = "P"
    elif any(d["checks"] for d in diffs):
        cls = "R"
    else:
        phases = {d["phase"] for d in diffs}
        cls = "Q-pre" if phases == {"pre"} else "Q-post" if phases == {"post"} else "Q-other"
    rec = {"test": scn["id"], "title": scn["title"], "class": cls, "outcome": outcome,
           "event_req": ev_req, "event_cycle": ev, "event_rule": rule, "cycles": len(to),
           "diff_cycles": sorted({d["cycle"] for d in diffs}),
           "diff_phases": dict(Counter(d["phase"] for d in diffs)),
           "diff_outputs": dict(Counter(d["out"] for d in diffs)), "diffs": diffs}
    if diffs:
        fc = diffs[0]["cycle"]
        at = [d for d in diffs if d["cycle"] == fc]
        rec["first_diff"] = {"cycle": fc, "phase": c.phase(fc, ev), "outs": [d["out"] for d in at],
                             "orig": [d["orig"] for d in at], "mut": [d["mut"] for d in at],
                             "checks": [ch for d in at for ch in d["checks"]]}
        if cls == "R":
            w = next(d for d in diffs if d["checks"])
            rec["r_witness"] = w
    return rec


def representative(classes: list[str]) -> str:
    cnt = Counter(classes)
    if len(cnt) == 1:
        return classes[0]
    return ", ".join(f"{k}×{v}" for k, v in sorted(cnt.items()))


def main() -> int:
    t0 = time.perf_counter()
    rows = c.selected_rows()
    ids = [r["id"] for r in rows]
    if len(ids) != 18 or not set(c.CONTROL_IDS) <= set(ids):
        raise SystemExit(f"selection mismatch: {ids}")
    ms = c.mutants_by_id(ids)
    orig = c.build_original()
    run = {"started": time.strftime("%Y-%m-%dT%H:%M:%S"), "git_head": subprocess.run(
        ["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=c.ROOT).stdout.strip(),
        "event_rules": {k: [v[0], v[2]] for k, v in c.EVENT_RULES.items()}, "mutants": {}}
    csv_rows = []
    for row in rows:
        m = ms[row["id"]]
        mlib = c.build_mutant(m)
        role = "control" if m.id in c.CONTROL_IDS else "target"
        pilot = [t for t in m.targets if t in c.TARGET_REQS]
        common = {"id": m.id, "req": " ".join(m.targets), "function": m.function, "operator": m.operator,
                  "change": f"{m.original} -> {m.replacement}", "role": role}
        ai = [ai_task(m, row, c.AI_DIR / f"{k}.json", orig, mlib) for k in killer_ids(row["killed_by_ai"])]
        base = [base_task(p, m, orig, mlib) for p in base_ids(m.targets)]
        if len(base) != int(row["tests_run_base"]):
            raise SystemExit(f"{m.id}: {len(base)} baseline tests != tests_run_base {row['tests_run_base']}")
        for b in base:
            if b["outcome"] != {"orig": "pass", "mut": "pass"}:
                raise SystemExit(f"{m.id} {b['test']}: baseline outcome {b['outcome']} (expected pass/pass)")
        for a in ai:
            if a.get("mismatch"):
                raise SystemExit(f"{m.id} {a['test']}: orig {a['orig_outcome']} mut {a['mut_outcome']} "
                                 "(expected pass/fail as in mutants.csv)")
        rep = representative([b["class"] for b in base])
        other_req = [a["test"] for a in ai if a["first"]["req"] and a["first"]["req"] not in m.targets]
        no_req = [a["test"] for a in ai if not a["first"]["req"]]
        run["mutants"][m.id] = {**common, "pilot_targets": pilot, "representative": rep,
                                "ai": ai, "base": base, "ai_other_req": other_req, "ai_no_req": no_req}
        for a in ai:
            f = a["first"]
            note = f"{f['where']}; orig value {f['orig_value_at_cycle']}"
            if f["n_failures_same_cycle"] > 1:
                note += f"; {f['n_failures_same_cycle']} failing checks on this cycle"
            csv_rows.append({**common, "ai_killer": a["test"], "ai_fail_cycle": f["cycle"], "ai_fail_out": f["out"],
                             "ai_expect": f["form"], "ai_actual": f["actual"], "ai_expect_req": f["req"],
                             "ai_fail_phase": f["phase"], "event_req": a["event_req"],
                             "event_cycle": a["event_cycle"], "event_rule": a["event_rule"], "note": note})
        for b in base:
            r = {**common, "base_test": b["test"], "base_class": kr(b["class"]), "event_req": b["event_req"],
                 "event_cycle": b["event_cycle"], "event_rule": b["event_rule"]}
            if "first_diff" in b:
                fd = b["first_diff"]
                r.update(first_diff_cycle=fd["cycle"], diff_out=" ".join(fd["outs"]), orig_value=" ".join(fd["orig"]),
                         mut_value=" ".join(fd["mut"]),
                         base_expect_at_diff=" | ".join(f"{ch['where']} {ch['form']}" for ch in fd["checks"]))
                note = f"diff cycles {b['diff_cycles'][0]}..{b['diff_cycles'][-1]} ({len(b['diff_cycles'])}); phases {b['diff_phases']}"
                if "r_witness" in b:
                    w = b["r_witness"]
                    note += (f"; R witness cycle {w['cycle']} {w['out']} {w['orig']}->{w['mut']} "
                             f"under {' | '.join(ch['where'] + ' ' + ch['form'] for ch in w['checks'])}")
                r["note"] = note
            csv_rows.append(r)
    c.OUT.mkdir(parents=True, exist_ok=True)
    with (c.OUT / "ai_only_causes.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(csv_rows)
    run["seconds"] = round(time.perf_counter() - t0, 2)
    (c.OUT / "ai_only_run.json").write_text(json.dumps(run, ensure_ascii=False, indent=1), encoding="utf-8")
    write_summary(run)
    print(f"done in {run['seconds']} s")
    return 0


def write_summary(run: dict) -> None:
    ms = run["mutants"]
    L = ["# U2: AI 테스트만 잡은 결함 주입 18개 (봉인 후 탐색)", "",
         "생성: tools/explore/u2/analyze.py (원자료 ai_only_run.json, 행 단위 ai_only_causes.csv). "
         f"git HEAD {run['git_head'][:7]}.", "",
         "분류: P 입력 빈칸 / Q-전·Q-후 주 사건 전·후 주기에만 출력 차이, 그 출력의 expect 없음 / "
         "Q-기타 그 밖의 expect 없는 차이 / R 차이 주기에 expect가 있으나 결함 값도 통과.", "",
         "## 양성 대조", "", "| id | 기대 | 결과 | 일치 |", "|---|---|---|---|"]
    for mid in c.CONTROL_IDS:
        exp, got = c.CONTROL_EXPECTED[mid], ms[mid]["representative"]
        L.append(f"| {mid} | {CLASS_KEY[exp]} | {kr(got)} | {'예' if got == exp else '아니오'} |")
    L += ["", "## 대표 분류 (18개)", "",
          "| 구분 | id | 요구사항(대상) | 함수 | 변경 | 기준 테스트 분류 | 대표 분류 | AI 첫 실패(테스트: 주기, out, 기대, 실제, req, 단계) |",
          "|---|---|---|---|---|---|---|---|"]
    for mid, d in ms.items():
        per = ", ".join(f"{b['test']} {kr(b['class'])}" for b in d["base"])
        ai = "<br>".join(f"{a['test'][-4:]}: c{a['first']['cycle']} {a['first']['out']} {a['first']['form']} "
                         f"실제 {a['first']['actual']} req={a['first']['req'] or '-'} {a['first']['phase']}"
                         for a in d["ai"])
        L.append(f"| {'대조' if d['role'] == 'control' else '대상'} | {mid} | {' '.join(d['pilot_targets'])} | "
                 f"{d['function'].split('::')[-1]} | {d['operator']} `{d['change'].replace('|', '¦')}` | {per} | "
                 f"{kr(d['representative'])} | {ai} |")
    for title, sel in (("대상 14개", lambda d: d["role"] == "target"), ("18개 전체", lambda d: True)):
        sub = [d for d in ms.values() if sel(d)]
        L += ["", f"## 분류별 개수 ({title}, 대표 분류 기준)", "", "| 대표 분류 | 개수 | id |", "|---|---|---|"]
        cnt: dict[str, list[str]] = {}
        for d in sub:
            cnt.setdefault(kr(d["representative"]), []).append(d["id"])
        for k, v in sorted(cnt.items()):
            L.append(f"| {k} | {len(v)} | {' '.join(v)} |")
        bc = Counter(kr(b["class"]) for d in sub for b in d["base"])
        L += ["", f"기준 테스트 단위 ({sum(bc.values())}건): " + ", ".join(f"{k} {v}" for k, v in sorted(bc.items()))]
    L += ["", "## 요구사항별 개수 (대상 14개, 파일럿 대상 요구사항 기준)", "",
          "| 요구사항 | 결함 주입 수 | 대표 분류 |", "|---|---|---|"]
    byreq: dict[str, list] = {}
    for d in ms.values():
        if d["role"] == "target":
            for r in d["pilot_targets"]:
                byreq.setdefault(r, []).append(d)
    for r, ds in sorted(byreq.items()):
        L.append(f"| {r} | {len(ds)} | {', '.join(d['id'] + ' ' + kr(d['representative']) for d in ds)} |")
    L += ["", "## AI가 다른 요구사항의 expect(req 필드)로 잡은 경우", ""]
    for title, sel in (("대상 14개", lambda d: d["role"] == "target"), ("18개 전체", lambda d: True)):
        sub = [d for d in ms.values() if sel(d)]
        pairs = [(d["id"], a) for d in sub for a in d["ai"]]
        other = [(i, a) for i, a in pairs if a["first"]["req"] and a["first"]["req"] not in ms[i]["req"].split()]
        none = [(i, a) for i, a in pairs if not a["first"]["req"]]
        mut_any = sorted({i for i, _ in other})
        mut_all = [d["id"] for d in sub if d["ai"] and all(a["first"]["req"] and a["first"]["req"] not in d["req"].split()
                                                          for a in d["ai"])]
        L.append(f"- {title}: (결함 주입, AI 킬러) 쌍 {len(pairs)}개 중 첫 실패 expect의 req가 결함 주입 targets 밖인 쌍 "
                 f"{len(other)}개, req 필드 없음 {len(none)}개. 그런 쌍이 하나 이상인 결함 주입 {len(mut_any)}개"
                 f"({' '.join(mut_any) or '-'}), 모든 킬러가 그런 결함 주입 {len(mut_all)}개({' '.join(mut_all) or '-'}).")
        for i, a in other:
            L.append(f"  - {i} {a['test'][-4:]}: req={a['first']['req']} (targets {ms[i]['req']})")
    L += ["", "## 주 사건 판정 방법", "",
          "원본 라이브러리 궤적에서, 시나리오의 사건 요구사항(결함 주입 targets 중 파일럿 대상이면서 시나리오 verifies에 있는 것) "
          "조건이 처음 성립하는 주기. prev는 그 주기 직전 상태, out은 원본 출력. 주조건이 한 번도 성립하지 않으면(부정 테스트) "
          "제목의 촉발 입력 기준 보조 규칙을 쓴다.", "", "| 요구사항 | 주조건 | 보조 규칙 |", "|---|---|---|"]
    for k, (p, f) in run["event_rules"].items():
        L.append(f"| {k} | {p} | {f or '-'} |")
    used = Counter(x["event_rule"].split(":")[0] for d in ms.values() for x in d["ai"] + d["base"])
    L += ["", "적용 횟수(시나리오×결함 주입): " + ", ".join(f"{k} {v}" for k, v in used.items())]
    (c.OUT / "summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def kr(cls: str) -> str:
    for k, v in CLASS_KEY.items():
        cls = cls.replace(k, v)
    return cls


if __name__ == "__main__":
    sys.exit(main())
