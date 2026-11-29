"""U22 report material (read only). Usage: report.py <K> <run_id>"""
import csv
import json
import sys
from pathlib import Path

K, run_id = sys.argv[1:3]
d = Path("gen/runs") / run_id
print(f"## R{K} ai_mutation_score (run-{K}/summary.csv, verbatim)")
for r in csv.DictReader(open(f"results/replication/run-{K}/summary.csv")):
    print(f"{r['req_id']},{r['ai_mutation_score']}")
print(f"\n## R{K} non-pass AI tests on the original")
for x in json.loads((d / "results.json").read_text())["records"]:
    if x["outcome"] == "pass":
        continue
    f = x["failures"][0] if x["failures"] else {}
    c = f.get("check") or {}
    exp = {k: v for k, v in c.items() if k not in ("out", "req", "note")}
    print(json.dumps({"test_id": x["test_id"], "gen_req": x["req_id"], "verifies": x["verifies"],
                      "outcome": x["outcome"], "error": x["error"], "n_failures": len(x["failures"]),
                      "step": f.get("step"), "cycle": f.get("cycle"), "where": f.get("where"),
                      "out": c.get("out"), "expected": exp, "actual": f.get("actual"),
                      "check_req": f.get("req"), "message": f.get("message")}, ensure_ascii=False))
print(f"\n## R{K} E3")
inv = d / "invalid"
for p in sorted(inv.glob("*.json")) if inv.exists() else []:
    o = json.loads(p.read_text())
    print(json.dumps({"file": p.name, "req_id": o.get("req_id"), "index": o.get("index"),
                      "problems": o.get("problems")}, ensure_ascii=False))
