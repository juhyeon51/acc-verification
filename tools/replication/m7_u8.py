"""U22 M7: U8 reference-model verdicts for one run, by swapping tools/explore/u8/common.py paths.

    .venv/bin/python tools/replication/m7_u8.py <K> traces|phase1|phase2

Each stage must run in its own process (as in U8): phase1 installs the audit hook of
tools/explore/u8/phase1.py, which aborts on any open() under the run's outputs/ dir.

No file under tools/explore/ or results/explore/ is edited. The module-level constants of
tools/explore/u8/common.py are replaced BEFORE build_traces / phase1 / phase2 are imported;
those modules do `import common as C` and get the same (already patched) module object, and
phase1 computes its audit-hook prefix from C.OUTPUTS at import time, so the hook guards the
run's own outputs/ dir.

  R0: build_traces.main, phase1.main (incl. the 8-sample reproduction) and phase2.main as is.
  R1..R3: build_traces.main with C.SAMPLE = [] (the sample check is pilot-only);
          phase1: the [2] part of phase1.main (judge_ext.main_ext over all scenarios, then
          phase1.loose and phase1's RANGE/EXACT sets) without the pilot sample reproduction;
          phase2.main as is. ref_model.step and judge_ext are used unchanged.
Outputs: build-replication/metrics/u8/r<K>/{inputs,outputs,manifest.json,phase1.json,out/}.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rep_common as RC  # noqa: E402

U8 = RC.EXPLORE / "u8"
sys.path.insert(0, str(U8))
sys.path.insert(0, str(RC.ROOT))
import common as C  # noqa: E402  (tools/explore/u8/common.py)

assert Path(C.__file__).resolve() == (U8 / "common.py").resolve(), C.__file__


def patch(K: int) -> RC.Run:
    r = RC.runs()[K]
    C.RUN_ID = r.run_id
    C.AI_DIR = r.ai_dir
    C.BUILD = RC.BUILD / "u8" / f"r{K}"
    C.INPUTS = C.BUILD / "inputs"
    C.OUTPUTS = C.BUILD / "outputs"
    C.MANIFEST = C.BUILD / "manifest.json"
    C.PHASE1 = C.BUILD / "phase1.json"
    C.OUT = C.BUILD / "out"
    if K != 0:
        C.SAMPLE = []                 # pilot sample IDs do not exist in R1..R3
        C.AI_0022 = "(none: pilot-only)"
    C.BUILD.mkdir(parents=True, exist_ok=True)
    return r


def phase1_core(P) -> None:
    """Part [2] of tools/explore/u8/phase1.py main(), without the pilot sample reproduction."""
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    scns = C.scenario_paths()
    group = {sid: g for g, sid, _ in scns}
    raw = C.BUILD / "phase1_raw.json"
    P.J.main_ext([(sid, str(p)) for _, sid, p in scns], str(C.INPUTS), str(raw))
    d = json.loads(raw.read_text(encoding="utf-8"))
    for sid, v in d.items():
        v["group"] = group[sid]
        for it in v["items"]:
            it["loose"] = P.loose(it)
            r = it["req"]
            it["req_form"] = "range" if r in P.RANGE_REQS else "exact" if r in P.EXACT_REQS else ""
    # the hook is live in this process: opening outputs/ must raise
    probe = next(C.OUTPUTS.glob("*.csv"))
    try:
        open(probe).close()
        hook_blocks = False
    except RuntimeError:
        hook_blocks = True
    rep = {"skipped": "8-sample reproduction is pilot-only (R0)", "per_sample": {}, "total_items": 0,
           "tests_correct": 0, "diffs": [], "fields_compared": []}
    C.PHASE1.write_text(json.dumps({
        "started": started, "sample_reproduction": rep, "ext_same_as_ref_main_on_sample": None,
        "audit_hook_blocks_outputs": hook_blocks,
        "files_opened": sorted(set(P.OPENED)), "scenarios": d,
    }, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    n = sum(len(v["items"]) for v in d.values())
    print(f"[2] {len(d)} scenarios, {n} items; hook blocks outputs/: {hook_blocks}; "
          f"outputs/ opened: {any('/outputs/' in '/' + p for p in P.OPENED)}")


def main() -> int:
    K, stage = int(sys.argv[1]), sys.argv[2]
    r = patch(K)
    print(f"{r.label} {r.run_id}: AI_DIR={C.AI_DIR.relative_to(C.ROOT)} BUILD={C.BUILD.relative_to(C.ROOT)}")
    if stage == "traces":
        import build_traces as B
        B.main()
    elif stage == "phase1":
        import phase1 as P
        assert P._OUT_PREFIX == str(C.OUTPUTS.resolve()), P._OUT_PREFIX
        if K == 0:
            P.main()
        else:
            phase1_core(P)
    elif stage == "phase2":
        import phase2 as P2
        P2.main()
    else:
        raise SystemExit(f"unknown stage {stage}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
