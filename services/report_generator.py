"""
Builds a downloadable PDF performance report for one mock test using ReportLab.
"""

import io
import os
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

NAVY = colors.HexColor("#1E2A44")
INDIGO = colors.HexColor("#4F46E5")
LIGHT = colors.HexColor("#F3F4F8")
GREEN = colors.HexColor("#15803D")
RED = colors.HexColor("#B91C1C")


def _register_font():
    """Use DejaVu Sans if available so the ₹ symbol prints correctly; otherwise fall back to Helvetica."""
    candidates = ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                  "C:/Windows/Fonts/arial.ttf", "/Library/Fonts/Arial Unicode.ttf",
                  "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"]
    for path in candidates:
        if os.path.exists(path):
            try:
                pdfmetrics.registerFont(TTFont("ReportFont", path))
                return "ReportFont"
            except Exception:
                continue
    return "Helvetica"


def _clean(text, font):
    text = escape(str(text or ""))
    if font == "Helvetica":
        text = text.replace("₹", "Rs. ")   # Helvetica cannot draw the rupee sign
    return text.replace("\n", "<br/>")


def _fmt_time(seconds):
    seconds = int(seconds or 0)
    return f"{seconds // 60} min {seconds % 60:02d} sec"


def build_test_report(student, result):
    """student: dict with full_name, email, course. result: dict from exam_engine.get_result()."""
    font = _register_font()
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=16 * mm, bottomMargin=16 * mm,
                            title=f"PrepPilot report - {result['test']['title']}")
    base = getSampleStyleSheet()
    styles = {
        "title": ParagraphStyle("t", parent=base["Title"], fontName=font, textColor=NAVY, fontSize=18, alignment=0),
        "h2": ParagraphStyle("h2", parent=base["Heading2"], fontName=font, textColor=INDIGO, fontSize=13,
                             spaceBefore=10),
        "body": ParagraphStyle("b", parent=base["BodyText"], fontName=font, fontSize=10, leading=14,
                               textColor=NAVY),
        "small": ParagraphStyle("s", parent=base["BodyText"], fontName=font, fontSize=9, leading=12,
                                textColor=colors.HexColor("#475569")),
    }
    test = result["test"]
    story = [
        Paragraph("PrepPilot - Mock Test Performance Report", styles["title"]),
        Paragraph(_clean(f"{student['full_name']} · {student.get('course') or ''} · {student['email']}", font),
                  styles["small"]),
        Spacer(1, 6),
        Paragraph("<b>" + _clean(test["title"], font) + "</b>", styles["body"]),
        Paragraph(_clean(f"Submitted: {test['submitted_at']}"
                         f"{' (auto-submitted when time expired)' if test['auto_submitted'] else ''}", font),
                  styles["small"]),
        Spacer(1, 8),
    ]

    summary = [
        ["Marks obtained", f"{test['marks_obtained']:g} / {test['total_marks']:g}", "Percentage", f"{test['percentage']:.1f}%"],
        ["Accuracy", f"{test['accuracy']:.1f}%", "Time taken", _fmt_time(test["time_taken_sec"])],
        ["Correct", str(test["correct_count"]), "Incorrect", str(test["incorrect_count"])],
        ["Unattempted", str(test["unattempted_count"]), "Negative marking",
         f"Yes (-{test['negative_fraction']:g} x marks)" if test["negative_marking"] else "No"],
    ]
    table = Table(summary, colWidths=[38 * mm, 45 * mm, 38 * mm, 45 * mm])
    table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), font), ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT), ("TEXTCOLOR", (0, 0), (-1, -1), NAVY),
        ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#475569")),
        ("TEXTCOLOR", (2, 0), (2, -1), colors.HexColor("#475569")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.white), ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    story += [table, Paragraph("Chapter-wise performance", styles["h2"])]

    chapter_data = [["Subject", "Chapter", "Qs", "Correct", "Accuracy", "Marks"]]
    for ch in result["chapters"]:
        chapter_data.append([Paragraph(_clean(ch["subject"], font), styles["small"]),
                             Paragraph(_clean(ch["chapter"], font), styles["small"]),
                             ch["questions"], ch["correct"], f"{ch['accuracy']:.0f}%",
                             f"{ch['marks_obtained']:g}/{ch['total_marks']:g}"])
    ch_table = Table(chapter_data, colWidths=[38 * mm, 58 * mm, 12 * mm, 18 * mm, 20 * mm, 22 * mm], repeatRows=1)
    ch_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), font), ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("PADDING", (0, 0), (-1, -1), 4),
    ]))
    story += [ch_table, Paragraph("Answer review", styles["h2"])]

    for a in result["answers"]:
        if a["is_correct"] == 1:
            status, colour = "Correct", GREEN
        elif a["is_correct"] == 0:
            status, colour = "Incorrect", RED
        else:
            status, colour = "Not attempted", colors.HexColor("#B45309")
        selected = a["selected_option"] or "-"
        lines = [
            f"<b>Q{a['q_order']}.</b> {_clean(a['question_text'], font)}",
            f"A. {_clean(a['option_a'], font)}<br/>B. {_clean(a['option_b'], font)}<br/>"
            f"C. {_clean(a['option_c'], font)}<br/>D. {_clean(a['option_d'], font)}",
            f"Your answer: <b>{selected}</b> &nbsp; Correct answer: <b>{a['correct_option']}</b> &nbsp; "
            f"<font color='{colour.hexval()}'>{status}</font> &nbsp; Marks: {a['marks_awarded']:g}",
            f"<i>{_clean(a['explanation'], font)}</i>",
        ]
        for line in lines:
            story.append(Paragraph(line, styles["body"]))
        story.append(Spacer(1, 6))

    story.append(Spacer(1, 8))
    story.append(Paragraph("Generated by PrepPilot. Sample questions are practice material only.", styles["small"]))
    doc.build(story)
    return buffer.getvalue()
