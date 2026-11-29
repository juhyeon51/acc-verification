"""U8 phase 1: reference-model verdicts from in.* and scenario JSON only (no outputs/).

    .venv/bin/python tools/explore/u8/phase1.py

An audit hook records every file opened under the repo and aborts if anything under
build-explore/u8/outputs/ is opened. Steps:
  [1] sample reproduction: ref_model.main (unchanged) on the 8 sample tests with the new
      inputs; every row is compared with results/sample_check_detail.md (step, cycle, kind,
      out, AI expect, why, correct value, verdict) and results/sample_check.csv (8/8 정답).
      Any difference stops the script before [2].
  [2] all 98 scenarios through judge_ext.main_ext (ref_model.step unchanged). Loose flag.
Writes build-explore/u8/phase1.json.
"""
from __future__ import annotations

import csv
import json
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

OPENED: list[str] = []
_OUT_PREFIX = str(C.OUTPUTS.resolve())


def _audit(ev, args):
    if ev == "open" and isinstance(args[0], (str, Path)):
        p = str(Path(args[0]).resolve()) if not str(args[0]).startswith("/proc") else str(args[0])
        if p.startswith(_OUT_PREFIX):
            raise RuntimeError(f"phase 1 must not open outputs/: {p}")
        if p.startswith(str(C.ROOT)) and "/.venv/" not in p and "__pycache__" not in p:
            OPENED.append(str(Path(p).relative_to(C.ROOT)))


sys.addaudithook(_audit)

import judge_ext as J  # noqa: E402
import ref_model as R  # noqa: E402  (results/explore/sample_check_model/ref_model.py)

# requirement text fixes target_accel / time_gap by a range vs an exact value (U6 table, copied)
RANGE_REQS = {f"REQ-ACC-{n}" for n in ("011", "020", "023", "024", "025", "036")}
EXACT_REQS = {f"REQ-ACC-{n}" for n in ("009", "017", "022", "026", "027", "028", "029", "034", "035")}
OPS = {"eq": "=", "le": "≤", "lt": "<", "ge": "≥", "gt": ">", "in": "∈", "ne": "≠"}


def fmt(x):  # same as sample_check_model/report.py
    if isinstance(x, bool):
        return str(x).lower()
    if isinstance(x, float):
        return f"{x:.6g}"
    if isinstance(x, list):
        return "[" + ", ".join(fmt(y) for y in x) + "]"
    return str(x)


def loose(it) -> bool | None:
    """Accepted set wider than the single requirement value (only for 정답 items)."""
    if it["verdict"] != "정답":
        return None
    op = it["op"]
    if op == "eq":
        return False
    if op == "in":
        return it["ai"][1] > it["ai"][0]
    if op == "ne":
        return not isinstance(it["correct"], bool)
    return True  # le, lt, ge, gt


def parse_detail() -> dict[str, list[dict]]:
    """Rows of results/sample_check_detail.md per sample (split on unescaped '|')."""
    text = (C.ROOT / "results" / "sample_check_detail.md").read_text(encoding="utf-8")
    out, cur = {}, None
    for line in text.splitlines():
        m = re.match(r"^## (\d{4}) — ", line)
        if m:
            cur = m.group(1)
            out[cur] = []
            continue
        if cur and line.startswith("| ") and not line.startswith("| step"):
            cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line)[1:-1]]
            out[cur].append(dict(zip(["step", "cycle", "kind", "out", "ai", "why", "correct",
                                      "verdict", "reqs", "impl"], cells)))
    return out


def sample_reproduction() -> dict:
    sdir = C.BUILD / "sample_inputs"
    if sdir.exists():
        shutil.rmtree(sdir)
    sdir.mkdir()
    for s in C.SAMPLE:
        shutil.copy(C.INPUTS / f"AI-{C.RUN_ID}-{s}.csv", sdir / f"{s}.csv")
    sp = C.BUILD / "sample_phase1.json"
    R.main(str(C.AI_DIR), str(sdir), C.SAMPLE, str(sp))
    got = json.loads(sp.read_text(encoding="utf-8"))
    ref = parse_detail()
    with (C.ROOT / "results" / "sample_check.csv").open(encoding="utf-8") as f:
        csv_verdict = {r["test_id"].split("-")[-1]: r["기대값 판정"] for r in csv.DictReader(f)}
    per, diffs = {}, []
    for s in C.SAMPLE:
        a, b = got[s]["items"], ref[s]
        n_ok = sum(x["verdict"] == "정답" for x in a)
        if len(a) != len(b):
            diffs.append(f"{s}: item count {len(a)} vs detail {len(b)}")
        for x, y in zip(a, b):
            mine = {"step": str(x["step"]), "cycle": str(x["cycle"]), "kind": x["kind"], "out": x["out"],
                    "ai": f"{OPS[x['op']]} {fmt(x['ai'])}", "why": x["why"], "correct": fmt(x["correct"]),
                    "verdict": x["verdict"]}
            for k, v in mine.items():
                if v != y[k]:
                    diffs.append(f"{s} step {x['step']} cycle {x['cycle']} {x['out']}: {k} {v!r} vs {y[k]!r}")
        test_verdict = "정답" if n_ok == len(a) else "오답"
        if test_verdict != csv_verdict[s]:
            diffs.append(f"{s}: test verdict {test_verdict} vs sample_check.csv {csv_verdict[s]}")
        per[s] = {"items": len(a), "정답": n_ok, "detail_rows": len(b), "test_verdict": test_verdict,
                  "sample_check_csv": csv_verdict[s]}
    return {"per_sample": per, "total_items": sum(p["items"] for p in per.values()),
            "tests_correct": sum(p["test_verdict"] == "정답" for p in per.values()), "diffs": diffs,
            "fields_compared": ["step", "cycle", "kind", "out", "AI expect", "why", "correct value", "verdict"]}


def main() -> None:
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rep = sample_reproduction()
    print(f"[1] sample: {rep['total_items']} items, {rep['tests_correct']}/8 정답, diffs {len(rep['diffs'])}")
    if rep["diffs"] or rep["total_items"] != 245 or rep["tests_correct"] != 8:
        C.PHASE1.write_text(json.dumps({"started": started, "sample_reproduction": rep, "stopped": True},
                                       ensure_ascii=False, indent=1), encoding="utf-8")
        for d in rep["diffs"][:30]:
            print("  ", d)
        raise SystemExit("sample reproduction differs: stopped before full judging")

    scns = C.scenario_paths()
    group = {sid: g for g, sid, _ in scns}
    raw = C.BUILD / "phase1_raw.json"
    J.main_ext([(sid, str(p)) for _, sid, p in scns], str(C.INPUTS), str(raw))
    d = json.loads(raw.read_text(encoding="utf-8"))

    # same verdicts as ref_model.main on the 8 samples (extension must not change them)
    smp = json.loads((C.BUILD / "sample_phase1.json").read_text(encoding="utf-8"))
    ext_same = all(
        [{k: v for k, v in it.items() if k != "tol"} for it in d[f"AI-{C.RUN_ID}-{s}"]["items"]] == smp[s]["items"]
        for s in C.SAMPLE)
    for sid, v in d.items():
        v["group"] = group[sid]
        for it in v["items"]:
            it["loose"] = loose(it)
            r = it["req"]
            it["req_form"] = "range" if r in RANGE_REQS else "exact" if r in EXACT_REQS else ""
    C.PHASE1.write_text(json.dumps({
        "started": started, "sample_reproduction": rep, "ext_same_as_ref_main_on_sample": ext_same,
        "files_opened": sorted(set(OPENED)), "scenarios": d,
    }, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    n = sum(len(v["items"]) for v in d.values())
    print(f"[2] {len(d)} scenarios, {n} items; ext==ref_main on sample: {ext_same}; "
          f"outputs/ opened: {any('outputs' in p for p in OPENED)}")


if __name__ == "__main__":
    main()
