from __future__ import annotations

import math
import shutil
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Circle, Polygon, Rectangle
from pptx import Presentation
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor


ROOT = Path(__file__).resolve().parents[1]
FIG_DIR = ROOT / "paper" / "manuscript" / "figures"
FONT = "Arial"

PALETTE = {
    "blue": "#1F4E79",
    "blue_mid": "#5B7FA4",
    "blue_fill": "#D9EAF7",
    "teal": "#4F8A78",
    "teal_fill": "#DDEFE7",
    "orange": "#C8782E",
    "orange_fill": "#FCE4C4",
    "purple": "#7B6FA8",
    "purple_fill": "#E8E4F3",
    "gray": "#404040",
    "gray_mid": "#8B95A1",
    "gray_fill": "#F2F4F7",
    "white": "#FFFFFF",
    "border": "#7A8693",
}


def rgb(hex_color: str) -> RGBColor:
    h = hex_color.lstrip("#")
    return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def pt_to_inches(value: float) -> float:
    return value / 72.0


def add_ppt_text(slide, x, y, w, h, text, size=9, bold=False, color=None,
                 align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP, italic=False):
    shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = shape.text_frame
    tf.clear()
    tf.margin_left = Inches(0.02)
    tf.margin_right = Inches(0.02)
    tf.margin_top = Inches(0.01)
    tf.margin_bottom = Inches(0.01)
    tf.word_wrap = True
    tf.vertical_anchor = valign
    lines = text.split("\n")
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = line
        p.alignment = align
        p.space_after = Pt(0)
        for run in p.runs:
            run.font.name = FONT
            run.font.size = Pt(size)
            run.font.bold = bold
            run.font.italic = italic
            run.font.color.rgb = rgb(color or PALETTE["gray"])
    return shape


def style_shape(shape, fill, stroke=None, width=1.0, transparency=0):
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(fill)
    shape.fill.transparency = transparency
    shape.line.color.rgb = rgb(stroke or PALETTE["border"])
    shape.line.width = Pt(width)
    try:
        shape.shadow.inherit = False
    except Exception:
        pass


def add_ppt_round(slide, x, y, w, h, fill, stroke=None, radius=True, width=1.0):
    kind = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    style_shape(shape, fill, stroke, width)
    return shape


def add_ppt_container(slide, x, y, w, h, title, fill=PALETTE["gray_fill"], accent=PALETTE["blue"]):
    add_ppt_round(slide, x, y, w, h, fill, PALETTE["border"], width=1.1)
    add_ppt_round(slide, x + 0.06, y + 0.08, 0.09, h - 0.16, accent, accent, radius=False, width=0.0)
    add_ppt_text(slide, x + 0.22, y + 0.08, w - 0.34, 0.28, title, size=12.5, bold=True, color=PALETTE["blue"])


def add_ppt_icon(slide, x, y, size, label, shape="circle", color=None, fill=None):
    color = color or PALETTE["blue"]
    fill = fill or PALETTE["white"]
    if shape == "db":
        shp = slide.shapes.add_shape(MSO_SHAPE.CAN, Inches(x), Inches(y), Inches(size), Inches(size * 0.78))
    elif shape == "cloud":
        shp = slide.shapes.add_shape(MSO_SHAPE.CLOUD, Inches(x), Inches(y), Inches(size * 1.12), Inches(size * 0.75))
    elif shape == "gear":
        shp = slide.shapes.add_shape(MSO_SHAPE.GEAR_6, Inches(x), Inches(y), Inches(size), Inches(size))
    elif shape == "doc":
        shp = slide.shapes.add_shape(MSO_SHAPE.FLOWCHART_DOCUMENT, Inches(x), Inches(y), Inches(size * 0.84), Inches(size))
    elif shape == "shield":
        shp = slide.shapes.add_shape(MSO_SHAPE.PENTAGON, Inches(x), Inches(y), Inches(size * 0.92), Inches(size))
        shp.rotation = 180
    elif shape == "cube":
        shp = slide.shapes.add_shape(MSO_SHAPE.CUBE, Inches(x), Inches(y), Inches(size), Inches(size))
    else:
        shp = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(size), Inches(size))
    style_shape(shp, fill, color, width=1.0)
    if label:
        add_ppt_text(slide, x, y + size * 0.25, size * 1.05, size * 0.35, label, size=5.6, bold=True,
                     color=color, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    return shp


def add_ppt_card(slide, x, y, w, h, title, body="", fill=None, accent=None, icon_label="", icon_shape="circle",
                 title_size=8.6, body_size=7.2):
    fill = fill or PALETTE["white"]
    accent = accent or PALETTE["blue"]
    add_ppt_round(slide, x, y, w, h, fill, PALETTE["border"], width=0.85)
    add_ppt_icon(slide, x + 0.08, y + 0.12, 0.25, icon_label, icon_shape, color=accent, fill=PALETTE["white"])
    add_ppt_text(slide, x + 0.40, y + 0.08, w - 0.48, 0.22, title, size=title_size, bold=True, color=PALETTE["gray"])
    if body:
        add_ppt_text(slide, x + 0.40, y + 0.34, w - 0.48, h - 0.40, body, size=body_size, color=PALETTE["gray_mid"])


def add_ppt_arrowhead(slide, x, y, angle_deg, color):
    s = 0.10
    tri = slide.shapes.add_shape(MSO_SHAPE.ISOSCELES_TRIANGLE, Inches(x - s / 2), Inches(y - s / 2), Inches(s), Inches(s))
    style_shape(tri, color, color, width=0.0)
    tri.rotation = angle_deg + 90


def add_ppt_line(slide, x1, y1, x2, y2, color=None, width=1.3, dashed=False, arrow=True):
    color = color or PALETTE["blue"]
    conn = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    conn.line.color.rgb = rgb(color)
    conn.line.width = Pt(width)
    if dashed:
        conn.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    if arrow:
        angle = math.degrees(math.atan2(y2 - y1, x2 - x1))
        add_ppt_arrowhead(slide, x2, y2, angle, color)
    return conn


def add_ppt_tag(slide, x, y, w, text, fill, accent):
    add_ppt_round(slide, x, y, w, 0.35, fill, accent, width=0.8)
    add_ppt_text(slide, x + 0.04, y + 0.07, w - 0.08, 0.18, text, size=6.8, bold=True,
                 color=PALETTE["gray"], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)


def new_prs():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    return prs, slide


def save_fig1_pptx(path: Path):
    prs, slide = new_prs()
    add_ppt_text(slide, 0.35, 0.18, 12.6, 0.36,
                 "Privacy-Aware Edge-Cloud Semantic Triage Framework",
                 size=23, bold=True, color=PALETTE["blue"], align=PP_ALIGN.CENTER)

    add_ppt_container(slide, 0.35, 0.82, 2.55, 5.72, "Industrial / IIoT Log Sources",
                      fill="#FAFBFC", accent=PALETTE["blue_mid"])
    sources = [
        ("IIoT devices", "event streams", "DEV", "cube"),
        ("Sensors / gateways", "edge gateway logs", "GW", "gear"),
        ("HDFS sessions", "block/session labels", "DB", "db"),
        ("BGL windows", "chronological windows", "LOG", "doc"),
        ("Public benchmark logs", "LogHub / Zenodo", "PUB", "db"),
    ]
    for i, item in enumerate(sources):
        add_ppt_card(slide, 0.58, 1.28 + i * 0.92, 2.08, 0.68, item[0], item[1],
                     fill=PALETTE["blue_fill"], accent=PALETTE["blue"], icon_label=item[2], icon_shape=item[3])

    add_ppt_container(slide, 3.18, 0.82, 5.10, 5.72, "Local Edge Environment",
                      fill=PALETTE["gray_fill"], accent=PALETTE["blue"])
    add_ppt_card(slide, 3.48, 1.24, 1.86, 0.72, "Log parser /\ntemplate extractor",
                 "template IDs, levels,\ncomponents", fill=PALETTE["blue_fill"], icon_label="TPL", icon_shape="doc")
    add_ppt_card(slide, 5.72, 1.24, 1.92, 0.72, "Feature\nconstruction",
                 "count, rarity,\nsequence features", fill=PALETTE["blue_fill"], icon_label="X", icon_shape="cube")
    add_ppt_line(slide, 5.34, 1.60, 5.72, 1.60, PALETTE["blue"])

    add_ppt_round(slide, 3.52, 2.26, 2.95, 1.35, PALETTE["white"], PALETTE["blue"], width=1.05)
    add_ppt_text(slide, 3.72, 2.38, 2.50, 0.25, "Lightweight detector bank", size=10, bold=True, color=PALETTE["blue"],
                 align=PP_ALIGN.CENTER)
    for j, lab in enumerate(["LR", "RF", "SVM", "IF"]):
        add_ppt_round(slide, 3.78 + j * 0.62, 2.80, 0.42, 0.38, PALETTE["blue_fill"], PALETTE["blue_mid"], width=0.8)
        add_ppt_text(slide, 3.78 + j * 0.62, 2.89, 0.42, 0.12, lab, size=7.8, bold=True, color=PALETTE["gray"],
                     align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    add_ppt_text(slide, 3.75, 3.25, 2.40, 0.18, "score distribution + anomaly score", size=7.0,
                 color=PALETTE["gray_mid"], align=PP_ALIGN.CENTER)

    add_ppt_card(slide, 6.80, 2.22, 1.18, 1.50, "Score and\nuncertainty",
                 "s_i, u_i\ncalibration", fill=PALETTE["purple_fill"], accent=PALETTE["purple"],
                 icon_label="CI", icon_shape="circle", title_size=8.0, body_size=6.8)
    add_ppt_card(slide, 4.00, 4.14, 1.86, 0.82, "Suspicious-window\nselector",
                 "budgeted, high-signal\nedge filter", fill=PALETTE["orange_fill"], accent=PALETTE["orange"],
                 icon_label="SEL", icon_shape="diamond")
    add_ppt_card(slide, 6.12, 4.14, 1.65, 0.82, "Split / parser\ndiagnostics",
                 "random vs chrono\nparser v1 / v2", fill=PALETTE["teal_fill"], accent=PALETTE["teal"],
                 icon_label="CHK", icon_shape="gear")
    add_ppt_line(slide, 4.46, 1.96, 4.74, 2.26, PALETTE["blue"])
    add_ppt_line(slide, 5.94, 1.96, 5.74, 2.26, PALETTE["blue"])
    add_ppt_line(slide, 6.47, 2.96, 6.80, 2.96, PALETTE["blue"])
    add_ppt_line(slide, 6.92, 3.72, 5.20, 4.14, PALETTE["blue_mid"], dashed=True)
    add_ppt_line(slide, 5.86, 4.55, 6.12, 4.55, PALETTE["teal"], dashed=True)

    add_ppt_line(slide, 2.66, 3.18, 3.48, 1.60, PALETTE["blue"])
    add_ppt_line(slide, 2.66, 4.00, 3.48, 2.98, PALETTE["blue"])

    boundary_x = 8.48
    add_ppt_line(slide, boundary_x, 0.92, boundary_x, 6.34, PALETTE["gray_mid"], width=1.2, dashed=True, arrow=False)
    add_ppt_icon(slide, boundary_x - 0.14, 2.58, 0.32, "", shape="shield", color=PALETTE["teal"], fill=PALETTE["teal_fill"])
    add_ppt_round(slide, 7.50, 5.48, 1.18, 0.48, PALETTE["white"], PALETTE["teal"], width=0.75)
    add_ppt_text(slide, 7.57, 5.58, 1.04, 0.22, "Privacy boundary\nmasked evidence only",
                 size=5.8, bold=True, color=PALETTE["teal"], align=PP_ALIGN.CENTER)

    add_ppt_container(slide, 8.78, 0.82, 4.20, 5.72, "Cloud / Operator Triage Environment",
                      fill="#FAFBFC", accent=PALETTE["orange"])
    cloud_items = [
        ("Privacy masking", "identifier, IP, path, host redaction", "LOCK", "shield", PALETTE["teal_fill"], PALETTE["teal"]),
        ("Evidence package", "template snippets + metadata", "PKG", "doc", PALETTE["blue_fill"], PALETTE["blue"]),
        ("Compact prompt builder", "compressed schema + selected evidence", "TOK", "circle", PALETTE["orange_fill"], PALETTE["orange"]),
        ("LLM triage channel", "real LLM pilot unavailable;\nmock dry run only", "LLM", "cloud", PALETTE["orange_fill"], PALETTE["orange"]),
        ("Diagnostic JSON", "structured triage output", "{}", "doc", PALETTE["purple_fill"], PALETTE["purple"]),
        ("Operator review packet", "alert, rationale, checklist", "OP", "circle", PALETTE["teal_fill"], PALETTE["teal"]),
    ]
    positions = [(9.05, 1.18), (10.94, 1.18), (9.05, 2.30), (10.94, 2.30), (9.05, 3.52), (10.94, 3.52)]
    for (title, body, lab, icon, fill, accent), (x, y) in zip(cloud_items, positions):
        add_ppt_card(slide, x, y, 1.60, 0.88, title, body, fill=fill, accent=accent, icon_label=lab, icon_shape=icon,
                     title_size=7.7, body_size=6.2)
    add_ppt_line(slide, 10.65, 1.62, 10.94, 1.62, PALETTE["blue"])
    add_ppt_line(slide, 9.84, 2.06, 9.84, 2.30, PALETTE["blue"])
    add_ppt_line(slide, 10.65, 2.74, 10.94, 2.74, PALETTE["orange"])
    add_ppt_line(slide, 9.84, 3.18, 9.84, 3.52, PALETTE["blue"])
    add_ppt_line(slide, 10.65, 3.96, 10.94, 3.96, PALETTE["teal"])
    add_ppt_line(slide, 5.86, 4.55, 9.05, 1.62, PALETTE["orange"], width=1.7)
    add_ppt_line(slide, 11.74, 4.40, 6.96, 5.18, PALETTE["teal"], width=1.1, dashed=True)

    tags = [
        ("Full HDFS/BGL benchmark", PALETTE["blue_fill"], PALETTE["blue"]),
        ("Temporal robustness", PALETTE["teal_fill"], PALETTE["teal"]),
        ("Parser instability analysis", PALETTE["teal_fill"], PALETTE["teal"]),
        ("Privacy masking", PALETTE["teal_fill"], PALETTE["teal"]),
        ("Prompt compression", PALETTE["orange_fill"], PALETTE["orange"]),
        ("Edge-cloud efficiency estimate", PALETTE["purple_fill"], PALETTE["purple"]),
    ]
    x0 = 0.42
    widths = [1.88, 1.42, 1.82, 1.30, 1.48, 1.90]
    for text, fill, accent in tags:
        w = widths.pop(0)
        add_ppt_tag(slide, x0, 6.74, w, text, fill, accent)
        x0 += w + 0.12

    add_ppt_round(slide, 10.45, 5.62, 2.38, 0.70, PALETTE["white"], PALETTE["border"], width=0.75)
    add_ppt_text(slide, 10.58, 5.68, 0.48, 0.15, "Legend", size=6.6, bold=True, color=PALETTE["gray"])
    add_ppt_line(slide, 11.02, 5.81, 11.44, 5.81, PALETTE["blue"], width=1.1)
    add_ppt_text(slide, 11.50, 5.73, 0.70, 0.15, "data", size=5.8, color=PALETTE["gray"])
    add_ppt_line(slide, 11.02, 6.06, 11.44, 6.06, PALETTE["orange"], width=1.1)
    add_ppt_text(slide, 11.50, 5.98, 0.88, 0.15, "privacy crossing", size=5.8, color=PALETTE["gray"])
    add_ppt_line(slide, 12.24, 5.81, 12.58, 5.81, PALETTE["teal"], width=1.0, dashed=True)
    add_ppt_text(slide, 12.62, 5.73, 0.22, 0.15, "audit", size=5.8, color=PALETTE["gray"])
    prs.save(path)


def save_fig2_pptx(path: Path):
    prs, slide = new_prs()
    add_ppt_text(slide, 0.35, 0.18, 12.6, 0.36,
                 "Reproducible Experimental and Evaluation Pipeline",
                 size=23, bold=True, color=PALETTE["blue"], align=PP_ALIGN.CENTER)

    add_ppt_container(slide, 0.35, 0.82, 2.22, 4.85, "Raw Public Datasets",
                      fill="#FAFBFC", accent=PALETTE["blue_mid"])
    datasets = [
        ("HDFS full", "block/session labels\nused in Stage 1", "DB", "db", PALETTE["blue_fill"], PALETTE["blue"]),
        ("BGL full", "windowed logs;\nrandom + chronological", "LOG", "doc", PALETTE["blue_fill"], PALETTE["blue"]),
        ("ToN-IoT placeholder", "unavailable / not used", "NA", "db", PALETTE["gray_fill"], PALETTE["gray_mid"]),
    ]
    for i, d in enumerate(datasets):
        add_ppt_card(slide, 0.58, 1.30 + i * 1.18, 1.74, 0.88, d[0], d[1], fill=d[4], accent=d[5],
                     icon_label=d[2], icon_shape=d[3], title_size=8.4, body_size=6.8)

    add_ppt_container(slide, 2.86, 0.82, 6.70, 2.38, "Stage 1 Full Benchmark",
                      fill=PALETTE["gray_fill"], accent=PALETTE["blue"])
    top_items = [
        ("Preprocess", "deduplicate\nnormalize", "PRE"),
        ("HDFS label\nalignment", "block/session", "H"),
        ("BGL window\nconstruction", "time windows", "B"),
        ("Parser v1 / v2", "stability check", "P"),
        ("Split protocols", "random / chrono", "S"),
        ("Feature extraction", "template + stats", "X"),
        ("Model matrix", "LR RF SVM IF", "M"),
        ("Metrics", "F1 recall FP FN", "F1"),
    ]
    for i, (title, body, lab) in enumerate(top_items):
        row = 0 if i < 4 else 1
        col = i if i < 4 else i - 4
        x = 3.12 + col * 1.55
        y = 1.23 + row * 0.86
        add_ppt_card(slide, x, y, 1.27, 0.62, title, body, fill=PALETTE["blue_fill"],
                     accent=PALETTE["blue"], icon_label=lab, icon_shape="circle",
                     title_size=7.2, body_size=5.8)
        if col > 0:
            add_ppt_line(slide, x - 0.18, y + 0.31, x, y + 0.31, PALETTE["blue"], width=1.0)
    add_ppt_line(slide, 4.40, 1.54, 4.66, 2.40, PALETTE["blue_mid"], dashed=True)

    add_ppt_container(slide, 2.86, 3.42, 6.70, 2.05, "RQ-driven Evaluation",
                      fill="#FAFBFC", accent=PALETTE["teal"])
    rq_items = [
        ("RQ1", "Temporal drift", "segment ratios\nnovelty + F1", "T", PALETTE["teal_fill"], PALETTE["teal"]),
        ("RQ2", "Error-case complexity", "easy / medium /\nhard windows", "ERR", PALETTE["orange_fill"], PALETTE["orange"]),
        ("RQ3", "Template novelty", "seen vs unseen\ntemplates", "TPL", PALETTE["purple_fill"], PALETTE["purple"]),
        ("RQ4", "Triage budget", "policy x budget\ncoverage", "$", PALETTE["blue_fill"], PALETTE["blue"]),
        ("RQ5", "Privacy-compression", "masking x prompt\nevidence trade-off", "SEC", PALETTE["teal_fill"], PALETTE["teal"]),
    ]
    for i, (rq, title, body, lab, fill, accent) in enumerate(rq_items):
        x = 3.12 + i * 1.25
        add_ppt_round(slide, x, 3.92, 1.08, 1.05, fill, accent, width=0.95)
        add_ppt_icon(slide, x + 0.08, 4.05, 0.26, lab, "circle", color=accent, fill=PALETTE["white"])
        add_ppt_text(slide, x + 0.38, 3.99, 0.62, 0.18, rq, size=8.2, bold=True, color=accent,
                     align=PP_ALIGN.CENTER)
        add_ppt_text(slide, x + 0.10, 4.25, 0.88, 0.20, title, size=6.9, bold=True, color=PALETTE["gray"],
                     align=PP_ALIGN.CENTER)
        add_ppt_text(slide, x + 0.10, 4.50, 0.88, 0.28, body, size=5.8, color=PALETTE["gray_mid"],
                     align=PP_ALIGN.CENTER)

    add_ppt_container(slide, 9.86, 0.82, 3.12, 4.85, "Stage 2 Triage Pipeline",
                      fill="#FAFBFC", accent=PALETTE["orange"])
    triage = [
        ("Suspicious window\nselection", "edge-scored subset", "SEL", PALETTE["orange_fill"], PALETTE["orange"]),
        ("Evidence\npackaging", "template + metadata", "PKG", PALETTE["blue_fill"], PALETTE["blue"]),
        ("Privacy\nmasking", "full redaction mode", "SEC", PALETTE["teal_fill"], PALETTE["teal"]),
        ("Compact prompt", "budgeted evidence", "TOK", PALETTE["orange_fill"], PALETTE["orange"]),
        ("Mock dry run", "engineering validation", "MCK", PALETTE["purple_fill"], PALETTE["purple"]),
        ("Real LLM pilot", "placeholder;\nunavailable", "LLM", PALETTE["gray_fill"], PALETTE["gray_mid"]),
    ]
    for i, (title, body, lab, fill, accent) in enumerate(triage):
        y = 1.22 + i * 0.68
        add_ppt_card(slide, 10.12, y, 2.35, 0.50, title, body, fill=fill, accent=accent,
                     icon_label=lab, icon_shape="circle", title_size=6.7, body_size=5.3)
        if i:
            add_ppt_line(slide, 11.30, y - 0.14, 11.30, y, PALETTE["orange"], width=0.95)

    add_ppt_line(slide, 2.32, 1.74, 3.12, 1.54, PALETTE["blue"], width=1.4)
    add_ppt_line(slide, 2.32, 2.92, 3.12, 2.40, PALETTE["blue"], width=1.4)
    add_ppt_line(slide, 6.46, 3.20, 6.46, 3.92, PALETTE["teal"], width=1.2)
    add_ppt_line(slide, 9.56, 4.45, 10.12, 1.47, PALETTE["orange"], width=1.5)
    add_ppt_line(slide, 9.56, 2.40, 10.12, 2.58, PALETTE["orange"], width=1.2)

    add_ppt_container(slide, 0.35, 5.92, 12.63, 1.12, "Artifacts and Open Release",
                      fill=PALETTE["gray_fill"], accent=PALETTE["gray_mid"])
    artifacts = [
        ("CSV / JSON\nmetrics", "CSV", PALETTE["blue_fill"], PALETTE["blue"]),
        ("LaTeX\ntables", "TBL", PALETTE["blue_fill"], PALETTE["blue"]),
        ("PDF / PNG\nfigures", "FIG", PALETTE["purple_fill"], PALETTE["purple"]),
        ("Audit logs", "LOG", PALETTE["gray_fill"], PALETTE["gray_mid"]),
        ("Release\ndocumentation", "DOC", PALETTE["teal_fill"], PALETTE["teal"]),
        ("GitHub-ready\ncode", "GH", PALETTE["orange_fill"], PALETTE["orange"]),
        ("Raw dataset links;\nnot re-hosted", "URL", PALETTE["gray_fill"], PALETTE["gray_mid"]),
    ]
    for i, (text, lab, fill, accent) in enumerate(artifacts):
        x = 0.74 + i * 1.70
        add_ppt_round(slide, x, 6.35, 1.28, 0.48, fill, accent, width=0.8)
        add_ppt_text(slide, x + 0.05, 6.43, 1.18, 0.20, text, size=5.9, bold=True,
                     color=PALETTE["gray"], align=PP_ALIGN.CENTER)
    add_ppt_line(slide, 11.10, 5.30, 9.18, 5.86, PALETTE["teal"], width=1.0, dashed=True)

    add_ppt_round(slide, 10.12, 6.05, 2.62, 0.25, PALETTE["white"], PALETTE["border"], width=0.65)
    add_ppt_line(slide, 10.28, 6.17, 10.64, 6.17, PALETTE["blue"], width=1.0)
    add_ppt_text(slide, 10.70, 6.10, 0.68, 0.12, "benchmark", size=5.2, color=PALETTE["gray"])
    add_ppt_line(slide, 11.54, 6.17, 11.90, 6.17, PALETTE["orange"], width=1.0)
    add_ppt_text(slide, 11.96, 6.10, 0.36, 0.12, "triage", size=5.2, color=PALETTE["gray"])
    prs.save(path)


def fig_setup():
    fig, ax = plt.subplots(figsize=(13.333, 7.5))
    ax.set_xlim(0, 13.333)
    ax.set_ylim(7.5, 0)
    ax.axis("off")
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")
    return fig, ax


def mpl_round(ax, x, y, w, h, fill, edge=PALETTE["border"], lw=0.9, radius=0.08, alpha=1.0):
    patch = FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0.012,rounding_size={radius}",
                           linewidth=lw, edgecolor=edge, facecolor=fill, alpha=alpha)
    ax.add_patch(patch)
    return patch


def mpl_text(ax, x, y, text, size=8, weight="normal", color=PALETTE["gray"], ha="left", va="top",
             style="normal", linespacing=1.08):
    ax.text(x, y, text, fontsize=size, fontweight=weight, color=color, ha=ha, va=va,
            family=FONT, style=style, linespacing=linespacing)


def mpl_icon(ax, x, y, size, label="", kind="circle", color=PALETTE["blue"], fill=PALETTE["white"]):
    if kind == "db":
        mpl_round(ax, x, y + size * 0.10, size, size * 0.62, fill, color, lw=0.8, radius=0.10)
        ax.add_patch(Circle((x + size / 2, y + size * 0.18), size * 0.38, edgecolor=color, facecolor=fill, lw=0.8))
    elif kind == "cloud":
        for dx, dy, r in [(0.26, 0.36, 0.22), (0.46, 0.25, 0.26), (0.70, 0.38, 0.20)]:
            ax.add_patch(Circle((x + dx * size, y + dy * size), r * size, edgecolor=color, facecolor=fill, lw=0.8))
        ax.plot([x + 0.17 * size, x + 0.85 * size], [y + 0.55 * size, y + 0.55 * size], color=color, lw=0.8)
    elif kind == "shield":
        ax.add_patch(Polygon([(x + 0.50 * size, y), (x + size, y + 0.25 * size),
                              (x + 0.82 * size, y + size), (x + 0.50 * size, y + 0.82 * size),
                              (x + 0.18 * size, y + size), (x, y + 0.25 * size)],
                             closed=True, edgecolor=color, facecolor=fill, lw=0.8))
    elif kind == "doc":
        ax.add_patch(Rectangle((x + 0.12 * size, y), 0.70 * size, 0.92 * size,
                               edgecolor=color, facecolor=fill, lw=0.8))
        ax.plot([x + 0.22 * size, x + 0.68 * size], [y + 0.32 * size, y + 0.32 * size], color=color, lw=0.7)
        ax.plot([x + 0.22 * size, x + 0.68 * size], [y + 0.52 * size, y + 0.52 * size], color=color, lw=0.7)
    elif kind == "gear":
        ax.add_patch(Circle((x + size / 2, y + size / 2), size * 0.42, edgecolor=color, facecolor=fill, lw=0.8))
        ax.add_patch(Circle((x + size / 2, y + size / 2), size * 0.16, edgecolor=color, facecolor="white", lw=0.7))
    elif kind == "cube":
        ax.add_patch(Polygon([(x + 0.18 * size, y + 0.24 * size), (x + 0.50 * size, y + 0.08 * size),
                              (x + 0.82 * size, y + 0.24 * size), (x + 0.50 * size, y + 0.42 * size)],
                             edgecolor=color, facecolor=fill, lw=0.8))
        ax.add_patch(Rectangle((x + 0.24 * size, y + 0.38 * size), 0.52 * size, 0.42 * size,
                               edgecolor=color, facecolor=fill, lw=0.8))
    else:
        ax.add_patch(Circle((x + size / 2, y + size / 2), size / 2, edgecolor=color, facecolor=fill, lw=0.8))
    if label:
        mpl_text(ax, x + size / 2, y + size * 0.52, label, size=5.3, weight="bold",
                 color=color, ha="center", va="center")


def mpl_card(ax, x, y, w, h, title, body="", fill=PALETTE["white"], accent=PALETTE["blue"],
             icon_label="", icon_shape="circle", title_size=7.8, body_size=6.1):
    mpl_round(ax, x, y, w, h, fill, PALETTE["border"], lw=0.72, radius=0.07)
    mpl_icon(ax, x + 0.08, y + 0.12, 0.25, icon_label, icon_shape, accent, PALETTE["white"])
    mpl_text(ax, x + 0.40, y + 0.10, title, size=title_size, weight="bold", color=PALETTE["gray"])
    if body:
        mpl_text(ax, x + 0.40, y + 0.36, body, size=body_size, color=PALETTE["gray_mid"])


def mpl_container(ax, x, y, w, h, title, fill=PALETTE["gray_fill"], accent=PALETTE["blue"]):
    mpl_round(ax, x, y, w, h, fill, PALETTE["border"], lw=0.9, radius=0.10)
    ax.add_patch(Rectangle((x + 0.06, y + 0.08), 0.09, h - 0.16, facecolor=accent, edgecolor=accent, lw=0))
    mpl_text(ax, x + 0.22, y + 0.11, title, size=11.3, weight="bold", color=PALETTE["blue"])


def mpl_arrow(ax, x1, y1, x2, y2, color=PALETTE["blue"], lw=1.15, dashed=False, arrow=True):
    style = "-|>" if arrow else "-"
    arr = FancyArrowPatch((x1, y1), (x2, y2), arrowstyle=style, mutation_scale=8.5,
                          color=color, linewidth=lw, linestyle="--" if dashed else "-",
                          shrinkA=0, shrinkB=0)
    ax.add_patch(arr)


def render_fig1(prefix: Path):
    fig, ax = fig_setup()
    mpl_text(ax, 6.666, 0.23, "Privacy-Aware Edge-Cloud Semantic Triage Framework",
             size=22, weight="bold", color=PALETTE["blue"], ha="center")
    mpl_container(ax, 0.35, 0.82, 2.55, 5.72, "Industrial / IIoT Log Sources", "#FAFBFC", PALETTE["blue_mid"])
    sources = [
        ("IIoT devices", "event streams", "DEV", "cube"),
        ("Sensors / gateways", "edge gateway logs", "GW", "gear"),
        ("HDFS sessions", "block/session labels", "DB", "db"),
        ("BGL windows", "chronological windows", "LOG", "doc"),
        ("Public benchmark logs", "LogHub / Zenodo", "PUB", "db"),
    ]
    for i, item in enumerate(sources):
        mpl_card(ax, 0.58, 1.28 + i * 0.92, 2.08, 0.68, item[0], item[1],
                 PALETTE["blue_fill"], PALETTE["blue"], item[2], item[3])
    mpl_container(ax, 3.18, 0.82, 5.10, 5.72, "Local Edge Environment", PALETTE["gray_fill"], PALETTE["blue"])
    mpl_card(ax, 3.48, 1.24, 1.86, 0.72, "Log parser /\ntemplate extractor",
             "template IDs, levels,\ncomponents", PALETTE["blue_fill"], PALETTE["blue"], "TPL", "doc")
    mpl_card(ax, 5.72, 1.24, 1.92, 0.72, "Feature\nconstruction",
             "count, rarity,\nsequence features", PALETTE["blue_fill"], PALETTE["blue"], "X", "cube")
    mpl_arrow(ax, 5.34, 1.60, 5.72, 1.60)
    mpl_round(ax, 3.52, 2.26, 2.95, 1.35, PALETTE["white"], PALETTE["blue"], lw=0.9)
    mpl_text(ax, 4.995, 2.38, "Lightweight detector bank", size=9.4, weight="bold",
             color=PALETTE["blue"], ha="center")
    for j, lab in enumerate(["LR", "RF", "SVM", "IF"]):
        mpl_round(ax, 3.78 + j * 0.62, 2.80, 0.42, 0.38, PALETTE["blue_fill"], PALETTE["blue_mid"], lw=0.7)
        mpl_text(ax, 3.99 + j * 0.62, 2.99, lab, size=7.4, weight="bold", color=PALETTE["gray"],
                 ha="center", va="center")
    mpl_text(ax, 4.95, 3.27, "score distribution + anomaly score", size=6.8, color=PALETTE["gray_mid"], ha="center")
    mpl_card(ax, 6.80, 2.22, 1.18, 1.50, "Score and\nuncertainty", "s_i, u_i\ncalibration",
             PALETTE["purple_fill"], PALETTE["purple"], "CI", "circle", 7.4, 6.2)
    mpl_card(ax, 4.00, 4.14, 1.86, 0.82, "Suspicious-window\nselector",
             "budgeted, high-signal\nedge filter", PALETTE["orange_fill"], PALETTE["orange"], "SEL", "circle", 7.4, 6.0)
    mpl_card(ax, 6.12, 4.14, 1.65, 0.82, "Split / parser\ndiagnostics",
             "random vs chrono\nparser v1 / v2", PALETTE["teal_fill"], PALETTE["teal"], "CHK", "gear", 7.2, 5.9)
    for a in [(4.46, 1.96, 4.74, 2.26), (5.94, 1.96, 5.74, 2.26), (6.47, 2.96, 6.80, 2.96)]:
        mpl_arrow(ax, *a)
    mpl_arrow(ax, 6.92, 3.72, 5.20, 4.14, PALETTE["blue_mid"], dashed=True)
    mpl_arrow(ax, 5.86, 4.55, 6.12, 4.55, PALETTE["teal"], dashed=True)
    mpl_arrow(ax, 2.66, 3.18, 3.48, 1.60)
    mpl_arrow(ax, 2.66, 4.00, 3.48, 2.98)
    ax.plot([8.48, 8.48], [0.92, 6.34], color=PALETTE["gray_mid"], lw=1.0, ls="--")
    mpl_icon(ax, 8.34, 2.58, 0.32, "", "shield", PALETTE["teal"], PALETTE["teal_fill"])
    mpl_round(ax, 7.50, 5.48, 1.18, 0.48, PALETTE["white"], PALETTE["teal"], lw=0.65)
    mpl_text(ax, 8.09, 5.60, "Privacy boundary\nmasked evidence only", size=5.4, weight="bold",
             color=PALETTE["teal"], ha="center")
    mpl_container(ax, 8.78, 0.82, 4.20, 5.72, "Cloud / Operator Triage Environment", "#FAFBFC", PALETTE["orange"])
    cloud_items = [
        ("Privacy masking", "identifier, IP, path,\nhost redaction", "LOCK", "shield", PALETTE["teal_fill"], PALETTE["teal"]),
        ("Evidence package", "template snippets\n+ metadata", "PKG", "doc", PALETTE["blue_fill"], PALETTE["blue"]),
        ("Compact prompt builder", "compressed schema\n+ selected evidence", "TOK", "circle", PALETTE["orange_fill"], PALETTE["orange"]),
        ("LLM triage channel", "real LLM pilot unavailable;\nmock dry run only", "LLM", "cloud", PALETTE["orange_fill"], PALETTE["orange"]),
        ("Diagnostic JSON", "structured triage\noutput", "{}", "doc", PALETTE["purple_fill"], PALETTE["purple"]),
        ("Operator review packet", "alert, rationale,\nchecklist", "OP", "circle", PALETTE["teal_fill"], PALETTE["teal"]),
    ]
    positions = [(9.05, 1.18), (10.94, 1.18), (9.05, 2.30), (10.94, 2.30), (9.05, 3.52), (10.94, 3.52)]
    for (title, body, lab, icon, fill, accent), (x, y) in zip(cloud_items, positions):
        mpl_card(ax, x, y, 1.60, 0.88, title, body, fill, accent, lab, icon, 6.9, 5.45)
    for a, col in [((10.65, 1.62, 10.94, 1.62), PALETTE["blue"]), ((9.84, 2.06, 9.84, 2.30), PALETTE["blue"]),
                   ((10.65, 2.74, 10.94, 2.74), PALETTE["orange"]), ((9.84, 3.18, 9.84, 3.52), PALETTE["blue"]),
                   ((10.65, 3.96, 10.94, 3.96), PALETTE["teal"])]:
        mpl_arrow(ax, *a, color=col)
    mpl_arrow(ax, 5.86, 4.55, 9.05, 1.62, PALETTE["orange"], lw=1.45)
    mpl_arrow(ax, 11.74, 4.40, 6.96, 5.18, PALETTE["teal"], lw=1.0, dashed=True)
    tags = [
        ("Full HDFS/BGL benchmark", PALETTE["blue_fill"], PALETTE["blue"]),
        ("Temporal robustness", PALETTE["teal_fill"], PALETTE["teal"]),
        ("Parser instability analysis", PALETTE["teal_fill"], PALETTE["teal"]),
        ("Privacy masking", PALETTE["teal_fill"], PALETTE["teal"]),
        ("Prompt compression", PALETTE["orange_fill"], PALETTE["orange"]),
        ("Edge-cloud efficiency estimate", PALETTE["purple_fill"], PALETTE["purple"]),
    ]
    x0 = 0.42
    for (text, fill, accent), w in zip(tags, [1.88, 1.42, 1.82, 1.30, 1.48, 1.90]):
        mpl_round(ax, x0, 6.74, w, 0.35, fill, accent, lw=0.65)
        mpl_text(ax, x0 + w / 2, 6.92, text, size=6.2, weight="bold", color=PALETTE["gray"], ha="center", va="center")
        x0 += w + 0.12
    mpl_round(ax, 10.45, 5.62, 2.38, 0.70, PALETTE["white"], PALETTE["border"], lw=0.65)
    mpl_text(ax, 10.58, 5.69, "Legend", size=6.2, weight="bold")
    mpl_arrow(ax, 11.02, 5.81, 11.44, 5.81, PALETTE["blue"], lw=0.95)
    mpl_text(ax, 11.50, 5.79, "data", size=5.3)
    mpl_arrow(ax, 11.02, 6.06, 11.44, 6.06, PALETTE["orange"], lw=0.95)
    mpl_text(ax, 11.50, 6.04, "privacy crossing", size=5.3)
    mpl_arrow(ax, 12.24, 5.81, 12.58, 5.81, PALETTE["teal"], lw=0.9, dashed=True)
    mpl_text(ax, 12.62, 5.79, "audit", size=5.3)
    fig.savefig(prefix.with_suffix(".pdf"), bbox_inches="tight", pad_inches=0.02)
    fig.savefig(prefix.with_suffix(".svg"), bbox_inches="tight", pad_inches=0.02)
    fig.savefig(prefix.with_suffix(".png"), dpi=360, bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


def render_fig2(prefix: Path):
    fig, ax = fig_setup()
    mpl_text(ax, 6.666, 0.23, "Reproducible Experimental and Evaluation Pipeline",
             size=22, weight="bold", color=PALETTE["blue"], ha="center")
    mpl_container(ax, 0.35, 0.82, 2.22, 4.85, "Raw Public Datasets", "#FAFBFC", PALETTE["blue_mid"])
    for i, d in enumerate([
        ("HDFS full", "block/session labels\nused in Stage 1", "DB", "db", PALETTE["blue_fill"], PALETTE["blue"]),
        ("BGL full", "windowed logs;\nrandom + chronological", "LOG", "doc", PALETTE["blue_fill"], PALETTE["blue"]),
        ("ToN-IoT placeholder", "unavailable / not used", "NA", "db", PALETTE["gray_fill"], PALETTE["gray_mid"]),
    ]):
        mpl_card(ax, 0.58, 1.30 + i * 1.18, 1.74, 0.88, d[0], d[1], d[4], d[5], d[2], d[3], 7.6, 5.8)
    mpl_container(ax, 2.86, 0.82, 6.70, 2.38, "Stage 1 Full Benchmark", PALETTE["gray_fill"], PALETTE["blue"])
    top_items = [
        ("Preprocess", "deduplicate\nnormalize", "PRE"),
        ("HDFS label\nalignment", "block/session", "H"),
        ("BGL window\nconstruction", "time windows", "B"),
        ("Parser v1 / v2", "stability check", "P"),
        ("Split protocols", "random / chrono", "S"),
        ("Feature extraction", "template + stats", "X"),
        ("Model matrix", "LR RF SVM IF", "M"),
        ("Metrics", "F1 recall FP FN", "F1"),
    ]
    for i, (title, body, lab) in enumerate(top_items):
        row = 0 if i < 4 else 1
        col = i if i < 4 else i - 4
        x, y = 3.12 + col * 1.55, 1.23 + row * 0.86
        mpl_card(ax, x, y, 1.27, 0.62, title, body, PALETTE["blue_fill"], PALETTE["blue"], lab, "circle", 6.5, 5.0)
        if col > 0:
            mpl_arrow(ax, x - 0.18, y + 0.31, x, y + 0.31, PALETTE["blue"], lw=0.9)
    mpl_arrow(ax, 4.40, 1.54, 4.66, 2.40, PALETTE["blue_mid"], dashed=True)
    mpl_container(ax, 2.86, 3.42, 6.70, 2.05, "RQ-driven Evaluation", "#FAFBFC", PALETTE["teal"])
    rq_items = [
        ("RQ1", "Temporal drift", "segment ratios\nnovelty + F1", "T", PALETTE["teal_fill"], PALETTE["teal"]),
        ("RQ2", "Error-case complexity", "easy / medium /\nhard windows", "ERR", PALETTE["orange_fill"], PALETTE["orange"]),
        ("RQ3", "Template novelty", "seen vs unseen\ntemplates", "TPL", PALETTE["purple_fill"], PALETTE["purple"]),
        ("RQ4", "Triage budget", "policy x budget\ncoverage", "$", PALETTE["blue_fill"], PALETTE["blue"]),
        ("RQ5", "Privacy-compression", "masking x prompt\nevidence trade-off", "SEC", PALETTE["teal_fill"], PALETTE["teal"]),
    ]
    for i, (rq, title, body, lab, fill, accent) in enumerate(rq_items):
        x = 3.12 + i * 1.25
        mpl_round(ax, x, 3.92, 1.08, 1.05, fill, accent, lw=0.8)
        mpl_icon(ax, x + 0.08, 4.05, 0.26, lab, "circle", accent, PALETTE["white"])
        mpl_text(ax, x + 0.70, 4.06, rq, size=7.3, weight="bold", color=accent, ha="center")
        mpl_text(ax, x + 0.54, 4.27, title, size=6.1, weight="bold", color=PALETTE["gray"], ha="center")
        mpl_text(ax, x + 0.54, 4.52, body, size=5.1, color=PALETTE["gray_mid"], ha="center")
    mpl_container(ax, 9.86, 0.82, 3.12, 4.85, "Stage 2 Triage Pipeline", "#FAFBFC", PALETTE["orange"])
    for i, (title, body, lab, fill, accent) in enumerate([
        ("Suspicious window\nselection", "edge-scored subset", "SEL", PALETTE["orange_fill"], PALETTE["orange"]),
        ("Evidence\npackaging", "template + metadata", "PKG", PALETTE["blue_fill"], PALETTE["blue"]),
        ("Privacy\nmasking", "full redaction mode", "SEC", PALETTE["teal_fill"], PALETTE["teal"]),
        ("Compact prompt", "budgeted evidence", "TOK", PALETTE["orange_fill"], PALETTE["orange"]),
        ("Mock dry run", "engineering validation", "MCK", PALETTE["purple_fill"], PALETTE["purple"]),
        ("Real LLM pilot", "placeholder;\nunavailable", "LLM", PALETTE["gray_fill"], PALETTE["gray_mid"]),
    ]):
        y = 1.22 + i * 0.68
        mpl_card(ax, 10.12, y, 2.35, 0.50, title, body, fill, accent, lab, "circle", 6.0, 4.8)
        if i:
            mpl_arrow(ax, 11.30, y - 0.14, 11.30, y, PALETTE["orange"], lw=0.85)
    mpl_arrow(ax, 2.32, 1.74, 3.12, 1.54, PALETTE["blue"], lw=1.25)
    mpl_arrow(ax, 2.32, 2.92, 3.12, 2.40, PALETTE["blue"], lw=1.25)
    mpl_arrow(ax, 6.46, 3.20, 6.46, 3.92, PALETTE["teal"], lw=1.1)
    mpl_arrow(ax, 9.56, 4.45, 10.12, 1.47, PALETTE["orange"], lw=1.35)
    mpl_arrow(ax, 9.56, 2.40, 10.12, 2.58, PALETTE["orange"], lw=1.05)
    mpl_container(ax, 0.35, 5.92, 12.63, 1.12, "Artifacts and Open Release", PALETTE["gray_fill"], PALETTE["gray_mid"])
    for i, (text, lab, fill, accent) in enumerate([
        ("CSV / JSON\nmetrics", "CSV", PALETTE["blue_fill"], PALETTE["blue"]),
        ("LaTeX\ntables", "TBL", PALETTE["blue_fill"], PALETTE["blue"]),
        ("PDF / PNG\nfigures", "FIG", PALETTE["purple_fill"], PALETTE["purple"]),
        ("Audit logs", "LOG", PALETTE["gray_fill"], PALETTE["gray_mid"]),
        ("Release\ndocumentation", "DOC", PALETTE["teal_fill"], PALETTE["teal"]),
        ("GitHub-ready\ncode", "GH", PALETTE["orange_fill"], PALETTE["orange"]),
        ("Raw dataset links;\nnot re-hosted", "URL", PALETTE["gray_fill"], PALETTE["gray_mid"]),
    ]):
        x = 0.74 + i * 1.70
        mpl_round(ax, x, 6.35, 1.28, 0.48, fill, accent, lw=0.7)
        mpl_text(ax, x + 0.64, 6.58, text, size=5.4, weight="bold", color=PALETTE["gray"],
                 ha="center", va="center")
    mpl_arrow(ax, 11.10, 5.30, 9.18, 5.86, PALETTE["teal"], lw=0.9, dashed=True)
    mpl_round(ax, 10.12, 6.05, 2.62, 0.25, PALETTE["white"], PALETTE["border"], lw=0.58)
    mpl_arrow(ax, 10.28, 6.17, 10.64, 6.17, PALETTE["blue"], lw=0.9)
    mpl_text(ax, 10.70, 6.15, "benchmark", size=4.8)
    mpl_arrow(ax, 11.54, 6.17, 11.90, 6.17, PALETTE["orange"], lw=0.9)
    mpl_text(ax, 11.96, 6.15, "triage", size=4.8)
    fig.savefig(prefix.with_suffix(".pdf"), bbox_inches="tight", pad_inches=0.02)
    fig.savefig(prefix.with_suffix(".svg"), bbox_inches="tight", pad_inches=0.02)
    fig.savefig(prefix.with_suffix(".png"), dpi=360, bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


def main():
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig1 = FIG_DIR / "fig1_framework"
    fig2 = FIG_DIR / "fig2_experimental_pipeline"
    save_fig1_pptx(fig1.with_suffix(".pptx"))
    save_fig2_pptx(fig2.with_suffix(".pptx"))
    render_fig1(fig1)
    render_fig2(fig2)
    # Compatibility copies for readers who browse the figures folder manually.
    for stem, alias in [("fig1_framework", "Fig1-Framework"), ("fig2_experimental_pipeline", "Fig2-ExperimentalPipeline")]:
        for ext in [".pptx", ".pdf", ".png", ".svg"]:
            src = FIG_DIR / f"{stem}{ext}"
            if src.exists():
                shutil.copyfile(src, FIG_DIR / f"{alias}{ext}")
    print(f"Generated {fig1.with_suffix('.pptx')}")
    print(f"Generated {fig1.with_suffix('.pdf')}")
    print(f"Generated {fig1.with_suffix('.png')}")
    print(f"Generated {fig2.with_suffix('.pptx')}")
    print(f"Generated {fig2.with_suffix('.pdf')}")
    print(f"Generated {fig2.with_suffix('.png')}")


if __name__ == "__main__":
    main()
