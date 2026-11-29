"""U22 step e: compare run-K gate output with the pilot (read only). Usage: check_gates.py <K>"""
import csv
import json
import subprocess
import sys
from pathlib import Path

K = sys.argv[1]
rk = Path(f"results/replication/run-{K}")
MCOLS = ["id", "function", "line", "col", "original", "replacement", "status"]


def rows(p):
    with open(p, newline="") as f:
        return list(csv.DictReader(f))


pm, km = rows("results/mutants.csv"), rows(rk / "mutants.csv")
ps, ks = rows("results/summary.csv"), rows(rk / "summary.csv")
base_cols = [c for c in ps[0] if c.startswith("base_")]
mut_diff = [i for i, (a, b) in enumerate(zip(pm, km)) if [a[c] for c in MCOLS] != [b[c] for c in MCOLS]]
sum_diff = [a["req_id"] for a, b in zip(ps, ks)
            if a["req_id"] != b["req_id"] or [a[c] for c in base_cols] != [b[c] for c in base_cols]]
pr = json.loads(Path("results/gates_run.json").read_text())["reqs"]
kj = json.loads((rk / "gates_run.json").read_text())
tracked = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"],
                         capture_output=True, text=True).stdout.strip()
untracked = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True).stdout.strip()
out = {
    "base_cols": base_cols,
    "mutants_rows": [len(pm), len(km)], "mutants_diff_rows": mut_diff,
    "summary_rows": [len(ps), len(ks)], "summary_base_diff": sum_diff,
    "reqs_equal": kj["reqs"] == pr,
    "gate1_sec": kj["gate1_sec"], "gate2_sec": kj["gate2_sec"],
    "tracked_changes": tracked, "untracked": untracked,
}
checks = {
    "mutants_98_equal": len(pm) == len(km) == 98 and not mut_diff,
    "summary_base_12_equal": len(ps) == len(ks) == 12 and not sum_diff and len(base_cols) == 5,  # summary.csv has 5 base_ columns (an earlier report said 6 by mistake)
    "reqs_equal_pilot": out["reqs_equal"],
    "no_tracked_changes": tracked == "",
}
out["checks"] = checks
print(json.dumps(out, ensure_ascii=False, indent=1))
sys.exit(0 if all(checks.values()) else 1)
