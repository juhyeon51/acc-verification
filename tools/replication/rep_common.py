"""Shared paths for the U22 metric step (docs/protocol-replication.md sections 5, 5-1, 6).

R0 = pilot (results/*.csv, results/gates_run.json, gen/runs/<pilot>/).
R1..R3 = results/replication/run-K/ and gen/runs/<run_id from round.json>/.
Builds and traces go to build-replication/metrics/, results to results/replication/metrics/.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PILOT_RUN = "20261126T152900Z-856565"
BUILD = ROOT / "build-replication" / "metrics"
OUT = ROOT / "results" / "replication" / "metrics"
EXPLORE = ROOT / "tools" / "explore"

TARGET_REQS = ["REQ-ACC-004", "REQ-ACC-005", "REQ-ACC-007", "REQ-ACC-010", "REQ-ACC-011",
               "REQ-ACC-013", "REQ-ACC-016", "REQ-ACC-023", "REQ-ACC-025", "REQ-ACC-027",
               "REQ-ACC-031", "REQ-ACC-034"]
GATE1_UNDECIDABLE = ["REQ-ACC-005", "REQ-ACC-011", "REQ-ACC-016", "REQ-ACC-023", "REQ-ACC-025"]


@dataclass(frozen=True)
class Run:
    K: int
    run_id: str
    gates_dir: Path      # gate1.csv, mutants.csv, summary.csv, gates_run.json
    gen_csv: Path        # per-requirement generation CSV

    @property
    def label(self) -> str:
        return f"R{self.K}"

    @property
    def gen_dir(self) -> Path:
        return ROOT / "gen" / "runs" / self.run_id

    @property
    def ai_dir(self) -> Path:
        return self.gen_dir / "scenarios"


def runs() -> dict[int, Run]:
    out = {0: Run(0, PILOT_RUN, ROOT / "results", ROOT / "results" / "generation" / f"{PILOT_RUN}.csv")}
    for k in (1, 2, 3):
        d = ROOT / "results" / "replication" / f"run-{k}"
        rid = json.loads((d / "round.json").read_text(encoding="utf-8"))["run_id"]
        out[k] = Run(k, rid, d, d / "generation.csv")
    return out


def load_module(name: str, path: Path):
    """Import a file under a unique module name (tools/explore has several common.py / analyze.py)."""
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def git_head() -> dict:
    h = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    st = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout
    return {"head": h, "dirty_paths": [l[3:] for l in st.splitlines()]}
