"""U22 step c: check one generation run (read only). Usage: check_gen.py <run_id> <csv>"""
import csv
import json
import sys
from pathlib import Path

run_id, csv_path = sys.argv[1], Path(sys.argv[2])
d = Path("gen/runs") / run_id
r = json.loads((d / "run.json").read_text())
pr = r["per_requirement"]
rows = list(csv.DictReader(csv_path.open()))
n_scn = len(list((d / "scenarios").glob("*.json")))
s = lambda k: sum(int(x[k]) for x in rows)
res = json.loads((d / "results.json").read_text())["records"]
out = {
    "dirty": r["git"]["dirty"], "commit": r["git"]["commit"],
    "overrides": r["protocol"]["overrides"],
    "n_requirements": len(pr),
    "api_error": {k: v["api_error"] for k, v in pr.items() if "api_error" in v},
    "models": sorted({v.get("response_model") for v in pr.values()}),
    "valid": s("valid"), "e3_invalid": s("e3_invalid"), "e3_unparsed_response": s("e3_unparsed_response"),
    "missing": s("missing"), "extra": s("extra"), "pass": s("pass"), "fail": s("fail"), "error": s("error"),
    "scenario_files": n_scn,
    "stop_reasons": sorted({x["stop_reason"] for x in rows}),
    "input_tokens": sum((v.get("usage") or {}).get("input_tokens", 0) for v in pr.values()),
    "output_tokens": sum((v.get("usage") or {}).get("output_tokens", 0) for v in pr.values()),
    "created": r["created"],
    "results_non_pass": [x["test_id"] for x in res if x["outcome"] != "pass"],
}
checks = {
    "dirty_false": out["dirty"] is False,
    "overrides_empty": out["overrides"] == {},
    "twelve_requirements": out["n_requirements"] == 12 and len(rows) == 12,
    "no_api_error": not out["api_error"],
    "model_all_claude-sonnet-5-5": out["models"] == ["claude-sonnet-5-5"] and len(pr) == 12,
    "valid+e3+missing=60": out["valid"] + out["e3_invalid"] + out["missing"] == 60,
    "no_extra_no_unparsed": out["extra"] == 0 and out["e3_unparsed_response"] == 0,
    "scenario_files=valid": n_scn == out["valid"],
}
out["checks"] = checks
print(json.dumps(out, ensure_ascii=False, indent=1))
sys.exit(0 if all(checks.values()) else 1)
