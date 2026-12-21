import io
from datetime import datetime
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

SKIPPED_ANSWER = "(skipped)"


def split_session_responses(questions, answers, scores):
    answered = []
    skipped_count = 0
    for index, (question, answer, score) in enumerate(
        zip(questions, answers, scores), 1
    ):
        if answer == SKIPPED_ANSWER:
            skipped_count += 1
        else:
            answered.append((index, question, answer, score))
    return answered, skipped_count


def escape_report_text(text: str) -> str:
    normalized_text = text.replace("\u2010", "-").replace("\u2011", "-").replace("\u2012", "-")
    return escape(normalized_text)


def score_bar(score):
    filled = int(score)
    return "#" * filled + "-" * (10 - filled)


def generate_report(session_data: dict) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        rightMargin=20 * mm, leftMargin=20 * mm,
        topMargin=20 * mm, bottomMargin=20 * mm
    )
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle("Title", parent=styles["Title"],
        fontSize=22, textColor=colors.HexColor("#1a1a2e"), spaceAfter=4)
    subtitle_style = ParagraphStyle("Subtitle", parent=styles["Normal"],
        fontSize=11, textColor=colors.HexColor("#4a4a8a"), spaceAfter=12)
    heading_style = ParagraphStyle("Heading", parent=styles["Heading2"],
        fontSize=13, textColor=colors.HexColor("#2d2d72"), spaceBefore=14, spaceAfter=6)
    body_style = ParagraphStyle("Body", parent=styles["Normal"],
        fontSize=10, leading=15, textColor=colors.HexColor("#333333"))
    tip_style = ParagraphStyle("Tip", parent=styles["Normal"],
        fontSize=9, leading=13, textColor=colors.HexColor("#555555"), leftIndent=10)

    elements = []
    role = session_data.get("role", "Software Engineer")
    candidate = session_data.get("candidate_name", "Candidate")
    date_str = datetime.now().strftime("%B %d, %Y")
    scores_list = session_data.get("scores", [])
    questions = session_data.get("questions", [])
    answers = session_data.get("answers", [])
    answered_responses, skipped_count = split_session_responses(
        questions, answers, scores_list
    )
    answered_scores = [response[3] for response in answered_responses]

    elements.append(Paragraph("AI Interview Coach", title_style))
    elements.append(Paragraph(
        f"Performance Report — {escape_report_text(role)} | {date_str}", subtitle_style
    ))
    elements.append(Paragraph(f"Candidate: <b>{escape_report_text(candidate)}</b>", body_style))
    elements.append(Paragraph(
        f"Questions answered: {len(answered_responses)} | Skipped: {skipped_count}",
        body_style,
    ))
    elements.append(HRFlowable(
        width="100%", thickness=2, color=colors.HexColor("#2d2d72"), spaceAfter=12
    ))

    score_dimensions = {
        "Relevance": "relevance",
        "Clarity": "clarity",
        "Technical Accuracy": "technical_accuracy",
        "Confidence": "confidence",
        "Overall": "overall",
    }
    avg_scores = {
        label: round(sum(s.get(key, 0) for s in answered_scores) / len(answered_scores), 1)
        for label, key in score_dimensions.items()
    } if answered_scores else {}

    elements.append(Paragraph("Overall Performance", heading_style))

    summary_data = [["Dimension", "Score", "Visual"]]
    if answered_scores:
        for dim, val in avg_scores.items():
            summary_data.append([dim, f"{val}/10", score_bar(val)])
    else:
        for dim in score_dimensions:
            summary_data.append([dim, "N/A", "No answers scored"])

    table = Table(summary_data, colWidths=[55 * mm, 25 * mm, 80 * mm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2d2d72")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, 0), 10),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#f0f0f8"), colors.white]),
        ("FONTSIZE", (0, 1), (-1, -1), 9),
        ("FONTNAME", (2, 1), (2, -1), "Courier"),
        ("TEXTCOLOR", (2, 1), (2, -1), colors.HexColor("#2d2d72")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 10))

    elements.append(Paragraph("Question-by-Question Breakdown", heading_style))
    for i, (question, answer, scores) in enumerate(zip(questions, answers, scores_list), 1):
        block = []
        block.append(Paragraph(
            f"<b>Q{i}:</b> {escape_report_text(question)}", body_style
        ))
        block.append(Spacer(1, 3))
        if answer == SKIPPED_ANSWER:
            block.append(Paragraph(
                "<i>Status:</i> Skipped (not included in scores).", tip_style
            ))
        else:
            answer_text = answer if len(answer) <= 300 else answer[:300] + "..."
            answer_text = escape_report_text(answer_text)
            block.append(Paragraph(f"<i>Answer:</i> {answer_text}", tip_style))
            block.append(Spacer(1, 4))

            scores_row = [
                ["Relevance", "Clarity", "Tech Accuracy", "Confidence", "Overall"],
                [f"{scores.get('relevance',0)}/10", f"{scores.get('clarity',0)}/10",
                 f"{scores.get('technical_accuracy',0)}/10", f"{scores.get('confidence',0)}/10",
                 f"{scores.get('overall',0)}/10"],
            ]
            mini_table = Table(scores_row, colWidths=[32 * mm] * 5)
            mini_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8e8f4")),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#bbbbcc")),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]))
            block.append(mini_table)
            block.append(Spacer(1, 4))
            block.append(Paragraph(
                f"<b>Feedback:</b> {escape_report_text(scores.get('feedback', ''))}",
                body_style,
            ))
            block.append(Spacer(1, 3))

            tips = scores.get("improvement_tips", [])
            if tips:
                block.append(Paragraph("<b>Improvement Tips:</b>", body_style))
                for tip in tips:
                    block.append(Paragraph(f"• {escape_report_text(tip)}", tip_style))

        block.append(HRFlowable(
            width="100%", thickness=0.5, color=colors.HexColor("#dddddd"),
            spaceAfter=8, spaceBefore=8
        ))
        elements.append(KeepTogether(block))

    overall = avg_scores.get("Overall")
    if overall is None:
        verdict = "No answers were scored, so a performance verdict is unavailable."
        verdict_color = "#555555"
    elif overall >= 7.5:
        verdict = "Strong Candidate — You demonstrated solid knowledge. Focus on depth in weak areas."
        verdict_color = "#1a7a1a"
    elif overall >= 5:
        verdict = "Promising — Good foundation with room to grow. Review flagged topics before your next interview."
        verdict_color = "#8a6a00"
    else:
        verdict = "Needs Work — Revisit the fundamentals and practice structured answers using the STAR method."
        verdict_color = "#8a1a1a"

    verdict_style = ParagraphStyle("Verdict", parent=styles["Normal"],
        fontSize=11, textColor=colors.HexColor(verdict_color), leading=16)
    elements.append(Paragraph("Final Verdict", heading_style))
    elements.append(Paragraph(verdict, verdict_style))
    elements.append(Spacer(1, 6))
    elements.append(Paragraph(
        "Generated by Ayush Singh Tomar • Practice makes you perfect.",
        ParagraphStyle("Footer", parent=styles["Normal"], fontSize=8,
                       textColor=colors.grey, alignment=TA_CENTER)
    ))

    doc.build(elements)
    return buffer.getvalue()
