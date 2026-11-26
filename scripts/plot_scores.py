"""Poster bar chart: mutation score per requirement, baseline vs AI (from results/summary.csv).

    python scripts/plot_scores.py [results/summary.csv] [-o results/mutation_scores.png]

Empty scores (no test of that group passes on the original build) are drawn as "n/a"
at the baseline, never as 0. Colors: categorical slots 1-2 of the reference palette
(dataviz skill); the AI series also carries a hatch so identity is not color-only.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SERIES = (("base", "Baseline (human)", "#2a78d6", None), ("ai", "AI-generated", "#eb6834", "///"))
INK, MUTED, GRID, AXIS, SURFACE = "#0b0b0b", "#898781", "#e1e0d9", "#c3c2b7", "#fcfcfb"


def load(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def plot(rows: list[dict], out: Path) -> Path:
    reqs = [r["req_id"].replace("REQ-", "") for r in rows]
    n = len(rows)
    width, gap = 0.38, 0.02
    fig, ax = plt.subplots(figsize=(max(6.0, 0.9 * n + 2), 4.2), dpi=200)
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)
    for k, (key, label, color, hatch) in enumerate(SERIES):
        offset = (k - 0.5) * (width + gap)
        for i, r in enumerate(rows):
            v = r.get(f"{key}_mutation_score", "")
            x = i + offset
            if v == "":
                ax.text(x, 0.01, "n/a", ha="center", va="bottom", fontsize=7, color=MUTED, rotation=90)
                continue
            ax.bar(x, float(v), width, color=color, hatch=hatch, edgecolor=SURFACE, linewidth=1.5,
                   label=label if i == next(j for j, rr in enumerate(rows)
                                            if rr.get(f"{key}_mutation_score", "") != "") else None)
    ax.set_xticks(range(n), reqs, rotation=45 if n > 8 else 0, ha="right" if n > 8 else "center",
                  fontsize=8, color=INK)
    ax.set_ylim(0, 1.05)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0], ["0", "0.25", "0.5", "0.75", "1"], fontsize=8, color=MUTED)
    ax.set_ylabel("Mutation score (killed / built mutants)", fontsize=9, color=INK)
    ax.set_title("Targeted mutation score per requirement", fontsize=11, color=INK, loc="left", pad=26)
    ax.yaxis.grid(True, color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.tick_params(axis="both", length=0)
    ax.legend(frameon=False, fontsize=8, loc="lower left", bbox_to_anchor=(0, 1.0), ncols=2,
              labelcolor=INK)
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, facecolor=SURFACE)
    plt.close(fig)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("summary", nargs="?", default=str(ROOT / "results" / "summary.csv"))
    ap.add_argument("-o", "--out", default=None)
    a = ap.parse_args(argv)
    src = Path(a.summary)
    out = Path(a.out) if a.out else src.with_name("mutation_scores.png")
    rows = load(src)
    if not rows:
        raise SystemExit(f"{src} has no rows")
    print(f"wrote {plot(rows, out)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
