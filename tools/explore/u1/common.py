"""Shared helpers for the post-seal exploration U1 (both-missed mutants).

Builds the original library and single-mutant libraries exactly the way gate 2 does
(traceability.gates.build_lib with an override copy of src/acc.c; the original source
is never edited). Libraries go to build-explore/u1/<name>/.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mutation.mutants import Mutant, generate  # noqa: E402
from traceability.gates import TargetBuild, build_lib  # noqa: E402
from traceability.requirements_loader import load_requirements  # noqa: E402
from traceability.tags import parse_files  # noqa: E402

BUILD = ROOT / "build-explore" / "u1"
OUT = ROOT / "results" / "explore" / "u1"
KILLERS = ROOT / "tests" / "explore" / "u1_killers"

GAP_IDS = ["M0087", "M0088", "M0144", "M0165"]
EQUIV_IDS = ["M0154", "M0161", "M0162", "M0164", "M0177", "M0179", "M0197", "M0199"]


def target_build() -> TargetBuild:
    return TargetBuild.load("acc", None)


def mutants_by_id() -> dict[str, Mutant]:
    """Regenerate mutants (same generator and tag map as gate 2) and check them against
    results/mutants.csv so the IDs mean the same change."""
    tb = target_build()
    known = {r.id for r in load_requirements(tb.requirements, root=ROOT).items}
    tags = parse_files(tb.tag_files, known, root=tb.src_root)
    ms = {m.id: m for m in generate(tags, tb.src_root)}
    with (ROOT / "results" / "mutants.csv").open(encoding="utf-8") as f:
        rows = {r["id"]: r for r in csv.DictReader(f)}
    for mid in GAP_IDS + EQUIV_IDS:
        m, r = ms[mid], rows[mid]
        got = (m.function, m.operator, str(m.line), str(m.col), m.original, m.replacement)
        want = (r["function"], r["operator"], r["line"], r["col"], r["original"], r["replacement"])
        if got != want:
            raise SystemExit(f"{mid}: regenerated mutant {got} != results/mutants.csv {want}")
    return ms


def build_original() -> Path:
    lib, err = build_lib(target_build(), BUILD / "orig")
    if lib is None:
        raise SystemExit(f"original build failed:\n{err}")
    return lib


def build_mutant(m: Mutant) -> Path:
    tb = target_build()
    rel = next(s for s in tb.sources if Path(s).as_posix() == m.path)
    text = (tb.src_root / rel).read_text(encoding="utf-8")
    lib, err = build_lib(tb, BUILD / m.id, override=(rel, m.apply(text)))
    if lib is None:
        raise SystemExit(f"{m.id} build failed:\n{err}")
    return lib
