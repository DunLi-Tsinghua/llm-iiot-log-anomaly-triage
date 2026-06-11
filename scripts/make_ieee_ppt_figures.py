from __future__ import annotations

from pathlib import Path
from textwrap import fill

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "paper" / "manuscript" / "figures"

PALETTE = {
    "ink": "#243447",
    "slate": "#365A7C",
    "blue": "#3D6FA3",
    "blue_light": "#EAF2F8",
    "teal": "#2F7F7A",
    "teal_light": "#E8F4F1",
    "green": "#4F8A61",
    "green_light": "#EEF6EF",
    "amber": "#B37A22",
    "amber_light": "#FFF4DF",
    "gray": "#6A7380",
    "gray_line": "#B8C2CC",
    "gray_light": "#F5F7FA",
    "white": "#FFFFFF",
    "red": "#9A4A3F",
    "red_light": "#F8ECEA",
}


def rgb(hex_color: str) -> RGBColor:
    hex_color = hex_color.lstrip("#")
    return RGBColor(int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16))


def setup_ax():
    fig, ax = plt.subplots(figsize=(16, 9))
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 9)
    ax.axis("off")
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")
    return fig, ax


def wrapped(text: str, width: int) -> str:
    return "\n".join(fill(line, width=width) for line in text.splitlines())


def rounded_box(
    ax,
    x,
    y,
    w,
    h,
    text,
    *,
    fc,
    ec,
    stripe=None,
    fontsize=10.5,
    title=None,
    title_size=9,
    lw=1.35,
    r=0.08,
    color=None,
    wrap=22,
):
    patch = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle=f"round,pad=0.02,rounding_size={r}",
        facecolor=fc,
        edgecolor=ec,
        linewidth=lw,
        zorder=2,
    )
    ax.add_patch(patch)
    if stripe:
        ax.add_patch(
            Rectangle((x + 0.02, y + h - 0.17), w - 0.04, 0.12, facecolor=stripe, edgecolor="none", zorder=3)
        )
    if title:
        ax.text(
            x + 0.16,
            y + h - 0.34,
            title,
            ha="left",
            va="center",
            fontsize=title_size,
            color=color or ec,
            fontweight="bold",
            zorder=4,
        )
        y_text = y + h * 0.39
    else:
        y_text = y + h * 0.50
    ax.text(
        x + w / 2,
        y_text,
        wrapped(text, width=wrap),
        ha="center",
        va="center",
        fontsize=fontsize,
        color=color or PALETTE["ink"],
        linespacing=1.15,
        zorder=4,
    )


def label(ax, x, y, text, *, size=10, color=None, weight="normal", ha="left", va="center"):
    ax.text(x, y, text, fontsize=size, color=color or PALETTE["ink"], fontweight=weight, ha=ha, va=va)


def pill(ax, x, y, w, text, *, fc, ec=None, color=None, size=8.4):
    ax.add_patch(
        FancyBboxPatch(
            (x, y),
            w,
            0.32,
            boxstyle="round,pad=0.02,rounding_size=0.16",
            facecolor=fc,
            edgecolor=ec or fc,
            linewidth=0.8,
            zorder=5,
        )
    )
    ax.text(x + w / 2, y + 0.16, text, fontsize=size, color=color or PALETTE["ink"], ha="center", va="center", zorder=6)


def arrow(ax, start, end, *, color=None, lw=1.5, rad=0.0, ms=13, z=1):
    arr = FancyArrowPatch(
        start,
        end,
        arrowstyle="-|>",
        mutation_scale=ms,
        linewidth=lw,
        color=color or PALETTE["gray"],
        connectionstyle=f"arc3,rad={rad}",
        shrinkA=4,
        shrinkB=4,
        zorder=z,
    )
    ax.add_patch(arr)


def save_all(fig, stem):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{stem}.pdf", bbox_inches="tight", pad_inches=0.04)
    fig.savefig(OUT / f"{stem}.svg", bbox_inches="tight", pad_inches=0.04)
    fig.savefig(OUT / f"{stem}.png", bbox_inches="tight", pad_inches=0.04, dpi=220)
    plt.close(fig)


def make_fig1():
    fig, ax = setup_ax()

    ax.add_patch(Rectangle((0.35, 1.15), 9.25, 7.15, facecolor=PALETTE["gray_light"], edgecolor="none", zorder=0))
    ax.add_patch(Rectangle((10.35, 1.15), 5.25, 7.15, facecolor="#FAFBFC", edgecolor="none", zorder=0))
    ax.plot([10.05, 10.05], [1.15, 8.30], color=PALETTE["gray_line"], lw=1.8, ls=(0, (5, 5)), zorder=1)

    label(ax, 0.55, 8.45, "Privacy-aware edge-cloud semantic triage framework", size=17, color=PALETTE["ink"], weight="bold")
    label(ax, 0.58, 8.05, "Local edge processing", size=10.5, color=PALETTE["slate"], weight="bold")
    label(ax, 10.55, 8.05, "Cloud-side semantic triage", size=10.5, color=PALETTE["slate"], weight="bold")
    label(ax, 10.18, 7.50, "privacy boundary", size=8.5, color=PALETTE["gray"], weight="bold", ha="center")
    label(ax, 10.18, 7.22, "masked compact evidence only", size=8.0, color=PALETTE["gray"], ha="center")

    rounded_box(ax, 0.70, 6.55, 2.00, 1.10, "HDFS block sessions\nBGL 300-s windows", title="Public logs", fc=PALETTE["blue_light"], ec=PALETTE["slate"], stripe=PALETTE["blue"], fontsize=9.2, wrap=19)
    rounded_box(ax, 3.05, 6.55, 2.10, 1.10, "Regex normalization\ntemplates and event IDs", title="Parsing", fc=PALETTE["blue_light"], ec=PALETTE["slate"], stripe=PALETTE["blue"], fontsize=9.2, wrap=20)
    rounded_box(ax, 5.55, 6.55, 2.35, 1.10, "Event counts\nTF-IDF\nID n-grams", title="Features", fc=PALETTE["blue_light"], ec=PALETTE["slate"], stripe=PALETTE["blue"], fontsize=9.2, wrap=18)

    rounded_box(ax, 2.25, 4.55, 2.75, 1.20, "LR, RF, SVM, IF\nscores and predictions", title="Edge detectors", fc=PALETTE["teal_light"], ec=PALETTE["teal"], stripe=PALETTE["teal"], fontsize=9.2, wrap=22)
    rounded_box(ax, 5.55, 4.55, 3.10, 1.20, "top-score, uncertainty,\nFP/FN-balanced, mixed", title="Budgeted selector", fc=PALETTE["teal_light"], ec=PALETTE["teal"], stripe=PALETTE["teal"], fontsize=9.0, wrap=26)
    rounded_box(ax, 5.95, 2.42, 3.20, 1.28, "masked fields\ncompact prompt\nstable evidence-line IDs", title="Evidence package", fc=PALETTE["amber_light"], ec=PALETTE["amber"], stripe=PALETTE["amber"], fontsize=9.0, wrap=23)
    rounded_box(ax, 0.85, 2.35, 3.25, 1.25, "benchmark metrics,\nraw evidence, and labels\nremain local", title="Local governance", fc="#F8FAFC", ec=PALETTE["gray"], stripe=PALETTE["gray_line"], fontsize=8.8, wrap=24)

    rounded_box(ax, 11.00, 5.75, 3.90, 1.28, "schema-constrained\nsemantic triage interface", title="Mock-ready LLM channel", fc=PALETTE["blue_light"], ec=PALETTE["slate"], stripe=PALETTE["blue"], fontsize=9.3, wrap=25)
    rounded_box(ax, 11.00, 3.75, 3.90, 1.28, "anomaly type, root cause,\nsecurity relevance,\ncited evidence IDs", title="Diagnostic JSON", fc="#F8FAFC", ec=PALETTE["gray"], stripe=PALETTE["gray_line"], fontsize=8.9, wrap=26)
    rounded_box(ax, 11.00, 1.82, 3.90, 1.22, "operator review packet\n(no raw logs;\nno real LLM claim)", title="Auditable output", fc=PALETTE["green_light"], ec=PALETTE["green"], stripe=PALETTE["green"], fontsize=8.8, wrap=27)

    arrow(ax, (2.72, 7.10), (3.02, 7.10), color=PALETTE["slate"])
    arrow(ax, (5.18, 7.10), (5.52, 7.10), color=PALETTE["slate"])
    arrow(ax, (6.70, 6.50), (3.80, 5.80), color=PALETTE["slate"], rad=0.08)
    arrow(ax, (5.03, 5.15), (5.50, 5.15), color=PALETTE["teal"])
    arrow(ax, (7.10, 4.50), (7.30, 3.75), color=PALETTE["teal"])
    arrow(ax, (4.00, 4.50), (2.60, 3.65), color=PALETTE["gray"], rad=-0.05)
    arrow(ax, (9.18, 3.05), (10.93, 6.18), color=PALETTE["amber"], rad=-0.08, lw=1.7)
    arrow(ax, (12.95, 5.72), (12.95, 5.08), color=PALETTE["gray"])
    arrow(ax, (12.95, 3.72), (12.95, 3.08), color=PALETTE["gray"])

    pill(ax, 6.05, 2.02, 0.92, "mask", fc="#F7E2D7", ec=PALETTE["red"], color=PALETTE["red"])
    pill(ax, 7.07, 2.02, 1.05, "compress", fc="#FFF1D6", ec=PALETTE["amber"], color=PALETTE["amber"])
    pill(ax, 8.24, 2.02, 0.82, "cite IDs", fc="#E9F4EE", ec=PALETTE["green"], color=PALETTE["green"])
    pill(ax, 0.70, 1.15, 1.45, "full HDFS/BGL", fc=PALETTE["blue_light"], ec=PALETTE["slate"], color=PALETTE["slate"])
    pill(ax, 2.28, 1.15, 1.78, "no 2k smoke tests", fc="#F8FAFC", ec=PALETTE["gray"], color=PALETTE["gray"])
    pill(ax, 11.05, 1.15, 1.68, "mock schema only", fc="#F8FAFC", ec=PALETTE["gray"], color=PALETTE["gray"])
    pill(ax, 12.88, 1.15, 1.76, "real LLM gap explicit", fc=PALETTE["red_light"], ec=PALETTE["red"], color=PALETTE["red"])

    save_all(fig, "fig1_framework")


def make_fig2():
    fig, ax = setup_ax()

    ax.add_patch(Rectangle((0.35, 6.25), 12.55, 2.00, facecolor=PALETTE["blue_light"], edgecolor="none", zorder=0))
    ax.add_patch(Rectangle((0.35, 3.55), 12.55, 2.25, facecolor=PALETTE["teal_light"], edgecolor="none", zorder=0))
    ax.add_patch(Rectangle((0.35, 1.05), 12.55, 2.05, facecolor=PALETTE["amber_light"], edgecolor="none", zorder=0))
    ax.add_patch(Rectangle((13.20, 1.05), 2.45, 7.20, facecolor="#F8FAFC", edgecolor=PALETTE["gray_line"], linewidth=1.0, zorder=0))

    label(ax, 0.55, 8.55, "Reproducible experimental and triage workflow", size=17, color=PALETTE["ink"], weight="bold")
    label(ax, 0.58, 7.97, "Stage 1: full public benchmark detection", size=10.5, color=PALETTE["slate"], weight="bold")

    top_boxes = [
        (0.70, "LogHub/Zenodo\nHDFS + BGL", "Data"),
        (2.90, "parse logs\nbuild windows", "Processing"),
        (5.15, "random and\nchronological", "Splits"),
        (7.35, "3 feature families\nx 4 models", "Models"),
        (9.70, "60-row metric\nmatrix", "Anchor"),
    ]
    for x, text, title in top_boxes:
        rounded_box(ax, x, 6.72, 1.78, 0.92, text, title=title, fc="#FFFFFF", ec=PALETTE["slate"], stripe=PALETTE["blue"], fontsize=8.2, title_size=7.3, wrap=18)
    for x in [2.48, 4.72, 6.97, 9.20]:
        arrow(ax, (x, 7.18), (x + 0.36, 7.18), color=PALETTE["slate"], ms=11)

    label(ax, 0.58, 5.50, "RQ-driven robustness diagnostics", size=10.5, color=PALETTE["teal"], weight="bold")
    rounded_box(ax, 0.80, 4.00, 2.60, 1.08, "segment F1\nanomaly ratio\ntemplate novelty", title="RQ1 temporal drift", fc="#FFFFFF", ec=PALETTE["teal"], stripe=PALETTE["teal"], fontsize=7.9, title_size=7.3, wrap=21)
    rounded_box(ax, 3.85, 4.00, 2.60, 1.08, "easy / medium / hard\nTP, FP, FN\nerror templates", title="RQ2 hard windows", fc="#FFFFFF", ec=PALETTE["teal"], stripe=PALETTE["teal"], fontsize=7.9, title_size=7.3, wrap=22)
    rounded_box(ax, 6.90, 4.00, 2.60, 1.08, "seen vs unseen\ntemplate windows\nrecall and FN", title="RQ3 novelty effect", fc="#FFFFFF", ec=PALETTE["teal"], stripe=PALETTE["teal"], fontsize=7.9, title_size=7.3, wrap=22)
    rounded_box(ax, 9.95, 4.00, 2.35, 1.08, "parser v1/v2\nsingleton templates\nmalformed lines", title="Parser sensitivity", fc="#FFFFFF", ec=PALETTE["teal"], stripe=PALETTE["teal"], fontsize=7.6, title_size=7.1, wrap=21)

    arrow(ax, (10.58, 6.68), (2.05, 5.12), color=PALETTE["slate"], rad=0.08, lw=1.2, ms=10)
    arrow(ax, (10.58, 6.68), (5.15, 5.12), color=PALETTE["slate"], rad=0.03, lw=1.2, ms=10)
    arrow(ax, (10.58, 6.68), (8.20, 5.12), color=PALETTE["slate"], rad=-0.03, lw=1.2, ms=10)
    arrow(ax, (10.58, 6.68), (11.10, 5.12), color=PALETTE["slate"], rad=-0.10, lw=1.2, ms=10)

    label(ax, 0.58, 2.80, "Stage 2D: privacy-aware triage packaging", size=10.5, color=PALETTE["amber"], weight="bold")
    bottom_boxes = [
        (0.75, "budgets 10-100\npolicy comparison", "Select"),
        (3.00, "no/basic/full\nfield masking", "Mask"),
        (5.25, "full, compact,\nhigh-signal, rare-first", "Compress"),
        (7.70, "call ratio\ntoken estimates\ncoverage", "Estimate"),
        (10.15, "deterministic JSON\nschema checks", "Validate"),
    ]
    for x, text, title in bottom_boxes:
        rounded_box(ax, x, 1.45, 1.88, 1.02, text, title=title, fc="#FFFFFF", ec=PALETTE["amber"], stripe=PALETTE["amber"], fontsize=7.6, title_size=7.2, wrap=20)
    for x in [2.63, 4.88, 7.33, 9.78]:
        arrow(ax, (x, 1.96), (x + 0.30, 1.96), color=PALETTE["amber"], ms=11)

    arrow(ax, (8.20, 3.98), (2.00, 2.50), color=PALETTE["teal"], rad=-0.08, lw=1.2, ms=10)
    arrow(ax, (11.10, 3.98), (3.95, 2.50), color=PALETTE["teal"], rad=-0.10, lw=1.2, ms=10)

    pill(ax, 0.78, 3.12, 1.78, "RQ4 budget policies", fc="#FFF7E8", ec=PALETTE["amber"], color=PALETTE["amber"], size=7.2)
    pill(ax, 3.05, 3.12, 2.30, "RQ5 privacy-compression", fc="#FFF7E8", ec=PALETTE["amber"], color=PALETTE["amber"], size=7.2)
    pill(ax, 5.72, 3.12, 1.75, "mock mode only", fc=PALETTE["red_light"], ec=PALETTE["red"], color=PALETTE["red"], size=7.2)

    label(ax, 13.45, 7.70, "Result governance", size=9.5, color=PALETTE["ink"], weight="bold")
    rounded_box(ax, 13.45, 6.35, 1.85, 0.82, "Stage 1 metrics\nfull benchmark", fc=PALETTE["blue_light"], ec=PALETTE["slate"], fontsize=7.4, wrap=18)
    rounded_box(ax, 13.45, 5.15, 1.85, 0.82, "RQ tables and\nfigures from CSV", fc=PALETTE["teal_light"], ec=PALETTE["teal"], fontsize=7.4, wrap=18)
    rounded_box(ax, 13.45, 3.95, 1.85, 0.82, "triage package\nestimates only", fc=PALETTE["amber_light"], ec=PALETTE["amber"], fontsize=7.4, wrap=18)
    rounded_box(ax, 13.45, 2.75, 1.85, 0.82, "real LLM quality\nunavailable", fc=PALETTE["red_light"], ec=PALETTE["red"], fontsize=7.4, wrap=18)
    rounded_box(ax, 13.45, 1.45, 1.85, 0.86, "open-release notes\npreserve tags", fc="#FFFFFF", ec=PALETTE["gray"], fontsize=7.2, wrap=18)

    arrow(ax, (11.98, 1.95), (13.42, 1.90), color=PALETTE["gray"], rad=0.0, lw=1.2, ms=10)
    save_all(fig, "fig2_experimental_pipeline")


def add_ppt_box(slide, x, y, w, h, text, *, fill, line, title=None, stripe=None, font_size=14):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = rgb(fill)
    shp.line.color.rgb = rgb(line)
    shp.line.width = Pt(1.25)
    if stripe:
        bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x + 0.03), Inches(y + 0.04), Inches(w - 0.06), Inches(0.08))
        bar.fill.solid()
        bar.fill.fore_color.rgb = rgb(stripe)
        bar.line.fill.background()
    tx = shp.text_frame
    tx.clear()
    tx.vertical_anchor = MSO_ANCHOR.MIDDLE
    if title:
        p = tx.paragraphs[0]
        p.text = title
        p.font.bold = True
        p.font.size = Pt(font_size - 3)
        p.font.color.rgb = rgb(line)
        p.alignment = PP_ALIGN.CENTER
        p2 = tx.add_paragraph()
        p2.text = text
        p2.font.size = Pt(font_size)
        p2.font.color.rgb = rgb(PALETTE["ink"])
        p2.alignment = PP_ALIGN.CENTER
    else:
        p = tx.paragraphs[0]
        p.text = text
        p.font.size = Pt(font_size)
        p.font.color.rgb = rgb(PALETTE["ink"])
        p.alignment = PP_ALIGN.CENTER
    return shp


def add_ppt_title(slide, x, y, text, *, size=22, color=None):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(10.5), Inches(0.4))
    p = box.text_frame.paragraphs[0]
    p.text = text
    p.font.bold = True
    p.font.size = Pt(size)
    p.font.color.rgb = rgb(color or PALETTE["ink"])
    return box


def add_ppt_arrow(slide, x1, y1, x2, y2, *, color=None):
    conn = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    conn.line.color.rgb = rgb(color or PALETTE["gray"])
    conn.line.width = Pt(1.4)
    conn.line.end_arrowhead = True


def make_pptx():
    for stem in ["fig1_framework", "fig2_experimental_pipeline"]:
        prs = Presentation()
        prs.slide_width = Inches(16)
        prs.slide_height = Inches(9)
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = rgb("#FFFFFF")

        if stem == "fig1_framework":
            add_ppt_title(slide, 0.55, 0.35, "Privacy-aware edge-cloud semantic triage framework", size=22)
            add_ppt_box(slide, 0.70, 1.45, 2.00, 1.05, "HDFS sessions\nBGL windows", fill=PALETTE["blue_light"], line=PALETTE["slate"], title="Public logs", stripe=PALETTE["blue"], font_size=13)
            add_ppt_box(slide, 3.05, 1.45, 2.10, 1.05, "templates\nevent IDs", fill=PALETTE["blue_light"], line=PALETTE["slate"], title="Parsing", stripe=PALETTE["blue"], font_size=13)
            add_ppt_box(slide, 5.55, 1.45, 2.35, 1.05, "counts\nTF-IDF\nn-grams", fill=PALETTE["blue_light"], line=PALETTE["slate"], title="Features", stripe=PALETTE["blue"], font_size=13)
            add_ppt_box(slide, 2.25, 3.45, 2.75, 1.15, "LR, RF, SVM, IF\nscores", fill=PALETTE["teal_light"], line=PALETTE["teal"], title="Edge detectors", stripe=PALETTE["teal"], font_size=13)
            add_ppt_box(slide, 5.55, 3.45, 3.10, 1.15, "top-score, uncertainty\nFP/FN-balanced", fill=PALETTE["teal_light"], line=PALETTE["teal"], title="Budgeted selector", stripe=PALETTE["teal"], font_size=12)
            add_ppt_box(slide, 5.95, 5.80, 3.20, 1.20, "masked fields\ncompact prompt\nline IDs", fill=PALETTE["amber_light"], line=PALETTE["amber"], title="Evidence package", stripe=PALETTE["amber"], font_size=12)
            add_ppt_box(slide, 0.85, 5.95, 3.25, 1.15, "metrics and raw evidence\nremain local", fill="#F8FAFC", line=PALETTE["gray"], title="Local governance", stripe=PALETTE["gray_line"], font_size=12)
            add_ppt_box(slide, 11.00, 2.35, 3.90, 1.20, "schema-constrained\nsemantic triage", fill=PALETTE["blue_light"], line=PALETTE["slate"], title="Mock-ready LLM channel", stripe=PALETTE["blue"], font_size=13)
            add_ppt_box(slide, 11.00, 4.30, 3.90, 1.20, "root cause\nsecurity relevance\ncited IDs", fill="#F8FAFC", line=PALETTE["gray"], title="Diagnostic JSON", stripe=PALETTE["gray_line"], font_size=12)
            add_ppt_box(slide, 11.00, 6.25, 3.90, 1.15, "operator review\nno raw logs\nno real LLM claim", fill=PALETTE["green_light"], line=PALETTE["green"], title="Auditable output", stripe=PALETTE["green"], font_size=12)
            for a in [(2.7, 2.0, 3.0, 2.0), (5.15, 2.0, 5.55, 2.0), (6.75, 2.5, 3.65, 3.45), (5.0, 4.0, 5.55, 4.0), (7.1, 4.6, 7.3, 5.8), (9.15, 6.4, 11.0, 2.95), (12.95, 3.55, 12.95, 4.30), (12.95, 5.50, 12.95, 6.25)]:
                add_ppt_arrow(slide, *a)
        else:
            add_ppt_title(slide, 0.55, 0.35, "Reproducible experimental and triage workflow", size=22)
            for x, text, title in [
                (0.70, "HDFS + BGL", "Data"),
                (2.90, "parse\nwindow", "Processing"),
                (5.15, "random\nchronological", "Splits"),
                (7.35, "features\nx models", "Models"),
                (9.70, "metric\nmatrix", "Anchor"),
            ]:
                add_ppt_box(slide, x, 1.35, 1.78, 0.95, text, fill="#FFFFFF", line=PALETTE["slate"], title=title, stripe=PALETTE["blue"], font_size=12)
            for x, text, title in [
                (0.80, "segment F1\nnovelty", "RQ1 temporal"),
                (3.85, "easy/medium/hard\nTP FP FN", "RQ2 errors"),
                (6.90, "seen vs unseen\nrecall FN", "RQ3 novelty"),
                (9.95, "parser v1/v2\nsingletons", "Parser"),
            ]:
                add_ppt_box(slide, x, 4.00, 2.60 if x < 9 else 2.35, 1.05, text, fill="#FFFFFF", line=PALETTE["teal"], title=title, stripe=PALETTE["teal"], font_size=11)
            for x, text, title in [
                (0.75, "budgets\npolicies", "Select"),
                (3.00, "masking\nmodes", "Mask"),
                (5.25, "prompt\nvariants", "Compress"),
                (7.70, "call ratio\ntokens", "Estimate"),
                (10.15, "mock JSON\nschema", "Validate"),
            ]:
                add_ppt_box(slide, x, 6.45, 1.88, 0.98, text, fill="#FFFFFF", line=PALETTE["amber"], title=title, stripe=PALETTE["amber"], font_size=11)
            add_ppt_box(slide, 13.45, 1.35, 1.85, 5.90, "full benchmark\nCSV figures\nmock estimates\nreal LLM unavailable\nrelease tags", fill="#F8FAFC", line=PALETTE["gray"], title="Result governance", stripe=PALETTE["gray_line"], font_size=11)
            for x in [2.48, 4.72, 6.97, 9.20, 2.63, 4.88, 7.33, 9.78]:
                y = 1.82 if x in [2.48, 4.72, 6.97, 9.20] else 6.95
                add_ppt_arrow(slide, x, y, x + 0.35, y)
        prs.save(OUT / f"{stem}.pptx")


def main():
    make_fig1()
    make_fig2()
    make_pptx()


if __name__ == "__main__":
    main()
