"""Comparison-side extension of results/explore/sample_check_model/ref_model.py (U8).

The computation (ref_model.step, parse, TOL, initial prev) is imported unchanged.
Only the verdict comparison is extended. check_ext / main_ext are copies of
ref_model.check / ref_model.main with these minimal changes (diff in summary.md):
  - check_ext: 'ne' added (exact inequality, same as runner/scenario_runner.py _judge);
    per-check 'tol' honoured (runner default 1e-6 = ref_model.TOL).
  - main_ext: scenarios given as (id, path) pairs so baseline files can be read;
    per-check tol passed to check_ext; a cycle the model cannot compute is "판정 불가".
"""
import csv
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "results" / "explore" / "sample_check_model"))
from ref_model import TOL, parse, step  # noqa: E402,F401  (computation reused as is)


def check_ext(op, exp, x, tol=TOL):
    if op == "eq":
        if isinstance(x, float):
            return abs(x - exp) <= tol
        return x == exp
    if op == "ne":
        return x != exp
    if op == "le":
        return x <= exp + tol
    if op == "lt":
        return x < exp + tol
    if op == "ge":
        return x >= exp - tol
    if op == "gt":
        return x > exp - tol
    if op == "in":
        return exp[0] - tol <= x <= exp[1] + tol
    raise ValueError(op)


def main_ext(scen_paths, trace_dir, out_path):
    res = {}
    for sid, path in scen_paths:
        sc = json.load(open(path))
        rows = list(csv.DictReader(open(f"{trace_dir}/{sid}.csv")))
        prev = {"mode": "OFF", "a": 0.0, "tg": 1.5, "k": None, "broken": False}
        calc = []
        err = None
        for r in rows:
            i = {k[3:]: parse(v) for k, v in r.items() if k.startswith("in.")}
            if err is None:
                try:
                    out, prev, notes = step(prev, i, int(r["cycle"]))
                except Exception as e:  # noqa: BLE001
                    err = f"cycle {r['cycle']}: {e!r}"
            if err is not None:
                out, notes = None, None
            calc.append({"cycle": int(r["cycle"]), "step": int(r["step"]), "in": i, "out": out, "notes": notes})
        items = []
        for si, s in enumerate(sc["steps"]):
            cycles = [c for c in calc if c["step"] == si]
            groups = [("expect", cycles)]
            if "expect_last" in s:
                groups.append(("expect_last", cycles[-1:]))
            if "expect_eventually" in s:
                groups.append(("expect_eventually", cycles))
            for kind, cs in groups:
                for e in s.get(kind, []):
                    op = next(k for k in ("eq", "ne", "lt", "le", "gt", "ge", "in") if k in e)
                    tol = e.get("tol", TOL)
                    for c in cs:
                        if c["out"] is None:
                            items.append({
                                "step": si, "cycle": c["cycle"], "kind": kind, "out": e["out"],
                                "op": op, "ai": e[op], "tol": tol, "req": e.get("req"),
                                "correct": None, "verdict": "판정 불가", "why": err,
                            })
                            continue
                        x = c["out"][e["out"]]
                        key = "acc" if e["out"] == "target_accel" else e["out"]
                        why = c["notes"][key]
                        if e["out"] == "mode":
                            why = c["notes"]["mode"] + ("; " + c["notes"]["sub"] if "sub" in c["notes"] else "")
                        if e["out"] == "target_accel":
                            why += "; " + c["notes"]["lim"]
                        items.append({
                            "step": si, "cycle": c["cycle"], "kind": kind, "out": e["out"],
                            "op": op, "ai": e[op], "tol": tol, "req": e.get("req"),
                            "correct": x, "verdict": "정답" if check_ext(op, e[op], x, tol) else "오답",
                            "why": why,
                        })
        res[sid] = {"id": sc["id"], "title": sc["title"], "verifies": sc["verifies"], "error": err,
                    "calc": [{"cycle": c["cycle"], "out": c["out"]} for c in calc], "items": items}
    json.dump(res, open(out_path, "w"), ensure_ascii=False, indent=1, default=str)
