"""Verification gates 1 and 2 for baseline and AI scenarios (decisions 001, 003, 004).

Gate 1 (traceability by coverage): per-test coverage with method B (one pytest item per
scenario, gcov reset/dump around it). A neutral scenario without expectations
(gates/neutral/) runs in the same session; the lines it executes are "always executed"
(acc_step evaluates every rule each cycle). A scenario passes gate 1 for REQ-X (X in its
`verifies`) if it executed at least one line of the functions tagged REQ-X that is NOT
always executed. A requirement with no such line is marked UNDECIDABLE.

Gate 2 (targeted mutation): mutants only in bodies of functions tagged REQ-X
(mutation/mutants.py). Each mutant is built separately and only the scenarios whose
`verifies` intersect the mutant's tags are run. A mutant is killed for REQ-X if a
scenario verifying REQ-X that passes on the original build does not pass on the
mutant (fail, error, crash or timeout). Scenarios that do not pass on the original are
not used to kill (they would kill everything). Build errors are excluded and counted;
equivalent mutants are kept (protocol). 1:N mutants count for every tagged requirement.

    python -m traceability.gates --base DIR --ai DIR [--reqs A,B] [--target acc] [--out results]

Outputs in --out: gate1.csv, mutants.csv, summary.csv (+ gates_run.json with raw data).
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mutation.mutants import Mutant, generate  # noqa: E402
from runner.scenario_runner import ScenarioError, load_scenario  # noqa: E402
from traceability.requirements_loader import load_requirements  # noqa: E402
from traceability.tags import TagMap, parse_files  # noqa: E402

BUILD = ROOT / "build-gates"
GCOV_CONTROL = ROOT / "traceability" / "csrc" / "gcov_control.c"
CFLAGS = ["-std=c11", "-O0", "-fPIC", "-w"]   # -O0 keeps function boundaries (decision 004)
GROUPS = ("base", "ai")
UNDECIDABLE = "판정 불가(항상 실행)"


@dataclass
class TargetBuild:
    name: str                 # runner target name (scenario "target")
    src_root: Path            # tree the sources and tags are read from
    sources: list[str]        # compiled into the library (relative to src_root)
    tag_files: list[str]      # files whose @implements tags define the gates
    cov_filter: str           # gcovr --filter
    requirements: Path
    neutral: Path             # gate-1 neutral scenario (no expectations)

    @classmethod
    def load(cls, name: str, config: str | None) -> "TargetBuild":
        if config:
            c = json.loads(Path(config).read_text(encoding="utf-8"))
            return cls(c["name"], Path(c["src_root"]), c["sources"], c["tag_files"],
                       c["cov_filter"], Path(c["requirements"]), Path(c["neutral"]))
        builtin = {
            "acc": cls("acc", ROOT, ["src/acc.c", "traceability/csrc/acc_layout.c"], ["src/acc.c"],
                       "src/", ROOT / "requirements/requirements.yaml", ROOT / "gates/neutral/NEUTRAL-ACC.json"),
            "toy_thermo": cls("toy_thermo", ROOT, ["toy/thermo.c"], ["toy/thermo.c"], "toy/",
                              ROOT / "toy/requirements.yaml", ROOT / "gates/neutral/NEUTRAL-TOY.json"),
        }
        if name not in builtin:
            raise SystemExit(f"unknown target {name!r}; use --target-config")
        return builtin[name]


def build_lib(tb: TargetBuild, out_dir: Path, *, trace: bool = False,
              override: tuple[str, str] | None = None) -> tuple[Path | None, str]:
    """Compile tb.sources into out_dir/lib<name>.so. override = (relative source, new text)."""
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    includes = sorted({f"-I{(tb.src_root / s).parent}" for s in tb.sources})
    flags = CFLAGS + (["--coverage", "-DACC_GCOV_CONTROL"] if trace else [])
    srcs = [tb.src_root / s for s in tb.sources] + ([GCOV_CONTROL] if trace else [])
    objs = []
    for i, src in enumerate(srcs):
        rel = tb.sources[i] if i < len(tb.sources) else None
        if override and rel == override[0]:
            src = out_dir / Path(rel).name
            src.write_text(override[1], encoding="utf-8")
        obj = out_dir / f"{Path(src).stem}.o"
        r = subprocess.run(["gcc", *flags, *includes, "-c", "-o", str(obj), str(src)],
                           capture_output=True, text=True)
        if r.returncode != 0:
            return None, r.stderr
        objs.append(str(obj))
    lib = out_dir / f"lib{tb.name}.so"
    r = subprocess.run(["gcc", "-shared", *(["--coverage"] if trace else []), "-o", str(lib), *objs],
                       capture_output=True, text=True)
    return (lib, "") if r.returncode == 0 else (None, r.stderr)


# ---- scenarios ---------------------------------------------------------------

@dataclass(frozen=True)
class Scn:
    group: str
    test_id: str
    verifies: tuple
    path: str


def collect(base: str | None, ai: str | None) -> list[Scn]:
    out = []
    for group, folder in (("base", base), ("ai", ai)):
        if not folder:
            continue
        d = Path(folder)
        d = d if d.is_absolute() else ROOT / d
        if not d.is_dir():
            raise SystemExit(f"{group} scenario folder not found: {d}")
        for p in sorted(d.glob("*.json")):
            try:
                s = load_scenario(p)
                out.append(Scn(group, s["id"], tuple(s.get("verifies", [])), str(p)))
            except (ScenarioError, ValueError, KeyError) as e:
                out.append(Scn(group, p.stem, (), str(p)))
                print(f"warning: {p.name} unreadable ({e}); counted with no requirement", file=sys.stderr)
    return out


# ---- gate 1 ------------------------------------------------------------------

def run_gate1(tb: TargetBuild, base: str | None, ai: str | None, work: Path) -> dict:
    lib, err = build_lib(tb, work / "trace", trace=True)
    if lib is None:
        raise SystemExit(f"trace build failed:\n{err}")
    raw = work / "gate1_raw.json"
    groups = [["neutral", str(tb.neutral)]] + [[g, str(Path(f) if Path(f).is_absolute() else ROOT / f)]
                                               for g, f in (("base", base), ("ai", ai)) if f]
    env = dict(os.environ, GATE_LIB=str(lib), GATE_ROOT=str(tb.src_root), GATE_FILTER=tb.cov_filter,
               GATE_OUT=str(raw), GATE_SCENARIOS=json.dumps(groups),
               **{f"RUNNER_LIB_{tb.name.upper()}": str(lib)})
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-o", "addopts=", "-p", "no:cacheprovider",
                        "-p", "traceability.gate1_plugin", "--rootdir", str(ROOT),
                        str(ROOT / "traceability" / "gate_items.py")],
                       cwd=ROOT, env=env, capture_output=True, text=True)
    if r.returncode not in (0, 1) or not raw.exists():   # 1 = some scenarios failed: fine here
        raise SystemExit(f"gate 1 pytest run failed ({r.returncode}):\n{r.stdout[-3000:]}{r.stderr[-3000:]}")
    tests = json.loads(raw.read_text())["tests"]
    neutral = [t for t in tests.values() if t["group"] == "neutral"]
    if len(neutral) != 1 or neutral[0].get("scenario_outcome") != "pass":
        raise SystemExit(f"neutral scenario {tb.neutral} did not run cleanly: {neutral}")
    return tests


def remaining_lines(tests: dict, tags: TagMap, reqs: list[str]) -> dict[str, dict[str, set]]:
    """req -> {file: instrumented lines of its tagged functions that the neutral run did not execute}."""
    (neutral,) = [t for t in tests.values() if t["group"] == "neutral"]
    always, inst = neutral["coverage"], neutral["instrumented"]
    out = {}
    for req in reqs:
        rem: dict[str, set] = {}
        for f in tags.for_req(req):
            lines = {ln for ln in inst.get(f.path, []) if f.start_line <= ln <= f.end_line}
            lines -= set(always.get(f.path, {}).get("lines", []))
            rem.setdefault(f.path, set()).update(lines)
        out[req] = {p: ls for p, ls in rem.items() if ls}
    return out


def gate1_rows(tests: dict, tags: TagMap, reqs: list[str], remaining: dict) -> list[dict]:
    rows = []
    for t in tests.values():
        if t["group"] == "neutral":
            continue
        cov = t.get("coverage", {})
        for req in t["verifies"]:
            if req not in reqs:
                continue
            fns = tags.for_req(req)
            rem = remaining.get(req, {})
            hit = [f.name for f in fns
                   if any(f.start_line <= ln <= f.end_line and ln in rem.get(f.path, ())
                          for ln in cov.get(f.path, {}).get("lines", []))]
            status = ("untagged" if not fns else UNDECIDABLE if not rem else "pass" if hit else "fail")
            rows.append({"group": t["group"], "test_id": t["test_id"], "req_id": req,
                         "tagged_functions": " ".join(f.name for f in fns),
                         "remaining_lines": sum(len(v) for v in rem.values()),
                         "hit_functions": " ".join(hit),
                         "gate1": status,
                         "scenario_outcome": t.get("scenario_outcome", t["outcome"])})
    return rows


# ---- gate 2 ------------------------------------------------------------------

def run_worker(lib: Path, paths: list[str], timeout: float) -> dict[str, str]:
    """path -> outcome. A crash or timeout is charged to the scenario that was running."""
    result: dict[str, str] = {}
    remaining = list(paths)
    env = dict(os.environ, PYTHONPATH=str(ROOT) + os.pathsep + os.environ.get("PYTHONPATH", ""))
    while remaining:
        try:
            r = subprocess.run([sys.executable, "-m", "mutation.worker", "--lib", str(lib)],
                               input=json.dumps(remaining), cwd=ROOT, env=env,
                               capture_output=True, text=True, timeout=timeout)
            out, failed = r.stdout, ("crash" if r.returncode != 0 else None)
        except subprocess.TimeoutExpired as e:
            out = (e.stdout.decode() if isinstance(e.stdout, bytes) else e.stdout) or ""
            failed = "timeout"
        done = [json.loads(ln) for ln in out.splitlines() if ln.strip()]
        for d in done:
            result[d["path"]] = d["outcome"]
        remaining = remaining[len(done):]
        if failed and remaining:
            result[remaining.pop(0)] = failed
        elif failed is None:
            break
    return result


def run_gate2(tb: TargetBuild, scns: list[Scn], tags: TagMap, reqs: list[str], work: Path,
              jobs: int) -> tuple[list[Mutant], dict, dict]:
    mutants = [m for m in generate(tags, tb.src_root) if set(m.targets) & set(reqs)]
    lib, err = build_lib(tb, work / "orig")
    if lib is None:
        raise SystemExit(f"original build failed:\n{err}")
    relevant = [s for s in scns if set(s.verifies) & set(reqs)]
    t0 = time.perf_counter()
    orig = run_worker(lib, [s.path for s in relevant], timeout=600)
    orig_sec = time.perf_counter() - t0
    eligible = [s for s in relevant if orig.get(s.path) == "pass"]
    timeout = max(30.0, 20 * orig_sec)
    sources = {}

    def one(m: Mutant) -> dict:
        rel = next(s for s in tb.sources if Path(s).as_posix() == m.path)
        if rel not in sources:
            sources[rel] = (tb.src_root / rel).read_text(encoding="utf-8")
        mlib, err = build_lib(tb, work / "mut" / m.id, override=(rel, m.apply(sources[rel])))
        if mlib is None:
            return {"status": "build_error", "outcomes": {}}
        tests = [s for s in eligible if set(s.verifies) & set(m.targets)]
        res = run_worker(mlib, [s.path for s in tests], timeout)
        shutil.rmtree(work / "mut" / m.id, ignore_errors=True)
        return {"status": "ran", "outcomes": res}

    with ThreadPoolExecutor(max_workers=jobs) as ex:
        runs = dict(zip([m.id for m in mutants], ex.map(one, mutants)))
    return mutants, runs, {"original": orig, "original_sec": round(orig_sec, 3),
                           "eligible": [s.path for s in eligible]}


# ---- outputs -----------------------------------------------------------------

def _write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def mutant_rows(mutants, runs, scns: list[Scn]) -> list[dict]:
    by_path = {s.path: s for s in scns}
    rows = []
    for m in mutants:
        r = runs[m.id]
        row = m.as_row()
        row.pop("start"); row.pop("end"); row.pop("path")
        row["status"] = r["status"]
        for g in GROUPS:
            ran = [by_path[p] for p in r["outcomes"] if by_path[p].group == g]
            killers = [s for s in ran if r["outcomes"][s.path] != "pass"]
            row[f"tests_run_{g}"] = len(ran)
            row[f"killed_by_{g}"] = " ".join(f"{s.test_id}({r['outcomes'][s.path]})" for s in killers)
        rows.append(row)
    return rows


def summary_rows(reqs, tags: TagMap, scns, g1: list[dict], mutants, runs, eligible,
                 remaining: dict) -> list[dict]:
    rows = []
    for req in reqs:
        fns = tags.for_req(req)
        ms = [m for m in mutants if req in m.targets]
        built = [m for m in ms if runs[m.id]["status"] == "ran"]
        row = {"req_id": req, "one_to_many": any(f.one_to_many for f in fns),
               "tagged_functions": len(fns),
               "gate1_remaining_lines": sum(len(v) for v in remaining.get(req, {}).values()),
               "mutants": len(built),
               "build_errors": len(ms) - len(built)}
        for g in GROUPS:
            tests = [s for s in scns if s.group == g and req in s.verifies]
            elig = {s.path for s in tests if s.path in eligible}
            g1r = [r for r in g1 if r["group"] == g and r["req_id"] == req]
            passed = sum(r["gate1"] == "pass" for r in g1r)
            killed = sum(any(p in elig and o != "pass" for p, o in runs[m.id]["outcomes"].items())
                         for m in built)
            row[f"{g}_tests"] = len(tests)
            row[f"{g}_tests_passing_original"] = len(elig)
            undecidable = bool(fns) and not remaining.get(req)
            row[f"{g}_gate1_pass_rate"] = (UNDECIDABLE if undecidable else
                                           round(passed / len(g1r), 4) if g1r and fns else "")
            row[f"{g}_killed"] = killed if elig else ""
            row[f"{g}_mutation_score"] = round(killed / len(built), 4) if elig and built else ""
        rows.append(row)
    return rows


SUMMARY_FIELDS = ["req_id", "one_to_many", "tagged_functions", "gate1_remaining_lines",
                  "mutants", "build_errors"] + [
    f"{g}_{k}" for g in GROUPS for k in ("tests", "tests_passing_original", "gate1_pass_rate",
                                        "killed", "mutation_score")]
MUTANT_FIELDS = ["id", "function", "targets", "one_to_many", "operator", "line", "col", "original",
                 "replacement", "status", "tests_run_base", "killed_by_base", "tests_run_ai", "killed_by_ai"]
GATE1_FIELDS = ["group", "test_id", "req_id", "gate1", "remaining_lines", "tagged_functions",
                "hit_functions", "scenario_outcome"]


def target_reqs(arg: str | None, protocol: str) -> list[str]:
    if arg:
        return [r.strip() for r in arg.split(",") if r.strip()]
    p = Path(protocol)
    ids = json.loads((p if p.is_absolute() else ROOT / p).read_text(encoding="utf-8")).get("requirement_ids")
    if not ids:
        raise SystemExit("no target requirements: gen/protocol.json requirement_ids is empty; pass --reqs")
    return ids


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Gates 1 and 2 for baseline and AI scenarios")
    ap.add_argument("--base", help="baseline scenario folder")
    ap.add_argument("--ai", help="AI scenario folder")
    ap.add_argument("--reqs", help="comma-separated target requirement IDs (default: protocol)")
    ap.add_argument("--protocol", default="gen/protocol.json")
    ap.add_argument("--target", default="acc")
    ap.add_argument("--target-config", help="JSON build config (for a source tree other than the repo)")
    ap.add_argument("--out", default="results")
    ap.add_argument("--work", help="build/work dir (default build-gates/)")
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 4)
    args = ap.parse_args(argv)
    if not (args.base or args.ai):
        ap.error("give --base and/or --ai")

    tb = TargetBuild.load(args.target, args.target_config)
    reqs = target_reqs(args.reqs, args.protocol)
    req_root = ROOT if tb.requirements.resolve().is_relative_to(ROOT) else tb.requirements.parent
    known = {r.id for r in load_requirements(tb.requirements, root=req_root).items}
    unknown = [r for r in reqs if r not in known]
    if unknown:
        raise SystemExit(f"target requirements not in {tb.requirements}: {unknown}")
    tags = parse_files(tb.tag_files, known, root=tb.src_root)
    scns = collect(args.base, args.ai)
    work = Path(args.work) if args.work else BUILD
    work.mkdir(parents=True, exist_ok=True)
    out = Path(args.out) if Path(args.out).is_absolute() else ROOT / args.out

    t0 = time.perf_counter()
    g1_tests = run_gate1(tb, args.base, args.ai, work)
    remaining = remaining_lines(g1_tests, tags, reqs)
    g1 = gate1_rows(g1_tests, tags, reqs, remaining)
    t1 = time.perf_counter()
    mutants, runs, meta = run_gate2(tb, scns, tags, reqs, work, args.jobs)
    t2 = time.perf_counter()

    _write_csv(out / "gate1.csv", g1, GATE1_FIELDS)
    _write_csv(out / "mutants.csv", mutant_rows(mutants, runs, scns), MUTANT_FIELDS)
    summary = summary_rows(reqs, tags, scns, g1, mutants, runs, set(meta["eligible"]), remaining)
    _write_csv(out / "summary.csv", summary, SUMMARY_FIELDS)
    (out / "gates_run.json").write_text(json.dumps({
        "target": tb.name, "src_root": str(tb.src_root), "reqs": reqs,
        "tagged_functions": [{"ref": f.ref, "reqs": f.reqs, "lines": [f.start_line, f.end_line]}
                             for f in tags.functions],
        "neutral": str(tb.neutral),
        "gate1_remaining_lines": {r: {p: sorted(v) for p, v in rem.items()} for r, rem in remaining.items()},
        "gate1_sec": round(t1 - t0, 2), "gate2_sec": round(t2 - t1, 2), "gate2": meta,
        "gate1_coverage": g1_tests}, indent=1) + "\n", encoding="utf-8")
    n_err = sum(r["status"] == "build_error" for r in runs.values())
    print(f"gate 1: {len(g1)} rows ({t1 - t0:.1f}s); gate 2: {len(mutants)} mutants, "
          f"{n_err} build errors ({t2 - t1:.1f}s); wrote {out}/gate1.csv mutants.csv summary.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
