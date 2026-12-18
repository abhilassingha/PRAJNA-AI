"""Aggregate-only PDF. No preview rows, source filenames or pseudonym keys."""

import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (
    LongTable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    TableStyle,
)

NAVY = "#101827"
GOLD = "#C8A96B"


def percent(x):
    if x is None:
        return "N/A"
    if 0 < x < 0.0001:
        return "<0.01%"
    if 0.9999 < x < 1:
        return ">99.99%"
    return f"{x:.2%}"


def tv_label(x):
    if x is None:
        return "N/A"
    if 0 < x < 0.0001:
        return "<0.0001"
    if 0.9999 < x < 1:
        return ">0.9999"
    return f"{x:.4f}"


def pdf(profile, result, size):
    stream = io.BytesIO()
    doc = SimpleDocTemplate(
        stream,
        pagesize=A4,
        topMargin=86,
        bottomMargin=54,
        leftMargin=42,
        rightMargin=42,
        title="PRAJÑA AI | Privacy assessment",
        author="PRAJÑA AI",
    )
    story = []

    def frame(canvas, document):
        canvas.saveState()
        canvas.setFillColor(colors.HexColor(NAVY))
        canvas.rect(0, 776, 596, 66, fill=1, stroke=0)
        canvas.setFillColor(colors.HexColor(GOLD))
        canvas.setFont("Times-Bold", 18)
        canvas.drawString(48, 801, "PRAJÑA AI")
        canvas.setFont("Helvetica", 10)
        canvas.drawRightString(547, 802, "PRIVACY    /    ASSESSMENT REPORT")
        canvas.setFillColor(colors.HexColor("#53637A"))
        canvas.drawString(48, 30, "RESEARCH PROTOTYPE    /    Synthetic data only")
        canvas.drawRightString(547, 30, f"Page {document.page}")
        canvas.restoreState()

    def para(text, header=False):
        # Built-in PDF fonts use WinAnsi. Encode unsupported header characters explicitly.
        safe = str(text).encode("cp1252", "backslashreplace").decode("cp1252")
        return Paragraph(
            escape(safe),
            ParagraphStyle(
                "cell",
                fontName="Helvetica-Bold" if header else "Helvetica",
                fontSize=9,
                leading=12,
                textColor=colors.white if header else colors.HexColor(NAVY),
            ),
        )

    def heading(text):
        story.append(
            Paragraph(
                text,
                ParagraphStyle(
                    "heading",
                    fontName="Helvetica-Bold",
                    fontSize=14,
                    textColor=colors.HexColor(NAVY),
                    leading=18,
                    spaceBefore=12,
                    spaceAfter=8,
                    keepWithNext=True,
                ),
            )
        )

    def grid(headers, rows, widths):
        data = [[para(x, True) for x in headers]] + [
            [para(x) for x in row] for row in rows
        ]
        t = LongTable(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1D2B40")),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.HexColor("#EFF3F7"), colors.white],
                    ),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.extend([t, Spacer(1, 6)])

    plan = result["plan"]
    heading("Dataset summary")
    story.append(
        para(
            f"Processed {result['created']} UTC  |  {size:,} bytes  |  {profile['rows']:,} records  |  {len(profile['columns'])} columns"
        )
    )
    story.append(
        para(
            f"{profile['missing']} missing cells  /  {profile['duplicates']} duplicate rows  /  {result['removed']} records suppressed  /  {result['remaining']} retained"
        )
    )
    heading("Privacy assessment")
    story.append(
        para(
            f"Target k = {plan['k']}   /   Small group suppression: {'on' if plan['suppress'] else 'off'}   /   Stable tokens: {'on' if plan['pseudonym'] else 'off'}"
        )
    )
    rows = []
    attrs = []
    for stage in ("before", "after"):
        m = result[stage]
        rows.append(
            [
                stage.title(),
                m["minimum"],
                m["groups"],
                m["small"],
                m["below"],
                percent(m["coverage"]),
            ]
            if m
            else [stage.title()] + ["N/A"] * 5
        )
        if m:
            for a in m["attributes"]:
                attrs.append(
                    [
                        stage.title(),
                        a["name"],
                        a["l"] if a["l"] is not None else "N/A",
                        tv_label(a["t"]),
                    ]
                )
    grid(
        ["Stage", "Min k", "Groups", "Small groups", "Rows below k", "Meeting k"],
        rows,
        [66, 56, 68, 99, 109, 100],
    )
    if attrs:
        grid(
            ["Stage", "Sensitive field", "Min distinct l", "Max t"],
            attrs,
            [66, 236, 102, 94],
        )
    story.append(
        para(
            "Minimum k counts matching rows on selected quasi-identifiers, including blanks. It cannot establish how many different people they represent or prevent attribute disclosure. Distinct l counts observed values per group, ignoring frequency and similarity. Categorical t measures the largest total variation distance from the same stage's overall distribution, including blanks. It ignores category order and joint risks. Neither score is a disclosure probability. N/A indicates no applicable data or grouping."
        )
    )
    heading("Warnings and limitations")
    for warning in result["warnings"]:
        story.extend([para("- " + warning), Spacer(1, 4)])
    heading("Column classifications and transformations")
    rows = []
    for col, r, count in zip(
        profile["columns"], plan["rules"], result["masked"], strict=True
    ):
        method = r["method"]
        if method in ("Age band", "Interval", "Prefix"):
            method += f" ({r['width']})"
        rows.append(
            [
                col["name"],
                col["type"],
                r["role"],
                method,
                r["rare"] if method != "Remove" else "-",
                count,
            ]
        )
    grid(
        ["Column", "Type", "Role", "Method", "Rare <", "Masked"],
        rows,
        [138, 75, 75, 102, 52, 56],
    )
    story.append(
        para(
            "Age bands use completed years on the processing date. Numeric intervals are lower-inclusive. Rare values are counted after generalisation and masked before group suppression."
        )
    )
    u = result["utility"]
    heading("Utility analysis")
    grid(
        [
            "Rows retained",
            "Rows lost",
            "Columns retained",
            "Missing before / after",
            "Cell loss",
        ],
        [
            [
                percent(u["retention"]),
                percent(u["suppression"]),
                percent(u["columns"]),
                percent(u["beforeMissing"]) + " / " + percent(u["afterMissing"]),
                percent(u["loss"]),
            ]
        ],
        [94, 73, 105, 144, 82],
    )

    def describe(s):
        return (
            f"{s['mean']:.4g} / {s['sd']:.4g}"
            if "mean" in s
            else f"{s['distinct']} distinct"
        )

    grid(
        ["Field", "Original", "Released", "TV distance"],
        [
            [
                x["name"],
                describe(x["before"]),
                describe(x["after"]),
                tv_label(x["shift"]),
            ]
            for x in u["fields"]
        ],
        [155, 125, 125, 93],
    )
    story.append(
        para(
            "Numeric summaries show mean / population SD. TV compares categorical labels, including blanks. New group labels can produce complete separation. Cell loss counts changed or removed input cells once. Added tokens are excluded."
        )
    )
    doc.build(story, onFirstPage=frame, onLaterPages=frame)
    return stream.getvalue()
