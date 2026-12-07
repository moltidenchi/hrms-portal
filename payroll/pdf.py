"""Render a payslip as a PDF with ReportLab (no external binaries needed)."""

from io import BytesIO

from django.conf import settings
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .models import Payslip


def _inr(value) -> str:
    return f"INR {value:,.2f}"


def render_payslip_pdf(p: Payslip) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, title=str(p))
    styles = getSampleStyleSheet()
    emp = p.employee
    story = [
        Paragraph(settings.HRMS_COMPANY_NAME, styles["Title"]),
        Paragraph(f"Payslip for {p.period_label}", styles["Heading2"]),
        Spacer(1, 4 * mm),
    ]
    info = [
        ["Employee", emp.full_name, "Employee code", emp.employee_code],
        ["Department", emp.department.name, "Designation", emp.designation],
        ["Working days", str(p.working_days), "Paid days", f"{p.paid_days}"],
        [
            "Loss of pay days",
            f"{p.lop_days}",
            "Bank a/c",
            f"XXXX{emp.bank_account_last4}" if emp.bank_account_last4 else "-",
        ],
    ]
    t = Table(info, colWidths=[35 * mm, 50 * mm, 35 * mm, 50 * mm])
    t.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                ("BACKGROUND", (0, 0), (0, -1), colors.whitesmoke),
                ("BACKGROUND", (2, 0), (2, -1), colors.whitesmoke),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
            ]
        )
    )
    story += [t, Spacer(1, 6 * mm)]
    rows = [
        ["Earnings", "Amount", "Deductions", "Amount"],
        ["Basic", _inr(p.basic), "Provident Fund", _inr(p.pf)],
        ["HRA", _inr(p.hra), "Professional Tax", _inr(p.professional_tax)],
        ["Special allowance", _inr(p.special_allowance), "TDS", _inr(p.tds)],
        ["Other allowance", _inr(p.other_allowance), "", ""],
        ["Gross earnings", _inr(p.gross), "Total deductions", _inr(p.total_deductions)],
    ]
    t2 = Table(rows, colWidths=[45 * mm, 40 * mm, 45 * mm, 40 * mm])
    t2.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0d6efd")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ("ALIGN", (1, 1), (1, -1), "RIGHT"),
                ("ALIGN", (3, 1), (3, -1), "RIGHT"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
            ]
        )
    )
    story += [t2, Spacer(1, 6 * mm), Paragraph(f"<b>Net pay: {_inr(p.net_pay)}</b>", styles["Heading3"])]
    story.append(Paragraph("This is a system-generated payslip and does not require a signature.", styles["Italic"]))
    doc.build(story)
    return buf.getvalue()
