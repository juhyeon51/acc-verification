import json, sys
sp = sys.argv[1]
d = json.load(open(f"{sp}/phase2.json"))
OPS = {"eq": "=", "le": "≤", "lt": "<", "ge": "≥", "gt": ">", "in": "∈"}
def fmt(x):
    if isinstance(x, bool): return str(x).lower()
    if isinstance(x, float): return f"{x:.6g}"
    if isinstance(x, list): return "[" + ", ".join(fmt(y) for y in x) + "]"
    return str(x)
REQ_BY_OUT = {"mode": None, "target_accel": None, "fault_indicator": "REQ-ACC-030",
              "deactivation_notice": "REQ-ACC-031", "vehicle_detected": "REQ-ACC-032",
              "takeover_request": "REQ-ACC-033", "time_gap": "REQ-ACC-017/035"}
def reqs(it):
    w = it["why"]
    ids = []
    import re
    for m in re.findall(r"(?:REQ-ACC-)?\b(0\d\d)\b(?=[:(]|\b)", w.split(";")[0] if it["out"] != "mode" else w):
        ids.append("REQ-ACC-" + m)
    if it["out"] == "target_accel": ids += ["REQ-ACC-023", "REQ-ACC-024"]
    if it["out"] == "mode": ids.append("REQ-ACC-016")
    seen = []
    [seen.append(x) for x in ids if x not in seen]
    return ", ".join(seen)
L = []
L.append("# AI 테스트 표본 8개 기대값 판정 (초안)\n")
L.append("Claude Code 판정, 학생 검토 대기. 작성 2026-11-27.\n")
L.append("## 방법\n")
L.append("- 정답 근거: requirements/requirements.yaml(req-v1.0)만. src/, tests/baseline/, tests/explore/는 열지 않았다.")
L.append("- 입력: results/sample_traces/<번호>.csv의 in.* 열만. prev.mode, a_prev, prev.time_gap, 고지 진입 주기는 initial_state(OFF, 0.0, 1.5)부터 직접 이어 계산했다.")
L.append("- 1단계(out.* 미사용): 요구사항을 옮긴 기준 모델로 매 주기 7개 출력을 계산하고, expect 하나하나를 판정했다. repeat 단계는 해당 주기를 모두 판정했다(expect_last는 마지막 주기만).")
L.append("- 모드 전환은 prev.mode로, 출력은 전환 후 mode로 판정(meta.timing). 동시 조건은 definitions.priority(REQ-ACC-016) 순서.")
L.append("- 실수 비교는 definitions.tolerance = 1e-6(docs/interfaces.md C1-3와 같이 너그러운 방향).")
L.append("- 2단계: 계산을 끝낸 뒤 out.*와 비교해 \"구현 일치\" 열을 채웠다. 모든 표본·모든 주기·출력 7개 전부에서 계산값 = out.* 였다.")
L.append("- 판정 기준: 요구사항이 정하는 값이 AI 기대 조건을 만족하면 정답. 범위(in, le, lt) 기대는 요구사항 값보다 느슨할 수 있으며, 그런 경우 비고에 \"느슨함\"이라 적었다(오답 아님).\n")
L.append("## 요약\n")
L.append("| 표본 | verifies | expect 판정 수 | 정답 | 오답 | 판정 불가 | 구현 일치 | 통과했지만 틀림(D) |")
L.append("|---|---|---|---|---|---|---|---|")
for sid, v in d.items():
    it = v["items"]
    L.append(f"| {sid} | {', '.join(v['verifies'])} | {len(it)} | {sum(x['verdict']=='정답' for x in it)} | "
             f"{sum(x['verdict']=='오답' for x in it)} | {sum(x['verdict']=='판정 불가' for x in it)} | "
             f"{sum(x['impl_match'] for x in it)}/{len(it)} | 0 |")
L.append("")
NOTES = {
 "0036": "step 2의 le 2.0은 요구사항 값(0.125→2.0 증가 후 포화)보다 느슨함. 정확값 검사는 expect_last eq 2.0이 맡는다.",
 "0037": "le/eq 3.3333333333은 A_max = 10/3의 잘린 값. 차이 3.3e-11 < tol이라 정답. step 1 note의 \"속도 제어 항(12.67)\"은 계산상 0.4×(40−10)=12.0이다(note는 판정 대상 아님, 기대값에는 영향 없음).",
 "0041": "모든 in 범위는 REQ-ACC-025의 누적 구간으로 정해져 REQ-ACC-022의 정확값(주기당 +0.125: 0.125, 0.25, …, 2.0)보다 느슨함.",
 "0021": "v_ego = 8.33 = v_low 경계. REQ-ACC-011은 \"≤\"이므로 금지 적용. le 0.0은 정확값 0.0보다 느슨함.",
 "0056": "step 2의 lt −0.125는 정확값(−0.25, −0.375, −0.5, −0.625)보다 느슨함. step 0에는 expect가 없다.",
 "0004": "OFF 버튼 + 모든 다른 전환 조건 동시 입력. priority 최상위 OFF 버튼(REQ-ACC-004).",
 "0046": "SET 직후 주기 a_prev(=STANDBY 출력 0.0) 기준 변화율 제한 −0.125, 저속 해제 주기 da_max는 그 주기 v_ego=5.0으로 0.25.",
 "0051": "진입 주기 k = cycle 7, k..k+39(cycle 7~46) true, k+40(cycle 47) false.",
}
for sid, v in d.items():
    L.append(f"## {sid} — {v['title']}\n")
    L.append(f"- ID: {v['id']} / verifies: {', '.join(v['verifies'])}")
    if sid in NOTES: L.append(f"- 비고: {NOTES[sid]}")
    L.append("")
    L.append("| step | cycle | 종류 | 출력 | AI 기대 | 요구사항 대입 계산 | 올바른 값 | 판정 | 근거 REQ | 구현 일치 (out.*) |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for it in v["items"]:
        why = it["why"].replace("|", "\\|")
        L.append(f"| {it['step']} | {it['cycle']} | {it['kind']} | {it['out']} | {OPS[it['op']]} {fmt(it['ai'])} | {why} | "
                 f"{fmt(it['correct'])} | {it['verdict']} | {reqs(it)} | {'일치' if it['impl_match'] else '불일치 ('+fmt(it['impl'])+')'} |")
    L.append("")
open("results/sample_check_detail.md", "w").write("\n".join(L) + "\n")
