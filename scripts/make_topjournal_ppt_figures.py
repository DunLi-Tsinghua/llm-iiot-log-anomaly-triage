from __future__ import annotations

from pathlib import Path
from textwrap import fill

import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Ellipse, FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt


ROOT = Path(__file__).resolve().parents[1]
FIG_DIR = ROOT / "paper" / "manuscript" / "figures"

PAL = {
    "ink": "#253041",
    "muted": "#6F7A86",
    "line": "#9AA8B5",
    "grid": "#E8EDF2",
    "paper": "#FFFFFF",
    "blue": "#426B92",
    "blue2": "#DCEAF4",
    "blue3": "#EEF6FB",
    "teal": "#2D837B",
    "teal2": "#DFF1ED",
    "green": "#5C8B64",
    "green2": "#EAF5E9",
    "orange": "#B88024",
    "orange2": "#FFF1D8",
    "yellow": "#E9C46A",
    "yellow2": "#FFF6D9",
    "purple": "#7768A8",
    "purple2": "#EEEAF7",
    "red": "#A35A4D",
    "red2": "#F8EDEA",
    "gray2": "#F6F8FA",
}


plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 8.5,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "svg.fonttype": "none",
    }
)


def wrap_text(text: str, width: int) -> str:
    return "\n".join(fill(line, width=width) for line in text.splitlines())


def setup():
    fig, ax = plt.subplots(figsize=(12.5, 7.03))
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 9)
    ax.axis("off")
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")
    return fig, ax


def label(ax, x, y, text, *, size=9, color=None, weight="normal", ha="left", va="center", style="normal"):
    ax.text(
        x,
        y,
        text,
        fontsize=size,
        color=color or PAL["ink"],
        fontweight=weight,
        ha=ha,
        va=va,
        fontstyle=style,
        zorder=12,
    )


def box(
    ax,
    x,
    y,
    w,
    h,
    title,
    body,
    *,
    fc,
    ec,
    stripe=None,
    icon=None,
    title_size=6.3,
    body_size=5.9,
    wrap=22,
    lw=1.1,
):
    patch = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.025,rounding_size=0.075",
        facecolor=fc,
        edgecolor=ec,
        linewidth=lw,
        zorder=3,
    )
    ax.add_patch(patch)
    if stripe:
        ax.add_patch(Rectangle((x + 0.035, y + h - 0.15), w - 0.07, 0.105, facecolor=stripe, edgecolor="none", zorder=4))
    if icon:
        draw_icon(ax, x + 0.20, y + h - 0.38, icon, ec, 0.16)
        tx = x + 0.43
    else:
        tx = x + 0.15
    label(ax, tx, y + h - 0.31, title, size=title_size, color=ec, weight="bold")
    label(ax, x + w / 2, y + h * 0.36, wrap_text(body, wrap), size=body_size, color=PAL["ink"], ha="center")


def layer(ax, x, y, w, h, title, *, fc, ec=None, title_color=None):
    ax.add_patch(Rectangle((x, y), w, h, facecolor=fc, edgecolor=ec or "none", linewidth=0.9, zorder=0))
    label(ax, x + 0.15, y + h - 0.28, title, size=10.4, color=title_color or PAL["ink"], weight="bold")


def arrow(ax, x1, y1, x2, y2, *, color=None, lw=1.25, style="solid", rad=0.0, head=11, alpha=1.0, z=2):
    patch = FancyArrowPatch(
        (x1, y1),
        (x2, y2),
        arrowstyle="-|>",
        mutation_scale=head,
        linewidth=lw,
        linestyle=style,
        color=color or PAL["muted"],
        connectionstyle=f"arc3,rad={rad}",
        alpha=alpha,
        shrinkA=3,
        shrinkB=3,
        zorder=z,
    )
    ax.add_patch(patch)


def pill(ax, x, y, w, text, *, fc, ec, color=None, size=6.9):
    ax.add_patch(
        FancyBboxPatch(
            (x, y),
            w,
            0.30,
            boxstyle="round,pad=0.02,rounding_size=0.14",
            facecolor=fc,
            edgecolor=ec,
            linewidth=0.85,
            zorder=5,
        )
    )
    label(ax, x + w / 2, y + 0.15, text, size=size, color=color or ec, ha="center")


def callout(ax, x, y, text, *, color, fc="#FFFFFF", w=1.6):
    ax.add_patch(
        FancyBboxPatch(
            (x, y),
            w,
            0.48,
            boxstyle="round,pad=0.02,rounding_size=0.045",
            facecolor=fc,
            edgecolor=color,
            linewidth=0.8,
            zorder=6,
        )
    )
    label(ax, x + w / 2, y + 0.24, text, size=6.5, color=color, weight="bold", ha="center")


def draw_icon(ax, x, y, kind, color, s=0.18):
    if kind == "db":
        ax.add_patch(Ellipse((x, y + s * 0.6), s * 1.5, s * 0.55, facecolor="#FFFFFF", edgecolor=color, lw=0.9, zorder=5))
        ax.add_patch(Rectangle((x - s * 0.75, y - s * 0.55), s * 1.5, s * 1.15, facecolor="#FFFFFF", edgecolor=color, lw=0.9, zorder=5))
        ax.add_patch(Ellipse((x, y - s * 0.55), s * 1.5, s * 0.55, facecolor="#FFFFFF", edgecolor=color, lw=0.9, zorder=6))
    elif kind == "gear":
        ax.add_patch(Circle((x, y), s * 0.55, facecolor="#FFFFFF", edgecolor=color, lw=1.0, zorder=5))
        for dx, dy in [(0, s), (0, -s), (s, 0), (-s, 0)]:
            ax.add_patch(Rectangle((x + dx - s * 0.10, y + dy - s * 0.10), s * 0.20, s * 0.20, facecolor=color, edgecolor=color, zorder=5))
    elif kind == "chip":
        ax.add_patch(Rectangle((x - s * 0.65, y - s * 0.45), s * 1.3, s * 0.9, facecolor="#FFFFFF", edgecolor=color, lw=1.0, zorder=5))
        for i in [-0.45, 0, 0.45]:
            ax.plot([x - s * 0.9, x - s * 0.65], [y + i * s, y + i * s], color=color, lw=0.8, zorder=5)
            ax.plot([x + s * 0.65, x + s * 0.9], [y + i * s, y + i * s], color=color, lw=0.8, zorder=5)
    elif kind == "lock":
        ax.add_patch(Rectangle((x - s * 0.55, y - s * 0.35), s * 1.1, s * 0.72, facecolor="#FFFFFF", edgecolor=color, lw=1.0, zorder=5))
        ax.add_patch(FancyBboxPatch((x - s * 0.40, y + s * 0.05), s * 0.8, s * 0.62, boxstyle="round,pad=0,rounding_size=0.08", fill=False, edgecolor=color, lw=1.0, zorder=5))
    elif kind == "cloud":
        for dx, r in [(-0.22, 0.36), (0.08, 0.48), (0.42, 0.32)]:
            ax.add_patch(Circle((x + s * dx, y + s * 0.1), s * r, facecolor="#FFFFFF", edgecolor=color, lw=0.9, zorder=5))
        ax.add_patch(Rectangle((x - s * 0.6, y - s * 0.18), s * 1.25, s * 0.38, facecolor="#FFFFFF", edgecolor=color, lw=0.9, zorder=5))
    elif kind == "json":
        ax.add_patch(Rectangle((x - s * 0.46, y - s * 0.62), s * 0.92, s * 1.24, facecolor="#FFFFFF", edgecolor=color, lw=1.0, zorder=5))
        label(ax, x, y, "{}", size=5.8, color=color, weight="bold", ha="center")
    elif kind == "human":
        ax.add_patch(Circle((x, y + s * 0.30), s * 0.28, facecolor="#FFFFFF", edgecolor=color, lw=1.0, zorder=5))
        ax.add_patch(FancyBboxPatch((x - s * 0.45, y - s * 0.55), s * 0.9, s * 0.65, boxstyle="round,pad=0,rounding_size=0.08", facecolor="#FFFFFF", edgecolor=color, lw=1.0, zorder=5))
    elif kind == "plot":
        ax.plot([x - s * 0.65, x - s * 0.2, x + s * 0.2, x + s * 0.65], [y - s * 0.30, y + s * 0.12, y - s * 0.05, y + s * 0.36], color=color, lw=1.2, zorder=5)
        ax.plot([x - s * 0.70, x - s * 0.70], [y - s * 0.45, y + s * 0.45], color=color, lw=0.7, zorder=5)
        ax.plot([x - s * 0.70, x + s * 0.75], [y - s * 0.45, y - s * 0.45], color=color, lw=0.7, zorder=5)
    else:
        ax.add_patch(Circle((x, y), s * 0.58, facecolor="#FFFFFF", edgecolor=color, lw=1.0, zorder=5))


def mini_tree(ax, x, y, color):
    pts = [(x, y), (x + 0.55, y + 0.45), (x + 0.55, y - 0.45), (x + 1.10, y + 0.70), (x + 1.10, y + 0.25), (x + 1.10, y - 0.25), (x + 1.10, y - 0.70)]
    for a, b in [(0, 1), (0, 2), (1, 3), (1, 4), (2, 5), (2, 6)]:
        ax.plot([pts[a][0], pts[b][0]], [pts[a][1], pts[b][1]], color=color, lw=0.9, zorder=2)
    for px, py in pts:
        ax.add_patch(Circle((px, py), 0.055, facecolor="#FFFFFF", edgecolor=color, lw=0.8, zorder=3))


def legend_panel(ax, x, y, w, h):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.03,rounding_size=0.06", facecolor="#FFFFFF", edgecolor=PAL["line"], lw=0.9, zorder=8))
    label(ax, x + 0.16, y + h - 0.28, "Legend", size=8.0, weight="bold")
    row = y + h - 0.70
    items = [
        (PAL["blue"], "data/task flow", "solid"),
        (PAL["orange"], "privacy crossing", "solid"),
        (PAL["teal"], "diagnostic routing", "solid"),
        (PAL["purple"], "feedback/control", "dashed"),
    ]
    for c, txt, st in items:
        arrow(ax, x + 0.16, row, x + 0.62, row, color=c, style="--" if st == "dashed" else "solid", lw=1.2, head=8, z=9)
        label(ax, x + 0.72, row, txt, size=6.6, color=PAL["ink"])
        row -= 0.36
    swatches = [(PAL["blue2"], "edge/data"), (PAL["teal2"], "model/diagnostic"), (PAL["orange2"], "triage/budget"), (PAL["red2"], "unavailable/limit")]
    for fc, txt in swatches:
        ax.add_patch(Rectangle((x + 0.16, row - 0.09), 0.26, 0.18, facecolor=fc, edgecolor=PAL["line"], lw=0.5, zorder=9))
        label(ax, x + 0.50, row, txt, size=6.6)
        row -= 0.30


def compact_legend(ax, x, y, w, h):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.03,rounding_size=0.06", facecolor="#FFFFFF", edgecolor=PAL["line"], lw=0.9, zorder=8))
    label(ax, x + 0.13, y + h - 0.18, "Legend", size=7.2, weight="bold")
    rows = [
        (PAL["blue"], "task/data flow", "solid"),
        (PAL["orange"], "privacy/budget", "solid"),
        (PAL["teal"], "diagnostic route", "solid"),
        (PAL["purple"], "feedback/control", "dashed"),
    ]
    yy = y + h - 0.46
    for c, txt, kind in rows:
        arrow(ax, x + 0.14, yy, x + 0.48, yy, color=c, style="--" if kind == "dashed" else "solid", lw=1.1, head=7, z=9)
        label(ax, x + 0.58, yy, txt, size=5.9)
        yy -= 0.24


def save_variants(fig, canonical_stem, fig_stem):
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    for stem in [canonical_stem, fig_stem]:
        fig.savefig(FIG_DIR / f"{stem}.pdf", bbox_inches="tight", pad_inches=0.035)
        fig.savefig(FIG_DIR / f"{stem}.svg", bbox_inches="tight", pad_inches=0.035)
        fig.savefig(FIG_DIR / f"{stem}.png", bbox_inches="tight", pad_inches=0.035, dpi=600)
    plt.close(fig)


def fig1_matplotlib():
    fig, ax = setup()
    label(ax, 0.40, 8.58, "Privacy-aware edge-cloud semantic triage framework", size=15.8, color=PAL["ink"], weight="bold")

    layer(ax, 0.35, 1.00, 2.20, 7.35, "Symbol map", fc=PAL["gray2"], ec=PAL["line"], title_color=PAL["ink"])
    legend_panel(ax, 0.53, 1.35, 1.84, 4.20)
    label(ax, 0.58, 7.74, "Measured constraints", size=7.5, color=PAL["muted"], weight="bold")
    for yy, txt, col in [(7.25, "67.14% prompt\nreduction", PAL["orange"]), (6.63, "residual leakage\nrate = 0.0", PAL["green"]), (6.03, "real LLM quality\nnot claimed", PAL["red"])]:
        callout(ax, 0.62, yy, txt, color=col, fc="#FFFFFF", w=1.60)

    layer(ax, 2.82, 1.00, 7.70, 7.35, "Local edge environment", fc="#F4F8FB", title_color=PAL["blue"])
    layer(ax, 10.95, 1.00, 4.70, 7.35, "Cloud / operator triage environment", fc="#FAFBFD", title_color=PAL["blue"])
    ax.plot([10.72, 10.72], [1.05, 8.28], color=PAL["line"], lw=1.6, ls=(0, (4, 4)), zorder=1)
    label(ax, 10.72, 7.88, "privacy boundary", size=7.5, color=PAL["muted"], weight="bold", ha="center")
    label(ax, 10.72, 7.60, "selected + masked evidence only", size=6.8, color=PAL["muted"], ha="center")

    box(ax, 3.05, 6.80, 1.70, 1.00, "Log sources", "HDFS sessions\nBGL windows", fc="#FFFFFF", ec=PAL["blue"], stripe=PAL["blue"], icon="db", wrap=18)
    box(ax, 5.05, 6.80, 1.70, 1.00, "Parser", "regex masks\ntemplates\nlevels", fc="#FFFFFF", ec=PAL["blue"], stripe=PAL["blue"], icon="gear", wrap=16)
    box(ax, 7.10, 6.80, 1.85, 1.00, "Feature map", "counts\nTF-IDF\nID n-grams", fc="#FFFFFF", ec=PAL["blue"], stripe=PAL["blue"], icon="plot", wrap=17)
    arrow(ax, 4.76, 7.30, 5.02, 7.30, color=PAL["blue"])
    arrow(ax, 6.76, 7.30, 7.08, 7.30, color=PAL["blue"])

    box(ax, 3.35, 4.75, 2.35, 1.12, "Edge detector bank", "LR / RF / SVM / IF\nscores, labels, errors", fc=PAL["teal2"], ec=PAL["teal"], stripe=PAL["teal"], icon="chip", wrap=23)
    box(ax, 6.25, 4.75, 2.55, 1.12, "Selection policy", "top-score\nuncertainty\nFP/FN-balanced\nmixed", fc=PAL["teal2"], ec=PAL["teal"], stripe=PAL["teal"], icon="gear", wrap=20)
    box(ax, 6.60, 2.70, 2.65, 1.18, "Evidence queue", "masked compact package\nline IDs preserved", fc=PAL["orange2"], ec=PAL["orange"], stripe=PAL["orange"], icon="lock", wrap=22)
    box(ax, 3.15, 2.64, 2.52, 1.12, "Local metric store", "full benchmark metrics\nraw evidence and labels\nremain local", fc="#FFFFFF", ec=PAL["muted"], stripe=PAL["line"], icon="json", wrap=23)

    mini_tree(ax, 5.80, 5.36, PAL["teal"])
    callout(ax, 8.88, 4.90, "N_i <= N_max", color=PAL["teal"], fc="#FFFFFF", w=1.22)
    callout(ax, 8.72, 2.30, "M masking rules", color=PAL["orange"], fc="#FFFFFF", w=1.34)
    callout(ax, 5.92, 4.08, "score s_i", color=PAL["teal"], fc="#FFFFFF", w=0.98)

    arrow(ax, 8.00, 6.78, 4.70, 5.90, color=PAL["blue"], rad=0.07)
    arrow(ax, 5.72, 5.28, 6.23, 5.28, color=PAL["teal"])
    arrow(ax, 7.52, 4.72, 7.85, 3.92, color=PAL["teal"])
    arrow(ax, 4.58, 4.72, 4.18, 3.78, color=PAL["muted"], rad=-0.08)

    box(ax, 11.35, 5.82, 3.56, 1.18, "Schema-constrained LLM channel", "mock interface\nno diagnostic-quality claim", fc=PAL["blue3"], ec=PAL["blue"], stripe=PAL["blue"], icon="cloud", title_size=6.1, body_size=5.8, wrap=26)
    box(ax, 11.35, 4.08, 3.56, 1.18, "Diagnostic JSON", "anomaly type\nroot-cause hypothesis\ncited evidence IDs", fc="#FFFFFF", ec=PAL["muted"], stripe=PAL["line"], icon="json", title_size=6.2, body_size=5.8, wrap=24)
    box(ax, 11.35, 2.34, 3.56, 1.18, "Operator review packet", "masked evidence\nuncertainty notes\nresponse recommendation", fc=PAL["green2"], ec=PAL["green"], stripe=PAL["green"], icon="human", title_size=6.2, body_size=5.8, wrap=26)
    arrow(ax, 9.25, 3.30, 11.33, 6.23, color=PAL["orange"], lw=1.5, rad=-0.08, head=13)
    arrow(ax, 13.13, 5.80, 13.13, 5.30, color=PAL["muted"])
    arrow(ax, 13.13, 4.06, 13.13, 3.56, color=PAL["muted"])
    arrow(ax, 12.28, 2.50, 7.52, 4.73, color=PAL["purple"], lw=1.05, style="--", rad=-0.16, head=10, alpha=0.9)

    for x, txt, col, fc in [
        (3.00, "full HDFS/BGL only", PAL["blue"], PAL["blue2"]),
        (4.72, "no HDFS_2k/BGL_2k", PAL["muted"], "#FFFFFF"),
        (6.63, "privacy replacements", PAL["orange"], PAL["orange2"]),
        (8.30, "evidence coverage", PAL["green"], PAL["green2"]),
        (11.38, "mock schema only", PAL["muted"], "#FFFFFF"),
        (13.05, "real LLM gap explicit", PAL["red"], PAL["red2"]),
    ]:
        pill(ax, x, 1.33, 1.45 if "real" not in txt else 1.62, txt, fc=fc, ec=col, color=col)

    save_variants(fig, "fig1_framework", "Fig1-Framework")


def fig2_matplotlib():
    fig, ax = setup()
    label(ax, 0.40, 8.58, "RQ-driven experimental evaluation and triage workflow", size=15.8, color=PAL["ink"], weight="bold")

    layer(ax, 0.42, 6.42, 12.45, 1.78, "Stage 1 - full public benchmark detection", fc=PAL["blue3"], title_color=PAL["blue"])
    layer(ax, 0.42, 3.62, 12.45, 2.18, "RQ1-RQ3 - robustness, error, and novelty diagnostics", fc=PAL["teal2"], title_color=PAL["teal"])
    layer(ax, 0.42, 1.05, 12.45, 2.10, "Stage 2D - privacy-aware triage packaging", fc=PAL["orange2"], title_color=PAL["orange"])
    layer(ax, 13.12, 1.05, 2.52, 7.15, "Governance", fc=PAL["gray2"], ec=PAL["line"], title_color=PAL["ink"])

    top = [
        (0.75, "Data", "LogHub / Zenodo\nHDFS + BGL", "db"),
        (2.75, "Prepare", "parse logs\nsession/window builder", "gear"),
        (4.90, "Protocol", "random split\nchronological split", "plot"),
        (7.05, "Grid", "3 feature families\nx 4 model families", "chip"),
        (9.45, "Anchor", "60-row metric matrix\nfull benchmark tags", "json"),
    ]
    for x, t, b, ic in top:
        box(ax, x, 6.78, 1.72, 0.95, t, b, fc="#FFFFFF", ec=PAL["blue"], stripe=PAL["blue"], icon=ic, wrap=18, body_size=5.4)
    for x in [2.47, 4.47, 6.62, 9.05]:
        arrow(ax, x, 7.25, x + 0.24, 7.25, color=PAL["blue"], head=9)

    rq = [
        (0.82, "RQ1 temporal drift", "six test segments\nF1 / recall\nnovelty ratio", "plot"),
        (3.47, "RQ2 error cases", "easy / medium / hard\nTP / FP / FN\nerror templates", "plot"),
        (6.12, "RQ3 template novelty", "seen vs unseen windows\nrecall / FP / FN\nparser instability", "gear"),
        (8.94, "Parser sensitivity", "parser v1/v2\nsingletons\nmalformed lines", "gear"),
    ]
    for x, t, b, ic in rq:
        box(ax, x, 4.15, 2.15, 1.08, t, b, fc="#FFFFFF", ec=PAL["teal"], stripe=PAL["teal"], icon=ic, wrap=22, body_size=5.5)
    for x2 in [1.90, 4.55, 7.25, 10.05]:
        arrow(ax, 10.30, 6.78, x2, 5.25, color=PAL["blue"], lw=1.0, rad=0.05, head=9)

    bottom = [
        (0.72, "Policy", "full-cloud\ntop-score\nuncertainty\nmixed", "gear"),
        (2.85, "Budget", "10, 20, 38\n50, 100\nN_i / N_max", "plot"),
        (4.96, "Mask", "none / basic / full\nleakage rate", "lock"),
        (7.07, "Prompt", "full / compact\nhigh-signal\nrare-first", "json"),
        (9.25, "Estimate", "call ratio\ntokens\ncoverage", "plot"),
        (11.12, "Validate", "deterministic JSON\nschema success", "json"),
    ]
    for x, t, b, ic in bottom:
        box(ax, x, 1.52, 1.52, 1.02, t, b, fc="#FFFFFF", ec=PAL["orange"], stripe=PAL["orange"], icon=ic, wrap=17, body_size=5.2)
    for x in [2.24, 4.37, 6.48, 8.59, 10.77]:
        arrow(ax, x, 2.03, x + 0.22, 2.03, color=PAL["orange"], head=8)

    arrow(ax, 7.12, 4.13, 1.44, 2.58, color=PAL["purple"], style="--", rad=-0.10, head=9)
    arrow(ax, 10.02, 4.13, 7.82, 2.58, color=PAL["purple"], style="--", rad=-0.08, head=9)
    arrow(ax, 6.95, 3.62, 4.70, 3.12, color=PAL["teal"], rad=0.04, head=9)

    pill(ax, 0.80, 3.28, 1.42, "RQ4 policy budget", fc="#FFFFFF", ec=PAL["orange"], color=PAL["orange"])
    pill(ax, 2.45, 3.28, 1.88, "RQ5 privacy-compression", fc="#FFFFFF", ec=PAL["orange"], color=PAL["orange"])
    pill(ax, 4.55, 3.28, 1.42, "mock mode only", fc=PAL["red2"], ec=PAL["red"], color=PAL["red"])
    callout(ax, 6.40, 3.22, "C_e evidence coverage", color=PAL["green"], fc="#FFFFFF", w=1.55)
    callout(ax, 8.14, 3.22, "L_r residual leakage", color=PAL["red"], fc="#FFFFFF", w=1.48)

    gov = [
        (6.12, "full_public_\nbenchmark_result", PAL["blue"], PAL["blue2"]),
        (4.90, "tables/figures\nfrom CSV/JSON", PAL["teal"], PAL["teal2"]),
        (3.68, "mock_debug_\nnot_paper_result", PAL["orange"], PAL["orange2"]),
        (2.46, "real_llm_pilot_\nresult unavailable", PAL["red"], PAL["red2"]),
        (1.58, "open-release notes\npreserve result tags", PAL["muted"], "#FFFFFF"),
    ]
    for yy, txt, ec, fc in gov:
        box(ax, 13.46, yy - 0.43, 1.78, 0.80, "", txt, fc=fc, ec=ec, stripe=None, wrap=16, body_size=5.3)

    arrow(ax, 12.66, 2.03, 13.42, 1.95, color=PAL["muted"], head=8)
    compact_legend(ax, 13.34, 7.02, 2.05, 0.95)

    save_variants(fig, "fig2_experimental_pipeline", "Fig2-ExperimentalPipeline")


def ppt_rgb(hex_color: str) -> RGBColor:
    value = hex_color.lstrip("#")
    return RGBColor(int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))


def ppt_textbox(slide, x, y, w, h, text, *, size=10, color=None, bold=False, align=PP_ALIGN.LEFT):
    shp = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = shp.text_frame
    tf.clear()
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.text = text
    p.font.size = Pt(size)
    p.font.bold = bold
    p.font.color.rgb = ppt_rgb(color or PAL["ink"])
    p.alignment = align
    return shp


def ppt_box(slide, x, y, w, h, title, body, *, fc, ec, stripe=None, icon=None, title_size=8.5, body_size=8.0):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = ppt_rgb(fc)
    shp.line.color.rgb = ppt_rgb(ec)
    shp.line.width = Pt(1.0)
    if stripe:
        bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x + 0.03), Inches(y + 0.04), Inches(w - 0.06), Inches(0.08))
        bar.fill.solid()
        bar.fill.fore_color.rgb = ppt_rgb(stripe)
        bar.line.fill.background()
    if icon:
        circ = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x + 0.12), Inches(y + 0.17), Inches(0.22), Inches(0.22))
        circ.fill.solid()
        circ.fill.fore_color.rgb = ppt_rgb("#FFFFFF")
        circ.line.color.rgb = ppt_rgb(ec)
        circ.line.width = Pt(0.8)
        ppt_textbox(slide, x + 0.12, y + 0.16, 0.22, 0.22, icon.upper()[:2], size=4.8, color=ec, bold=True, align=PP_ALIGN.CENTER)
        title_x = x + 0.40
        title_w = w - 0.46
    else:
        title_x = x + 0.12
        title_w = w - 0.24
    ppt_textbox(slide, title_x, y + 0.12, title_w, 0.24, title, size=title_size, color=ec, bold=True)
    ppt_textbox(slide, x + 0.12, y + 0.38, w - 0.24, h - 0.45, body, size=body_size, color=PAL["ink"], align=PP_ALIGN.CENTER)
    return shp


def ppt_arrow(slide, x1, y1, x2, y2, *, color=None, dashed=False):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = ppt_rgb(color or PAL["muted"])
    c.line.width = Pt(1.2)
    c.line.end_arrowhead = True
    if dashed:
        c.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    return c


def ppt_layer(slide, x, y, w, h, title, *, fc, color):
    shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = ppt_rgb(fc)
    shp.line.color.rgb = ppt_rgb(fc)
    ppt_textbox(slide, x + 0.10, y + 0.08, w - 0.2, 0.28, title, size=11, color=color, bold=True)


def build_pptx():
    FIG_DIR.mkdir(parents=True, exist_ok=True)

    def base_prs():
        prs = Presentation()
        prs.slide_width = Inches(16)
        prs.slide_height = Inches(9)
        return prs

    combined = base_prs()

    def add_fig1(prs):
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = ppt_rgb("#FFFFFF")
        ppt_textbox(slide, 0.38, 0.20, 12.0, 0.42, "Privacy-aware edge-cloud semantic triage framework", size=21, color=PAL["ink"], bold=True)
        ppt_layer(slide, 0.45, 0.90, 2.1, 7.35, "Symbol map", fc=PAL["gray2"], color=PAL["ink"])
        ppt_layer(slide, 2.82, 0.90, 7.70, 7.35, "Local edge environment", fc="#F4F8FB", color=PAL["blue"])
        ppt_layer(slide, 10.95, 0.90, 4.70, 7.35, "Cloud / operator triage environment", fc="#FAFBFD", color=PAL["blue"])
        ppt_box(slide, 3.05, 1.35, 1.70, 1.00, "Log sources", "HDFS sessions\nBGL windows", fc="#FFFFFF", ec=PAL["blue"], stripe=PAL["blue"], icon="db")
        ppt_box(slide, 5.05, 1.35, 1.70, 1.00, "Parser", "regex masks\ntemplates\nlevels", fc="#FFFFFF", ec=PAL["blue"], stripe=PAL["blue"], icon="pr")
        ppt_box(slide, 7.10, 1.35, 1.85, 1.00, "Feature map", "counts\nTF-IDF\nID n-grams", fc="#FFFFFF", ec=PAL["blue"], stripe=PAL["blue"], icon="ft")
        ppt_box(slide, 3.35, 3.40, 2.35, 1.12, "Edge detector bank", "LR / RF / SVM / IF\nscores, labels, errors", fc=PAL["teal2"], ec=PAL["teal"], stripe=PAL["teal"], icon="ed")
        ppt_box(slide, 6.25, 3.40, 2.55, 1.12, "Selection policy", "top-score\nuncertainty\nFP/FN-balanced\nmixed", fc=PAL["teal2"], ec=PAL["teal"], stripe=PAL["teal"], icon="sp")
        ppt_box(slide, 6.60, 5.45, 2.65, 1.18, "Evidence queue", "masked compact package\nline IDs preserved", fc=PAL["orange2"], ec=PAL["orange"], stripe=PAL["orange"], icon="eq")
        ppt_box(slide, 3.15, 5.50, 2.52, 1.12, "Local metric store", "full benchmark metrics\nraw evidence and labels\nremain local", fc="#FFFFFF", ec=PAL["muted"], stripe=PAL["line"], icon="lm")
        ppt_box(slide, 11.35, 2.10, 3.56, 1.04, "Schema-constrained LLM channel", "mock interface\nno diagnostic-quality claim", fc=PAL["blue3"], ec=PAL["blue"], stripe=PAL["blue"], icon="ll")
        ppt_box(slide, 11.35, 3.82, 3.56, 1.04, "Diagnostic JSON", "anomaly type\nroot-cause hypothesis\ncited evidence IDs", fc="#FFFFFF", ec=PAL["muted"], stripe=PAL["line"], icon="js")
        ppt_box(slide, 11.35, 5.54, 3.56, 1.04, "Operator review packet", "masked evidence\nuncertainty notes\nresponse recommendation", fc=PAL["green2"], ec=PAL["green"], stripe=PAL["green"], icon="op")
        for args in [(4.75, 1.85, 5.03, 1.85), (6.75, 1.85, 7.08, 1.85), (8.00, 2.35, 4.70, 3.40), (5.72, 3.96, 6.22, 3.96), (7.52, 4.52, 7.85, 5.45), (9.25, 6.05, 11.35, 2.62), (13.13, 3.14, 13.13, 3.82), (13.13, 4.86, 13.13, 5.54)]:
            ppt_arrow(slide, *args, color=PAL["blue"])
        ppt_arrow(slide, 12.28, 5.54, 7.52, 4.52, color=PAL["purple"], dashed=True)
        ppt_textbox(slide, 0.62, 1.25, 1.55, 0.65, "Legend\nsolid: task flow\ndashed: feedback", size=8, color=PAL["ink"], bold=True)
        ppt_textbox(slide, 0.62, 6.20, 1.58, 0.98, "67.14% prompt reduction\nleakage rate = 0.0\nreal LLM not claimed", size=8, color=PAL["muted"])
        return slide

    def add_fig2(prs):
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = ppt_rgb("#FFFFFF")
        ppt_textbox(slide, 0.38, 0.20, 12.6, 0.42, "RQ-driven experimental evaluation and triage workflow", size=21, color=PAL["ink"], bold=True)
        ppt_layer(slide, 0.42, 0.92, 12.45, 1.78, "Stage 1 - full public benchmark detection", fc=PAL["blue3"], color=PAL["blue"])
        ppt_layer(slide, 0.42, 3.32, 12.45, 2.18, "RQ1-RQ3 - robustness, error, and novelty diagnostics", fc=PAL["teal2"], color=PAL["teal"])
        ppt_layer(slide, 0.42, 6.00, 12.45, 2.10, "Stage 2D - privacy-aware triage packaging", fc=PAL["orange2"], color=PAL["orange"])
        ppt_layer(slide, 13.12, 0.92, 2.52, 7.18, "Governance", fc=PAL["gray2"], color=PAL["ink"])
        for x, t, b, ic in [(0.75, "Data", "LogHub / Zenodo\nHDFS + BGL", "dt"), (2.75, "Prepare", "parse logs\nsession/window builder", "pr"), (4.90, "Protocol", "random split\nchronological split", "pt"), (7.05, "Grid", "3 feature families\nx 4 model families", "gd"), (9.45, "Anchor", "60-row metric matrix\nfull benchmark tags", "an")]:
            ppt_box(slide, x, 1.27, 1.72, 0.95, t, b, fc="#FFFFFF", ec=PAL["blue"], stripe=PAL["blue"], icon=ic, body_size=7)
        for x in [2.47, 4.47, 6.62, 9.05]:
            ppt_arrow(slide, x, 1.74, x + 0.24, 1.74, color=PAL["blue"])
        for x, t, b, ic in [(0.82, "RQ1 temporal drift", "six test segments\nF1 / recall\nnovelty ratio", "r1"), (3.47, "RQ2 error cases", "easy / medium / hard\nTP / FP / FN\nerror templates", "r2"), (6.12, "RQ3 template novelty", "seen vs unseen windows\nrecall / FP / FN\nparser instability", "r3"), (8.94, "Parser sensitivity", "parser v1/v2\nsingletons\nmalformed lines", "ps")]:
            ppt_box(slide, x, 3.84, 2.15, 1.08, t, b, fc="#FFFFFF", ec=PAL["teal"], stripe=PAL["teal"], icon=ic, body_size=7)
        for x, t, b, ic in [(0.72, "Policy", "full-cloud\ntop-score\nuncertainty\nmixed", "pl"), (2.85, "Budget", "10, 20, 38\n50, 100\nN_i / N_max", "bd"), (4.96, "Mask", "none / basic / full\nleakage rate", "mk"), (7.07, "Prompt", "full / compact\nhigh-signal\nrare-first", "pm"), (9.25, "Estimate", "call ratio\ntokens\ncoverage", "es"), (11.12, "Validate", "deterministic JSON\nschema success", "vl")]:
            ppt_box(slide, x, 6.45, 1.52, 1.02, t, b, fc="#FFFFFF", ec=PAL["orange"], stripe=PAL["orange"], icon=ic, body_size=6.7)
        for x in [2.24, 4.37, 6.48, 8.59, 10.77]:
            ppt_arrow(slide, x, 6.96, x + 0.22, 6.96, color=PAL["orange"])
        ppt_arrow(slide, 7.12, 4.92, 1.44, 6.45, color=PAL["purple"], dashed=True)
        ppt_arrow(slide, 10.02, 4.92, 7.82, 6.45, color=PAL["purple"], dashed=True)
        ppt_textbox(slide, 13.46, 1.25, 1.80, 5.85, "Result tags\n\nfull benchmark\n\nCSV/JSON figures\n\nmock package only\n\nreal LLM unavailable\n\nopen-release notes", size=8, color=PAL["ink"], bold=True, align=PP_ALIGN.CENTER)
        ppt_textbox(slide, 13.40, 7.32, 1.95, 0.46, "Legend: solid = task flow; dashed = feedback/control", size=6.5, color=PAL["muted"])
        return slide

    add_fig1(combined)
    add_fig2(combined)
    combined.save(FIG_DIR / "Fig1_Fig2_editable.pptx")

    for name, add_fn in [("Fig1-Framework.pptx", add_fig1), ("Fig2-ExperimentalPipeline.pptx", add_fig2)]:
        prs = base_prs()
        add_fn(prs)
        prs.save(FIG_DIR / name)

    # Also keep the canonical lower-case PPTX files next to the PDFs used by LaTeX.
    for src, dst in [("Fig1-Framework.pptx", "fig1_framework.pptx"), ("Fig2-ExperimentalPipeline.pptx", "fig2_experimental_pipeline.pptx")]:
        (FIG_DIR / dst).write_bytes((FIG_DIR / src).read_bytes())


def main():
    fig1_matplotlib()
    fig2_matplotlib()
    build_pptx()


if __name__ == "__main__":
    main()
