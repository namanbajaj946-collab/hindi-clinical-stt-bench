"""Render the shareable results card (a 1200x1500 PNG for LinkedIn etc).

Reads results/aggregates.csv (written by 05_score.py) and draws one designed
panel: headline, three metric charts (WER, drug accuracy, number accuracy),
stat tiles, the favourite failure, and honest footnotes.

Run:  python scripts/make_social_card.py
Out:  results/social_card.png   (copy it into docs/results-<date>/ to publish)
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

from src import common

# ---- design tokens (same validated palette as 06_report.py) ----------------
SURFACE = "#fcfcfb"
INK, INK_SOFT, BASELINE = "#0b0b0b", "#52514e", "#c3c2b7"
SERIES = {"clean": "#2a78d6", "opd": "#008300"}  # marks wear these; text never does

LATIN = "Helvetica Neue"          # headings and labels
DEVANAGARI = "Kohinoor Devanagari"  # the one line that mixes Hindi and English

# ---- editorial lines (update these when you re-run with new data) ----------
# The three stat tiles and the quote summarize results/failures.md by hand.
TILES = [
    ("0", "dangerous sound-alike\ndrug substitutions (LASA)"),
    ("77/77", "numbers correct under hospital\nnoise — best engine (Sarvam)"),
    # mathtext arrow: Helvetica Neue has no U+2192 glyph
    (r"73% $\rightarrow$ 47%", "Whisper drug accuracy\ndrops in hospital noise"),
]
QUOTE = ('Favourite failure — "Dolo 650" heard as "दो लोग 650" '
         '("two people, 650") · gpt-4o-transcribe, OPD noise')

PROVIDERS = [  # fixed row order everywhere: best overall first
    ("sarvam", "Sarvam\nsaaras:v3"),
    ("openai", "OpenAI\ngpt-4o"),
    ("groq", "Whisper\nlarge-v3"),
]
PANELS = [  # (aggregates.csv column, panel title, better-direction tag, x max)
    ("wer", "Word error rate", "lower is better", 40),
    ("drug_accuracy", "Drug-name accuracy", "higher is better", 100),
    ("number_accuracy", "Number accuracy — doses, BP, follow-ups", "higher is better", 100),
]


def load_overall() -> dict:
    """{(provider, condition): {metric: percent}} from the bucket=ALL rows."""
    values = {}
    with open(common.RESULTS_DIR / "aggregates.csv", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row["bucket"] == "ALL":
                values[(row["provider"], row["condition"])] = {
                    metric: 100 * float(row[metric]) for metric, *_ in PANELS
                }
    return values


def draw_panel(fig, rect, title, tag, metric, xmax, values) -> None:
    ax = fig.add_axes(rect)
    ax.set_facecolor(SURFACE)
    bar_height = 0.30
    for row, (provider, label) in enumerate(PROVIDERS):
        for i, condition in enumerate(("clean", "opd")):
            value = values[(provider, condition)][metric]
            y = row + (i - 0.5) * (bar_height + 0.06)
            ax.barh(y, value, height=bar_height, color=SERIES[condition], zorder=3)
            ax.annotate(f"{value:.0f}%" if value in (100.0,) else f"{value:.1f}%",
                        (value, y), xytext=(5, 0), textcoords="offset points",
                        ha="left", va="center", fontsize=10, color=INK_SOFT,
                        fontfamily=LATIN)
    ax.set_xlim(0, xmax * 1.16)  # headroom so end labels never clip
    ax.set_ylim(len(PROVIDERS) - 0.45, -0.55)  # best provider on top
    ax.set_yticks(range(len(PROVIDERS)))
    ax.set_yticklabels([label for _, label in PROVIDERS], fontsize=10.5,
                       color=INK, fontfamily=LATIN, linespacing=1.25)
    ax.set_xticks([])
    for side in ("top", "right", "bottom"):
        ax.spines[side].set_visible(False)
    ax.spines["left"].set_color(BASELINE)
    ax.tick_params(axis="y", length=0, pad=10)
    x0 = rect[0] - 0.115
    fig.text(x0, rect[1] + rect[3] + 0.012, title, fontsize=13.5, color=INK,
             fontfamily=LATIN, fontweight="bold")
    fig.text(x0, rect[1] + rect[3] - 0.004, tag, fontsize=9.5, color=INK_SOFT,
             fontfamily=LATIN, style="italic")


def main() -> None:
    print("make_social_card: drawing results/social_card.png ...")
    values = load_overall()
    fig = plt.figure(figsize=(8, 10), dpi=150)  # 1200 x 1500 px, LinkedIn 4:5
    fig.patch.set_facecolor(SURFACE)

    plt.rcParams["mathtext.fontset"] = "dejavusans"  # for the arrow in the tiles

    # ---- header ----
    fig.text(0.075, 0.972, "HINDI-CLINICAL-STT-BENCH  ·  18 JULY 2026",
             fontsize=8.5, color=INK_SOFT, fontfamily=LATIN)
    fig.text(0.075, 0.925, "What does AI speech-to-text hear\nin a Hindi OPD?",
             fontsize=23, color=INK, fontfamily=LATIN, fontweight="bold",
             va="center", linespacing=1.3)
    fig.text(0.075, 0.856,
             "60 Hinglish clinical sentences · one speaker · clean mic vs hospital "
             "noise (10 dB SNR)\nscored on what is clinically dangerous: drug names and numbers, "
             "not just word error rate",
             fontsize=10, color=INK_SOFT, fontfamily=LATIN, linespacing=1.5)

    # ---- legend for the two conditions (identity is also in each label) ----
    for x, condition, label in [(0.075, "clean", "clean recording"),
                                (0.26, "opd", "+ hospital noise")]:
        fig.patches.append(plt.Rectangle((x, 0.8155), 0.018, 0.009,
                                         facecolor=SERIES[condition],
                                         transform=fig.transFigure))
        fig.text(x + 0.026, 0.816, label, fontsize=9.5, color=INK_SOFT,
                 fontfamily=LATIN)

    # ---- three metric panels ----
    for i, (metric, title, tag, xmax) in enumerate(PANELS):
        rect = [0.19, 0.635 - i * 0.178, 0.72, 0.105]
        draw_panel(fig, rect, title, tag, metric, xmax, values)

    # ---- stat tiles ----
    fig.lines.append(plt.Line2D([0.075, 0.925], [0.245, 0.245], color=BASELINE,
                                linewidth=0.8, transform=fig.transFigure))
    for x, (number, label) in zip((0.075, 0.395, 0.665), TILES):
        fig.text(x, 0.208, number, fontsize=21, color=INK, fontfamily=LATIN,
                 fontweight="bold")
        fig.text(x, 0.187, label, fontsize=8.8, color=INK_SOFT,
                 fontfamily=LATIN, va="top", linespacing=1.45)

    # ---- favourite failure (needs the Devanagari-capable font) ----
    fig.text(0.075, 0.118, QUOTE, fontsize=9.8, color=INK,
             fontfamily=DEVANAGARI)

    # ---- footer ----
    fig.lines.append(plt.Line2D([0.075, 0.925], [0.093, 0.093], color=BASELINE,
                                linewidth=0.8, transform=fig.transFigure))
    fig.text(0.075, 0.070,
             "hindi-clinical-stt-bench — open code, methodology & per-clip failure gallery (MIT)",
             fontsize=9, color=INK, fontfamily=LATIN)
    fig.text(0.075, 0.038,
             "Scripted read speech, one speaker, digitally mixed noise — a probe, not a verdict.\n"
             "WER on transliterated Hinglish is approximate; drug/number metrics are the headline. "
             "No patient audio or data.",
             fontsize=8, color=INK_SOFT, fontfamily=LATIN, linespacing=1.5)

    out = common.RESULTS_DIR / "social_card.png"
    fig.savefig(out, facecolor=fig.get_facecolor())
    plt.close(fig)
    print(f"  {out}")


if __name__ == "__main__":
    # Fail loudly if the fonts are missing (e.g. on a non-Mac machine).
    available = {f.name for f in font_manager.fontManager.ttflist}
    for family in (LATIN, DEVANAGARI):
        if family not in available:
            raise SystemExit(f"ERROR: font '{family}' not found on this machine.")
    main()
