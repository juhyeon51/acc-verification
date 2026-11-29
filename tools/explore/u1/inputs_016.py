"""Task 3: raw per-step inputs of the REQ-ACC-016 scenarios (baseline + AI run).

    python tools/explore/u1/inputs_016.py

For every scenario whose `verifies` contains REQ-ACC-016: the actual input of each step
(defaults -> sticky `in` -> `pulse` on the first cycle, C1-2), the expected mode checks,
and prev.mode / mode from running the ORIGINAL library (build-explore/u1/orig).
Flag (★) = a cycle with prev.mode ACTIVE, driver_brake or btn_cancel true, no higher-priority
condition (btn_off, fault_condition incl. plausibility) and no low-speed exit (v_ego < v_off).
Writes results/explore/u1/016_inputs.md.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import BUILD, OUT, ROOT, build_original  # noqa: E402

from runner.scenario_runner import load_scenario, load_target  # noqa: E402

FOLDERS = [("기준", ROOT / "tests/baseline/acc/scenarios"),
           ("AI", ROOT / "gen/runs/20261126T152900Z-856565/scenarios")]
SHOW = ["driver_brake", "btn_cancel", "btn_off", "btn_set", "btn_on", "v_ego", "sensor_valid",
        "engine_fault", "brake_fault"]
MODES = ["OFF", "STANDBY", "ACTIVE_SPEED", "ACTIVE_FOLLOW", "FAULT"]
V_OFF = 5.56


def fnum(x):
    return "NaN" if isinstance(x, float) and math.isnan(x) else f"{x:g}"


def plausible(prev_active: bool, d: dict) -> bool:
    v = d["v_ego"]
    if not (isinstance(v, (int, float)) and not math.isnan(v) and 0.0 <= v <= 70.0):
        return False
    if d["lead_detected"] and d["range_valid"]:
        c, dv = d["c"], d["dv"]
        if math.isnan(c) or math.isnan(dv) or not (0.0 <= c <= 250.0 and -70.0 <= dv <= 70.0):
            return False
    if prev_active:
        vs = d["v_set"]
        if math.isnan(vs) or not (8.33 <= vs <= 41.67):
            return False
    return True   # (4) set_cycle needs prev STANDBY: not relevant for the flag (prev ACTIVE)


def flag(prev_mode: str, d: dict) -> bool:
    prev_active = prev_mode in ("ACTIVE_SPEED", "ACTIVE_FOLLOW")
    if not prev_active or not (d["driver_brake"] or d["btn_cancel"]) or d["btn_off"]:
        return False
    fault = (not d["sensor_valid"]) or d["engine_fault"] or d["brake_fault"] or not plausible(True, d)
    return not fault and not (d["v_ego"] < V_OFF)


def exclusion(prev_mode: str, d: dict) -> list[str]:
    """Why an ACTIVE + (brake or cancel) cycle is not a flag cycle."""
    why = []
    if d["btn_off"]:
        why.append("btn_off")
    if (not d["sensor_valid"]) or d["engine_fault"] or d["brake_fault"] or not plausible(True, d):
        why.append("고장")
    if d["v_ego"] < V_OFF:
        why.append(f"저속(v_ego {fnum(d['v_ego'])})")
    return why


def cell(name, first, rest, pulse):
    v = first[name]
    s = ("T" if v else "·") if isinstance(v, bool) else fnum(v)
    if name in pulse and rest is not None and rest[name] != v:
        s += "ᵖ"
    return s


def mode_checks(st: dict) -> str:
    parts = []
    for where, tag in (("expect", "∀"), ("expect_last", "끝"), ("expect_eventually", "∃")):
        for c in st.get(where) or []:
            if c.get("out") == "mode":
                op = "=" if "eq" in c else "≠"
                parts.append(f"{tag}{op}{c.get('eq', c.get('ne'))}")
    return " ".join(parts) or "—"


def main() -> int:
    lib = BUILD / "orig" / "libacc.so"
    if not lib.exists():
        lib = build_original()
    t = load_target("acc", lib)
    md = ["# REQ-ACC-016 시나리오의 단계별 실제 입력 (U1 작업 3)", "",
          "봉인 후 탐색(U1). `tools/explore/u1/inputs_016.py`가 생성. 입력은 defaults → 이전 단계 `in`(유지) → "
          "이번 `in` → 첫 주기에만 `pulse`(C1-2)를 반영한 값이다. 값 뒤의 ᵖ는 pulse라 그 단계의 첫 주기에만 "
          "그 값이고 둘째 주기부터 유지 값으로 돌아간다는 뜻이다.", "",
          "- prev.mode / mode(실제): 원본 라이브러리(build-explore/u1/orig)로 실행한 값. 단계의 첫 주기 기준, "
          "단계 안에서 바뀌면 `a→b`.",
          "- 기대 mode: 그 단계의 mode 검사. ∀ = expect(모든 주기), 끝 = expect_last, ∃ = expect_eventually.",
          "- ★: 그 단계의 어떤 주기에서 \"prev.mode가 ACTIVE이고 driver_brake 또는 btn_cancel이 true이며, "
          "더 높은 순위 조건(btn_off, fault_condition = ¬sensor_valid ∨ engine_fault ∨ brake_fault ∨ ¬plausible)과 "
          "저속 해제(v_ego < v_off = 5.56)가 없음\"이 성립. 괄호 안은 그 주기 번호.", ""]
    summary = []
    for group, folder in FOLDERS:
        for p in sorted(folder.glob("*.json")):
            s = load_scenario(p)
            if "REQ-ACC-016" not in s.get("verifies", []):
                continue
            md += [f"## {s['id']} ({group})", "",
                   f"- 제목: {s.get('title', '')}",
                   f"- verifies: {', '.join(s['verifies'])}",
                   f"- 파일: `{p.relative_to(ROOT).as_posix()}`", ""]
            md.append("| 단계 | 주기 | repeat | " + " | ".join(SHOW) + " | prev.mode(실제) | 기대 mode | mode(실제) | ★ |")
            md.append("|" + "---|" * (len(SHOW) + 7))
            state = t.init()
            held = dict(s.get("defaults") or {})
            cyc = 0
            flagged, excluded = [], []
            for i, st in enumerate(s["steps"]):
                held.update(st.get("in") or {})
                pulse = st.get("pulse") or {}
                rep = st.get("repeat", 1)
                first = {**held, **pulse}
                rest = dict(held) if rep > 1 else None
                prev_modes, modes, hits, excl = [], [], [], []
                for r in range(rep):
                    d = {**held, **(pulse if r == 0 else {})}
                    dv = {k: (math.nan if v == "NaN" else v) for k, v in d.items()}
                    pm = MODES[state.mode]
                    vals = []
                    for f in t.fields["input"]:
                        v = dv[f]
                        if t.fields["input"][f]["type"] == "bool":
                            vals.append(bool(v))
                        else:
                            vals.append(float(v))
                    out, state = t.step(state, t.Input(*vals))
                    prev_modes.append(pm)
                    modes.append(MODES[out.mode])
                    if flag(pm, dv):
                        hits.append(cyc + r)
                    elif pm.startswith("ACTIVE") and (dv["driver_brake"] or dv["btn_cancel"]):
                        what = "+".join(k for k in ("driver_brake", "btn_cancel") if dv[k])
                        excl.append(f"주기 {cyc + r}: {what} 있으나 {', '.join(exclusion(pm, dv))}")
                firstv = {k: (math.nan if v == "NaN" else v) for k, v in first.items()}
                restv = {k: (math.nan if v == "NaN" else v) for k, v in rest.items()} if rest else None

                def span(xs):
                    u = list(dict.fromkeys(xs))
                    return "→".join(u)
                cycles = f"{cyc}" if rep == 1 else f"{cyc}–{cyc + rep - 1}"
                star = f"★ ({', '.join(map(str, hits))})" if hits else ""
                if hits:
                    flagged.append((i, hits, mode_checks(st)))
                excluded.extend(excl)
                md.append(f"| {i} | {cycles} | {rep} | " + " | ".join(cell(n, firstv, restv, pulse) for n in SHOW)
                          + f" | {span(prev_modes)} | {mode_checks(st)} | {span(modes)} | {star} |")
                cyc += rep
            md.append("")
            if flagged:
                md.append("★ 단계: " + "; ".join(f"단계 {i} 주기 {h} (mode 검사: {mc})" for i, h, mc in flagged))
            else:
                md.append("★ 단계 없음.")
            md.append("")
            summary.append((s["id"], group, flagged, excluded))
    md += ["## 요약", "", "| 시나리오 | 그룹 | ★ 단계 | ACTIVE에서 브레이크/CANCEL이 있었지만 ★가 아닌 주기 (이유) |",
           "|---|---|---|---|"]
    for sid, g, fl, ex in summary:
        md.append(f"| {sid} | {g} | " + ("; ".join(f"단계 {i} (주기 {', '.join(map(str, h))}, mode 검사 {mc})"
                                                    for i, h, mc in fl) if fl else "없음")
                  + " | " + ("; ".join(ex) if ex else "—") + " |")
    n_flag = sum(bool(fl) for _, _, fl, _ in summary)
    md += ["", f"016 시나리오 {len(summary)}개 중 ★ 단계가 있는 시나리오: {n_flag}개.", ""]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "016_inputs.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md[-(len(summary) + 6):]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
