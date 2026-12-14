import csv
import io

from django.http import HttpResponse
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .analytics import build_survey_analytics


def _collect_response_rows(survey):
    """Return (headers, rows) for tabular CSV/Excel export."""
    questions = list(survey.questions.order_by('order', 'id'))
    headers = ['Response ID', 'Submitted At', 'Respondent', 'Email', 'Duration (s)'] + [
        q.question_text for q in questions
    ]
    rows = []
    responses = survey.responses.filter(completed=True).prefetch_related('answers__choice', 'user')

    for resp in responses:
        answer_map = {}
        for ans in resp.answers.all():
            answer_map.setdefault(ans.question_id, []).append(ans.display_value)

        respondent_name = 'Anonymous' if survey.is_anonymous or not resp.user else resp.user.username
        row = [
            resp.id,
            resp.completed_at.strftime('%Y-%m-%d %H:%M:%S') if resp.completed_at else '',
            respondent_name,
            '' if survey.is_anonymous else resp.respondent_email,
            round(resp.duration_seconds, 2),
        ]
        for q in questions:
            vals = answer_map.get(q.id, [])
            row.append(', '.join(v for v in vals if v))
        rows.append(row)

    return headers, rows


def export_survey_csv(survey):
    """Generate a downloadable CSV response for a Survey."""
    headers, rows = _collect_response_rows(survey)
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{survey.slug}-responses.csv"'

    writer = csv.writer(response)
    writer.writerow(headers)
    for row in rows:
        writer.writerow(row)
    return response


def export_survey_excel(survey):
    """Generate a downloadable OpenPyXL .xlsx workbook for a Survey."""
    headers, rows = _collect_response_rows(survey)
    wb = Workbook()

    # Sheet 1: Responses
    ws = wb.active
    ws.title = 'Responses'
    header_fill = PatternFill(start_color='4F46E5', end_color='4F46E5', fill_type='solid')
    header_font = Font(color='FFFFFF', bold=True)

    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font

    for row in rows:
        ws.append(row)

    # Sheet 2: Summary Analytics
    stats = build_survey_analytics(survey)
    ws_summary = wb.create_sheet(title='Analytics Summary')
    ws_summary.append(['Survey Title', stats['title']])
    ws_summary.append(['Status', stats['status']])
    ws_summary.append(['Total Views', stats['total_views']])
    ws_summary.append(['Total Responses', stats['total_responses']])
    ws_summary.append(['Completion Rate (%)', stats['completion_rate']])
    ws_summary.append(['Average Time (s)', stats['average_time']])
    ws_summary.append([])
    ws_summary.append(['Question', 'Type', 'Total Answers', 'Breakdown'])

    for q in stats['questions']:
        if q['labels']:
            breakdown = '; '.join(f'{lbl}: {cnt}' for lbl, cnt in zip(q['labels'], q['counts']))
        else:
            breakdown = f"{len(q['text_samples'])} text responses"
        ws_summary.append([q['question_text'], q['question_type_display'], q['total_answers'], breakdown])

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    response = HttpResponse(
        buf.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    response['Content-Disposition'] = f'attachment; filename="{survey.slug}-report.xlsx"'
    return response


def export_survey_pdf(survey):
    """Generate a downloadable ReportLab PDF analytics report for a Survey."""
    stats = build_survey_analytics(survey)
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, title=f'{survey.title} - Report')
    styles = getSampleStyleSheet()
    elements = []

    elements.append(Paragraph(f'Survey Report: {survey.title}', styles['Title']))
    if survey.description:
        elements.append(Paragraph(survey.description, styles['BodyText']))
    elements.append(Spacer(1, 12))

    kpi_data = [
        ['Metric', 'Value'],
        ['Status', stats['status'].title()],
        ['Total Views', str(stats['total_views'])],
        ['Total Responses', str(stats['total_responses'])],
        ['Completion Rate', f"{stats['completion_rate']}%"],
        ['Average Completion Time', f"{stats['average_time']} sec"],
    ]
    kpi_table = Table(kpi_data, colWidths=[220, 220])
    kpi_table.setStyle(
        TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#4F46E5')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.whitesmoke, colors.white]),
            ('PADDING', (0, 0), (-1, -1), 6),
        ])
    )
    elements.append(kpi_table)
    elements.append(Spacer(1, 18))

    elements.append(Paragraph('Question Breakdown', styles['Heading2']))
    elements.append(Spacer(1, 8))

    for idx, q in enumerate(stats['questions'], start=1):
        elements.append(Paragraph(f"{idx}. {q['question_text']} ({q['question_type_display']})", styles['Heading3']))
        if q['average'] is not None:
            elements.append(Paragraph(f"Average Score: {q['average']} | Responses: {q['total_answers']}", styles['BodyText']))

        if q['labels']:
            q_rows = [['Option / Value', 'Count']] + [
                [str(lbl), str(cnt)] for lbl, cnt in zip(q['labels'], q['counts'])
            ]
            t = Table(q_rows, colWidths=[300, 140])
            t.setStyle(
                TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#E0E7FF')),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('GRID', (0, 0), (-1, -1), 0.5, colors.lightgrey),
                    ('PADDING', (0, 0), (-1, -1), 5),
                ])
            )
            elements.append(t)
        elif q['text_samples']:
            for sample in q['text_samples'][:10]:
                elements.append(Paragraph(f'• {sample}', styles['BodyText']))
        else:
            elements.append(Paragraph('No responses recorded yet.', styles['Italic']))
        elements.append(Spacer(1, 12))

    doc.build(elements)
    buf.seek(0)

    response = HttpResponse(buf.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{survey.slug}-report.pdf"'
    return response
