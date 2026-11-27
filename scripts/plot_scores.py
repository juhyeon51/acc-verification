"""Poster bar chart: mutation score per requirement, baseline vs AI (from results/summary.csv).

    python scripts/plot_scores.py [results/summary.csv] [-o results/mutation_scores.png]

Empty scores (no test of that group passes on the original build) are drawn as "n/a"
at the baseline, never as 0. Requirements with 0 mutants get a "변이체 0개(판정 불가)" note
in place of both bars. Every bar carries its value (2 decimals); x labels show m (mutants)
and n (baseline/AI tests passing on the original build). Colors: categorical slots 1-2 of the reference palette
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
SERIES = (("base", "기준 테스트(사람)", "#2a78d6", None), ("ai", "AI 생성 테스트", "#eb6834", "///"))
INK, MUTED, GRID, AXIS, SURFACE = "#0b0b0b", "#898781", "#e1e0d9", "#c3c2b7", "#fcfcfb"
# Hangul glyphs fall back to NanumGothic; used by every Korean text element.
FONT_KO = ["DejaVu Sans", "NanumGothic"]


def _register_korean_font() -> None:
    """Register NanumGothic even if matplotlib's font cache predates its install."""
    from matplotlib import font_manager as fm
    if any(f.name == "NanumGothic" for f in fm.fontManager.ttflist):
        return
    for path in fm.findSystemFonts():
        if Path(path).name == "NanumGothic.ttf":
            fm.fontManager.addfont(path)
            return


def _no_mutants(row: dict) -> bool:
    return int(row["mutants"]) == 0


def load(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def plot(rows: list[dict], out: Path) -> Path:
    _register_korean_font()
    ticks = [f'{r["req_id"].replace("REQ-", "")}\nm={r["mutants"]}, n={r["base_tests_passing_original"]}/{r["ai_tests_passing_original"]}'
             for r in rows]
    n = len(rows)
    width, gap = 0.38, 0.02
    fig, ax = plt.subplots(figsize=(max(6.0, 0.9 * n + 2), 4.2), dpi=200)
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)
    for i, r in enumerate(rows):
        if _no_mutants(r):
            # Both bar slots are empty: say why instead of leaving a silent gap.
            ax.text(i, 0.03, "변이체 0개\n(판정 불가)", ha="center", va="bottom", fontsize=6.5,
                    color=MUTED, family=FONT_KO, linespacing=1.3)
    for k, (key, label, color, hatch) in enumerate(SERIES):
        offset = (k - 0.5) * (width + gap)
        for i, r in enumerate(rows):
            if _no_mutants(r):
                continue
            v = r.get(f"{key}_mutation_score", "")
            x = i + offset
            if v == "":
                ax.text(x, 0.01, "n/a", ha="center", va="bottom", fontsize=7, color=MUTED, rotation=90)
                continue
            ax.bar(x, float(v), width, color=color, hatch=hatch, edgecolor=SURFACE, linewidth=1.5,
                   label=label if i == next(j for j, rr in enumerate(rows)
                                            if rr.get(f"{key}_mutation_score", "") != "") else None)
            # Value label on every bar, including zero-height ones (sits on the baseline).
            ax.text(x, float(v) + 0.012, f"{float(v):.2f}", ha="center", va="bottom", fontsize=6.5,
                    color=INK)
    ax.set_xticks(range(n), ticks, rotation=0, ha="center", fontsize=8, color=INK)
    ax.set_ylim(0, 1.12)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0], ["0", "0.25", "0.5", "0.75", "1"], fontsize=8, color=MUTED)
    ax.set_ylabel("변이 점수 (죽인 수 / 빌드된 변이체 수)", fontsize=9, color=INK, family=FONT_KO)
    ax.set_title("요구사항별 표적 변이 점수", fontsize=11, color=INK, loc="left", pad=26, family=FONT_KO)
    ax.yaxis.grid(True, color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.tick_params(axis="both", length=0)
    ax.legend(frameon=False, prop={"family": FONT_KO, "size": 8}, loc="lower left", bbox_to_anchor=(0, 1.0), ncols=2,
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
