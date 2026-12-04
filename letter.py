"""Formal request letter: single-page A4 PDF and printable HTML view."""

import base64
import html as html_module
import json
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from config import LETTER_LOGO_PATH

NAVY = colors.HexColor("#1F3A93")
GRID = colors.HexColor("#94A3B8")
HEADER_BG = colors.HexColor("#E8EDF7")


def _esc(value: object) -> str:
    return html_module.escape(str(value if value is not None else ""))


def _items(record) -> list[dict]:
    try:
        return json.loads(record["items_json"] or "[]")
    except (TypeError, ValueError):
        return []


def _category(record) -> str:
    try:
        value = record["request_category"]
    except (KeyError, IndexError, TypeError):
        value = "COMPONENTS"
    return str(value or "COMPONENTS").upper()


def _comments(record) -> str:
    try:
        return str(record["comments"] or "").strip()
    except (KeyError, IndexError, TypeError):
        return ""


def _faculty_name(record) -> str:
    name = str(record["faculty_name"] or "").strip()
    if name.lower().startswith("dr."):
        return name
    return f"Dr. {name}" if name else "Dr."


def _field(record, key: str):
    try:
        return record[key]
    except (KeyError, IndexError, TypeError):
        return None


def _marker(label: str, approved: bool) -> str:
    color = "#1F3A93" if approved else "#DC2626"
    return f'<font size=7 color="{color}"><b>{label}</b></font>'


def _student_usage(record) -> str:
    """Student's requested scope for the letter's Usage Scope line."""
    code = str(_field(record, "usage_type") or "INSIDE_LAB").upper()
    return "Inside Use" if code == "INSIDE_LAB" else "Outside Lab Use"


def _approved_usage(record) -> str:
    """In-charge's approved scope, printed under the approval line only."""
    code = str(
        _field(record, "incharge_usage_type")
        or _field(record, "usage_type")
        or "INSIDE_LAB"
    ).upper()
    return "Inside Use Only" if code == "INSIDE_LAB" else "Outside Lab Use Permit"


def _approval_markers(record) -> tuple[str, str]:
    """Blue approval text or red rejection text under each signature block."""
    if _field(record, "incharge_rejection_date"):
        incharge = _marker("REJECTED_BY_INCHARGE", False)
    elif _field(record, "incharge_approval_date"):
        incharge = (
            f'<font size=7 color="#1F3A93"><b>APPROVED_BY_INCHARGE</b></font>'
            f"<br/>{_esc(_approved_usage(record))}"
        )
    else:
        incharge = ""

    if _field(record, "assistant_rejection_date"):
        assistant = _marker("REJECTED_BY_ASSISTANT", False)
    elif _field(record, "assistant_approval_date"):
        assistant = _marker("APPROVED_BY_LAB-ASSIST", True)
    else:
        assistant = ""

    return assistant, incharge


def _table(data, widths, header: bool = False, padding: float = 3) -> Table:
    table = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [
        ("GRID", (0, 0), (-1, -1), 0.5, GRID),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), padding),
        ("BOTTOMPADDING", (0, 0), (-1, -1), padding),
    ]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), HEADER_BG))
    table.setStyle(TableStyle(style))
    return table


def build_letter_pdf(record) -> bytes:
    """Build a one-page A4 PDF from a student_letter_requests row."""
    items = _items(record)
    count = len(items)
    if count > 14:
        body_size, cell_size, scale, padding, margin = 7, 6, 0.45, 1.5, 18
    elif count > 8:
        body_size, cell_size, scale, padding, margin = 8, 7.2, 0.7, 2.5, 28
    else:
        body_size, cell_size, scale, padding, margin = 9, 8.2, 1.0, 3, 34

    def sp(points: float) -> Spacer:
        return Spacer(1, points * scale)

    body = ParagraphStyle(
        "body", fontName="Helvetica", fontSize=body_size,
        leading=body_size + 3, alignment=TA_LEFT,
    )
    small = ParagraphStyle(
        "small", fontName="Helvetica", fontSize=cell_size,
        leading=cell_size + 2, alignment=TA_LEFT,
    )
    small_right = ParagraphStyle(
        "small_right", fontName="Helvetica", fontSize=cell_size,
        leading=cell_size + 2, alignment=TA_RIGHT,
    )
    heading = ParagraphStyle(
        "heading", fontName="Helvetica-Bold", fontSize=9 if scale == 1 else 7.5,
        leading=12 if scale == 1 else 9.5, alignment=TA_CENTER, textColor=NAVY,
    )
    title = ParagraphStyle(
        "title", fontName="Helvetica-Bold", fontSize=11 if scale == 1 else 9,
        leading=14 if scale == 1 else 11, alignment=TA_CENTER, textColor=NAVY,
    )
    right = ParagraphStyle(
        "right", fontName="Helvetica-Bold", fontSize=body_size,
        leading=body_size + 3, alignment=TA_RIGHT,
    )

    avail = A4[0] - 2 * margin
    story: list = []

    if LETTER_LOGO_PATH.is_file():
        reader = ImageReader(str(LETTER_LOGO_PATH))
        image_w, image_h = reader.getSize()
        width = 90
        height = width * image_h / image_w
        logo = Image(str(LETTER_LOGO_PATH), width=width, height=height)
        story.append(Table([[logo]], colWidths=[avail], style=[("ALIGN", (0, 0), (-1, -1), "CENTER")]))

    story.append(Paragraph("School of Computer Science and Engineering", heading))
    story.append(
        Paragraph(
            "Strategic Machine Automation and Robotic Technology Solutions Lab", heading
        )
    )
    story.append(Paragraph("(SMARTS – AB3-311)", heading))
    story.append(sp(6))
    story.append(
        Paragraph(f"<u>{_esc(_category(record))} UTILIZATION REQUEST</u>", title)
    )
    story.append(sp(8))
    story.append(Paragraph("To,<br/>The Lab In-Charge,<br/>SMARTS Lab, AB3/311.", body))
    story.append(sp(6))
    story.append(Paragraph("Respected Sir/Madam,", body))
    story.append(sp(4))
    story.append(
        Paragraph(
            "I am writing to request your approval for access to Sensor components in "
            f"SMARTS Lab from <b>{_esc(record['from_date'])}</b> to "
            f"<b>{_esc(record['to_date'])}</b>. I hereby ensure that I will handle the lab "
            "assets carefully and return them safely. I will also maintain the decorum of "
            "the lab and adhere to all protocols.",
            body,
        )
    )
    story.append(sp(4))
    story.append(
        Paragraph(f"<b>Purpose Regarding:</b> {_esc(record['purpose_regarding'])}", body)
    )
    story.append(sp(4))
    story.append(
        Paragraph(f"<b>Usage Scope:</b> {_esc(_student_usage(record))}", body)
    )
    story.append(sp(6))
    story.append(Paragraph("<b>Components Required:</b>", body))
    story.append(sp(3))

    component_rows = [
        [
            Paragraph("<b>S. No.</b>", small),
            Paragraph("<b>Component Name</b>", small),
            Paragraph("<b>Specifications / Category</b>", small),
            Paragraph("<b>Quantity</b>", small_right),
        ]
    ]
    for index, item in enumerate(items, start=1):
        component_rows.append(
            [
                str(index),
                Paragraph(_esc(item.get("description", "")), small),
                Paragraph(_esc(item.get("category", "")), small),
                str(item.get("quantity", 0)),
            ]
        )
    story.append(
        _table(
            component_rows,
            [30, avail * 0.42, avail * 0.38, 48],
            header=True,
            padding=padding,
        )
    )
    story.append(sp(10))

    story.append(Paragraph("<b>Requesting Student Details</b>", body))
    story.append(sp(3))
    student_rows = [
        [
            Paragraph("<b>Name:</b>", small),
            Paragraph(_esc(record["student_name"]), small),
            Paragraph("<b>Reg. No.:</b>", small),
            Paragraph(_esc(record["roll_number"]), small),
        ],
        [
            Paragraph("<b>Mobile No.:</b>", small),
            Paragraph(_esc(record["phone"]), small),
            Paragraph("<b>School:</b>", small),
            Paragraph(_esc(record["student_school"]), small),
        ],
    ]
    story.append(
        _table(student_rows, [68, avail * 0.30, 68, avail * 0.30], padding=padding)
    )
    story.append(sp(18))
    story.append(Paragraph("<b>Signature of Student:</b> ___________________", right))
    story.append(sp(20))

    story.append(Paragraph("<b>Referring Faculty Details</b>", body))
    story.append(sp(3))
    faculty_rows = [
        [
            Paragraph("<b>Name:</b>", small),
            Paragraph(_esc(_faculty_name(record)), small),
            Paragraph("<b>Emp. ID:</b>", small),
            Paragraph(_esc(record["faculty_emp_id"]), small),
        ],
        [
            Paragraph("<b>Mobile No.:</b>", small),
            Paragraph(_esc(record["faculty_mobile"]), small),
            Paragraph("<b>School:</b>", small),
            Paragraph(_esc(record["faculty_school"]), small),
        ],
    ]
    story.append(
        _table(faculty_rows, [68, avail * 0.30, 68, avail * 0.30], padding=padding)
    )
    story.append(sp(18))
    story.append(Paragraph("<b>Signature of Faculty:</b> ___________________", right))
    story.append(sp(14))

    story.append(Paragraph("<b>Comments:</b>", body))
    story.append(sp(3))
    comments = _comments(record)
    if comments:
        story.append(Paragraph(_esc(comments).replace("\n", "<br/>"), body))
        story.append(sp(4))
    story.append(Paragraph("_" * 105, small))
    story.append(sp(10))
    story.append(Paragraph("_" * 105, small))
    story.append(sp(18))

    assistant_mark, incharge_mark = _approval_markers(record)
    signature_rows = [
        [
            Paragraph(f"<b>Lab Assistant Signature</b><br/>{assistant_mark}", small),
            Paragraph(f"<b>Lab In-Charge</b><br/>{incharge_mark}", small_right),
        ]
    ]
    footer = _table(signature_rows, [avail / 2, avail / 2], padding=padding)
    footer.setStyle(
        TableStyle([("LINEABOVE", (0, 0), (-1, 0), 0.7, GRID)])
    )
    story.append(footer)

    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=margin,
        rightMargin=margin,
        topMargin=max(12, margin - 10),
        bottomMargin=max(12, margin - 10),
        title=f"Request letter {record['uid']}",
        author="SMARTS Lab",
    )
    document.build(story)
    return buffer.getvalue()


def render_letter_html(record) -> str:
    """Printable HTML version of the same letter."""
    item_rows = "".join(
        (
            f"<tr><td>{index}</td><td>{_esc(item.get('description', ''))}</td>"
            f"<td>{_esc(item.get('category', ''))}</td>"
            f"<td style='text-align:center'>{_esc(item.get('quantity', 0))}</td></tr>"
        )
        for index, item in enumerate(_items(record), start=1)
    )
    logo = ""
    if LETTER_LOGO_PATH.is_file():
        encoded = base64.b64encode(LETTER_LOGO_PATH.read_bytes()).decode()
        logo = f'<img src="data:image/png;base64,{encoded}" width="110" alt="VIT logo">'

    assistant_mark, incharge_mark = _approval_markers(record)
    return f"""
    <!doctype html>
    <html><head><meta charset="utf-8"><title>Request letter {_esc(record['uid'])}</title>
    <style>
      body {{ font-family: "Segoe UI", Arial, sans-serif; font-size: 13px; margin: 28px; color:#111827; }}
      .center {{ text-align:center; }}
      h1 {{ font-size:16px; color:#1F3A93; text-decoration:underline; }}
      h2 {{ font-size:14px; color:#1F3A93; margin-bottom:2px; }}
      table {{ border-collapse:collapse; width:100%; margin:8px 0; }}
      th, td {{ border:1px solid #94A3B8; padding:5px 7px; vertical-align:top; }}
      th {{ background:#E8EDF7; }}
      .right {{ text-align:right; }}
      .line {{ border-top:1px solid #94A3B8; margin-top:18px; }}
      .no-print {{ text-align:center; margin-bottom:16px; }}
      button {{ background:#1F3A93; color:white; border:0; border-radius:6px;
                padding:9px 18px; font-size:14px; cursor:pointer; }}
      @media print {{ .no-print {{ display:none; }}
        [data-testid="stSidebar"], header {{ display:none !important; }}
        body {{ margin:12mm; }} }}
    </style></head><body>
      <div class="no-print"><button onclick="window.print()">Print letter</button></div>
      <div class="center">{logo}</div>
      <div class="center">
        <h2>School of Computer Science and Engineering</h2>
        <h2>Strategic Machine Automation and Robotic Technology Solutions Lab</h2>
        <h2>(SMARTS – AB3-311)</h2>
      </div>
      <h1 class="center">{_esc(_category(record))} UTILIZATION REQUEST</h1>
      <p><b>To,</b><br>The Lab In-Charge,<br>SMARTS Lab, AB3/311.</p>
      <p><b>Respected Sir/Madam,</b></p>
      <p>I am writing to request your approval for access to Sensor components in SMARTS Lab from
         <b>{_esc(record['from_date'])}</b> to <b>{_esc(record['to_date'])}</b>. I hereby ensure that I will
         handle the lab assets carefully and return them safely. I will also maintain the decorum of the
         lab and adhere to all protocols.</p>
      <p><b>Purpose Regarding:</b> {_esc(record['purpose_regarding'])}</p>
      <p><b>Usage Scope:</b> {_esc(_student_usage(record))}</p>
      <p><b>Components Required:</b></p>
      <table><thead><tr><th>S. No.</th><th>Component Name</th>
        <th>Specifications / Category</th><th>Quantity</th></tr></thead>
        <tbody>{item_rows}</tbody></table>
      <h2>Requesting Student Details</h2>
      <table>
        <tr><td><b>Name:</b> {_esc(record['student_name'])}</td>
            <td><b>Reg. No.:</b> {_esc(record['roll_number'])}</td></tr>
        <tr><td><b>Mobile No.:</b> {_esc(record['phone'])}</td>
            <td><b>School:</b> {_esc(record['student_school'])}</td></tr>
      </table>
      <p class="right"><b>Signature of Student:</b> ___________________</p>
      <h2>Referring Faculty Details</h2>
      <table>
        <tr><td><b>Name:</b> {_esc(_faculty_name(record))}</td>
            <td><b>Emp. ID:</b> {_esc(record['faculty_emp_id'])}</td></tr>
        <tr><td><b>Mobile No.:</b> {_esc(record['faculty_mobile'])}</td>
            <td><b>School:</b> {_esc(record['faculty_school'])}</td></tr>
      </table>
      <p class="right"><b>Signature of Faculty:</b> ___________________</p>
      <p><b>Comments:</b><br>
         {_esc(_comments(record)).replace(chr(10), '<br>')}
         <br>____________________________________________<br><br>
         ____________________________________________</p>
      <div class="line"></div>
      <table><tr><td><b>Lab Assistant Signature</b><br>{assistant_mark}</td>
              <td class="right"><b>Lab In-Charge</b><br>{incharge_mark}</td></tr></table>
    </body></html>
    """
