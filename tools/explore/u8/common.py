"""Shared paths and scenario listing for post-seal exploration U8 (reference-model verdicts)."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]

RUN_ID = "20261126T152900Z-856565"
BASE_DIR = ROOT / "tests" / "baseline" / "acc" / "scenarios"
AI_DIR = ROOT / "gen" / "runs" / RUN_ID / "scenarios"
REF_DIR = ROOT / "results" / "explore" / "sample_check_model"   # ref_model.py (read only)

BUILD = ROOT / "build-explore" / "u8"
INPUTS = BUILD / "inputs"      # cycle, step, in.*   (phase 1 may read)
OUTPUTS = BUILD / "outputs"    # cycle, out.*        (phase 2 only)
MANIFEST = BUILD / "manifest.json"
PHASE1 = BUILD / "phase1.json"
OUT = ROOT / "results" / "explore" / "u8"

SAMPLE = ["0004", "0021", "0036", "0037", "0041", "0046", "0051", "0056"]
AI_0022 = f"AI-{RUN_ID}-0022"


def scenario_paths() -> list[tuple[str, str, Path]]:
    """(group, scenario id, path): baseline first, then AI, each sorted by file name."""
    out = []
    for g, d in (("기준", BASE_DIR), ("AI", AI_DIR)):
        for p in sorted(d.glob("*.json")):
            out.append((g, json.loads(p.read_text(encoding="utf-8"))["id"], p))
    return out


def git_head() -> dict:
    h = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    st = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout
    return {"head": h, "dirty_paths": [l[3:] for l in st.splitlines()]}

# U6 table (tools/explore/u456/analyze.py): requirement text fixes target_accel / time_gap
# by a range vs an exact value. Same sets as phase1.py.
RANGE_REQS = {f"REQ-ACC-{n}" for n in ("011", "020", "023", "024", "025", "036")}
EXACT_REQS = {f"REQ-ACC-{n}" for n in ("009", "017", "022", "026", "027", "028", "029", "034", "035")}
