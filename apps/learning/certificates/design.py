"""Certificate layout. Existing issued PDFs remain immutable."""

from io import BytesIO
from xml.sax.saxutils import escape

import qrcode
from django.conf import settings
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph


def render_certificate(certificate, verification_url):
    output = BytesIO()
    width, height = landscape(A4)
    canvas = Canvas(output, pagesize=(width, height))
    canvas.setTitle(f"Certificado de finalización {certificate.code}")
    canvas.setAuthor("Mystic Learn")
    ink = colors.HexColor("#183b35")
    gold = colors.HexColor("#b38a48")
    muted = colors.HexColor("#587168")
    canvas.setFillColor(colors.HexColor("#fcfaf5"))
    canvas.rect(0, 0, width, height, fill=1, stroke=0)
    canvas.setStrokeColor(gold)
    canvas.setLineWidth(1)
    canvas.rect(24, 24, width - 48, height - 48, fill=0, stroke=1)
    canvas.setStrokeColor(colors.HexColor("#ddd8c8"))
    canvas.rect(31, 31, width - 62, height - 62, fill=0, stroke=1)
    canvas.setFillColor(ink)
    canvas.rect(45, height - 112, 5, 55, fill=1, stroke=0)
    canvas.setFont("Helvetica-Bold", 19)
    canvas.drawString(64, height - 77, "MYSTIC LEARN")
    canvas.setFillColor(muted)
    canvas.setFont("Helvetica", 9)
    canvas.drawString(65, height - 96, "FORMACIÓN  /  CONOCIMIENTO  /  CRECIMIENTO")
    canvas.setFillColor(gold)
    canvas.setFont("Helvetica", 10)
    canvas.drawRightString(width - 55, height - 76, "RECONOCIMIENTO ACADÉMICO")

    def centered(text, y, font, size, color, max_width=width - 120):
        style = ParagraphStyle(
            "certificate",
            fontName=font,
            fontSize=size,
            leading=size * 1.2,
            textColor=color,
            alignment=TA_CENTER,
        )
        paragraph = Paragraph(escape(text), style)
        _, h = paragraph.wrap(max_width, 120)
        while h > 62 and style.fontSize > 11:
            style.fontSize -= 1
            style.leading = style.fontSize * 1.2
            paragraph = Paragraph(escape(text), style)
            _, h = paragraph.wrap(max_width, 120)
        paragraph.drawOn(canvas, (width - max_width) / 2, y - h)

    centered("CERTIFICADO DE FINALIZACIÓN", height - 153, "Helvetica", 25, ink)
    centered(
        "Se otorga el presente reconocimiento a", height - 198, "Helvetica", 11, muted
    )
    centered(certificate.student_name, height - 224, "Times-Bold", 31, ink)
    centered(
        "por completar satisfactoriamente el programa",
        height - 294,
        "Helvetica",
        11,
        muted,
    )
    centered(certificate.course_title, height - 321, "Helvetica-Bold", 20, ink)
    date = (
        certificate.issued_at.strftime("%d / %m / %Y") if certificate.issued_at else ""
    )
    centered(
        f"Finalización del 100% del curso Emitido el {date}",
        height - 379,
        "Helvetica",
        10,
        muted,
    )

    owner = getattr(getattr(certificate, "course", None), "owner", None)
    instructor = (
        (owner.get_full_name() or owner.username) if owner else "Equipo académico"
    )
    director = getattr(
        settings, "CERTIFICATE_DIRECTOR_NAME", "Dirección de Mystic Learn"
    )
    for x, name, role in (
        (65, instructor, "INSTRUCTOR DEL CURSO"),
        (330, director, "DIRECCIÓN ACADÉMICA"),
    ):
        canvas.setFillColor(ink)
        size = 17
        while canvas.stringWidth(name, "Times-Italic", size) > 210 and size > 8:
            size -= 1
        canvas.setFont("Times-Italic", size)
        canvas.drawCentredString(x + 105, 132, name)
        canvas.setStrokeColor(gold)
        canvas.line(x, 119, x + 210, 119)
        canvas.setFillColor(muted)
        canvas.setFont("Helvetica", 8)
        canvas.drawCentredString(x + 105, 102, role)
        canvas.setFont("Helvetica", 7)
        canvas.drawCentredString(x + 105, 89, "Constancia de emisión")

    qr = BytesIO()
    qrcode.make(verification_url, box_size=8, border=3).save(qr, format="PNG")
    qr.seek(0)
    canvas.drawImage(ImageReader(qr), width - 164, 76, width=94, height=94)
    canvas.setFillColor(muted)
    canvas.setFont("Helvetica", 7)
    canvas.drawCentredString(width - 117, 65, "VERIFICAR AUTENTICIDAD")
    canvas.setFont("Courier", 8)
    canvas.drawString(55, 49, f"ID: {certificate.code}")
    canvas.setFont("Helvetica", 7)
    canvas.drawRightString(width - 55, 49, "Documento verificable en Mystic Learn")
    canvas.save()
    output.seek(0)
    return output
