"""U8 phase 0: build the original library and split each scenario trace into inputs / outputs.

    .venv/bin/python tools/explore/u8/build_traces.py

- src/ is compiled by traceability.gates.build_lib into build-explore/u8/orig (same as gate 2
  and U4; build/ is untouched). No mutant is built.
- Each scenario (baseline 38, AI 60) is traced with runner.trace_scenario.trace (unchanged).
  The combined trace is kept in memory only and written as two files:
    build-explore/u8/inputs/<id>.csv   cycle, step, in.*
    build-explore/u8/outputs/<id>.csv  cycle, out.*
- Check: for the 8 sample tests, in.* columns equal results/sample_traces/<n>.csv in.* columns.
"""
from __future__ import annotations

import csv
import io
import json
import shutil
import sys
from datetime import datetime, timezone

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import common as C  # noqa: E402

sys.path.insert(0, str(C.ROOT))
from runner.scenario_runner import load_scenario  # noqa: E402
from runner.trace_scenario import trace  # noqa: E402
from traceability.gates import TargetBuild, build_lib  # noqa: E402


def main() -> None:
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    lib, err = build_lib(TargetBuild.load("acc", None), C.BUILD / "orig")
    if lib is None:
        raise SystemExit(f"original build failed:\n{err}")
    for d in (C.INPUTS, C.OUTPUTS):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True)

    manifest = []
    for g, sid, p in C.scenario_paths():
        scn = load_scenario(p)
        if scn.get("initial_state"):
            raise SystemExit(f"{sid}: initial_state present; ref model starts from OFF/0.0/1.5 only")
        buf = io.StringIO()
        n = trace(scn, csv.writer(buf, lineterminator="\n"), lib)
        rows = list(csv.reader(io.StringIO(buf.getvalue())))
        head = rows[0]
        ii = [k for k, h in enumerate(head) if h in ("cycle", "step") or h.startswith("in.")]
        oi = [k for k, h in enumerate(head) if h == "cycle" or h.startswith("out.")]
        for d, idx in ((C.INPUTS, ii), (C.OUTPUTS, oi)):
            with (d / f"{sid}.csv").open("w", newline="", encoding="utf-8") as f:
                w = csv.writer(f, lineterminator="\n")
                for r in rows:
                    w.writerow([r[k] for k in idx])
        manifest.append({"group": g, "id": sid, "path": str(p.relative_to(C.ROOT)), "cycles": n})

    # in.* consistency with the sample-check traces (in.* columns only)
    sample_in_check = {}
    for s in C.SAMPLE:
        sid = f"AI-{C.RUN_ID}-{s}"
        with (C.ROOT / "results" / "sample_traces" / f"{s}.csv").open(encoding="utf-8") as f:
            old = [{k: v for k, v in r.items() if k in ("cycle", "step") or k.startswith("in.")}
                   for r in csv.DictReader(f)]
        with (C.INPUTS / f"{sid}.csv").open(encoding="utf-8") as f:
            new = list(csv.DictReader(f))
        sample_in_check[s] = old == new

    C.MANIFEST.write_text(json.dumps({
        "started": started, "library": str(lib.relative_to(C.ROOT)), "git": C.git_head(),
        "scenarios": manifest, "sample_inputs_equal_sample_traces": sample_in_check,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"traced {len(manifest)} scenarios ({sum(m['cycles'] for m in manifest)} cycles); "
          f"sample in.* equal: {sample_in_check}")


if __name__ == "__main__":
    main()
