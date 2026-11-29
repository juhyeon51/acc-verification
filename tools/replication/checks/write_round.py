"""U22 step f: write results/replication/run-K/round.json.
Usage: write_round.py <K> <run_id> <head_before_gen> <gen_start> <gen_end> <gen_check.json> <gate_check.json>
       [--failed-run-ids id1,id2]
"""
import json
import platform
import subprocess
import sys
from pathlib import Path

K, run_id, head, t0, t1, gc_path, kc_path = sys.argv[1:8]
failed = []
if "--failed-run-ids" in sys.argv:
    v = sys.argv[sys.argv.index("--failed-run-ids") + 1]
    failed = [x for x in v.split(",") if x]
gc = json.loads(Path(gc_path).read_text())
kc = json.loads(Path(kc_path).read_text())
gcc = subprocess.run(["gcc", "--version"], capture_output=True, text=True).stdout.splitlines()[0]
py = subprocess.run([".venv/bin/python", "--version"], capture_output=True, text=True).stdout.strip()
rec = {
    "format": "u22-round/1",
    "K": int(K),
    "run_id": run_id,
    "head_at_generation_start": head,
    "dirty_at_generation_start": gc["dirty"],
    "run_json_git_commit": gc["commit"],
    "retries": len(failed),
    "failed_run_ids": failed,
    "environment": {"gcc": gcc, "python": py, "platform": platform.platform()},
    "gates_jobs": 16,
    "generation_start_utc": t0,
    "generation_end_utc": t1,
    "run_json_created_utc": gc["created"],
    "tokens": {"input": gc["input_tokens"], "output": gc["output_tokens"]},
    "gate1_sec": kc["gate1_sec"],
    "gate2_sec": kc["gate2_sec"],
    "executed_by": "Claude Code, 학생 지시",
    "commands": {
        "generation": f".venv/bin/python gen/generate_tests.py --csv results/replication/run-{K}/generation.csv",
        "gates": (".venv/bin/python -m traceability.gates --target acc --base tests/baseline/acc/scenarios "
                  f"--ai gen/runs/{run_id}/scenarios --reqs <12 IDs of gen/protocol.json> "
                  f"--out results/replication/run-{K}/ --work build-replication/run-{K}/ --jobs 16"),
    },
    "check_generation": {"checks": gc["checks"],
                         "counts": {k: gc[k] for k in ("valid", "e3_invalid", "e3_unparsed_response",
                                                       "missing", "extra", "pass", "fail", "error",
                                                       "scenario_files")},
                         "models": gc["models"], "api_error": gc["api_error"]},
    "check_gates": {"checks": kc["checks"], "mutants_rows": kc["mutants_rows"],
                    "summary_rows": kc["summary_rows"], "base_cols": kc["base_cols"],
                    "note": "summary.csv has 5 base_ columns; the run instruction said 6, "
                            "based on a miscount in Claude Code's earlier report. All 5 compared."},
}
p = Path(f"results/replication/run-{K}/round.json")
p.write_text(json.dumps(rec, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(p)
