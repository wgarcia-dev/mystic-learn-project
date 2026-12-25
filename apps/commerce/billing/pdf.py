from io import BytesIO

from django.contrib.staticfiles import finders
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas


def build_invoice_pdf(invoice) -> bytes:
    buffer = BytesIO()
    width, height = A4
    logo = finders.find("assets/logo/logo-page.png")

    document = canvas.Canvas(buffer, pagesize=A4)
    document.setTitle(f"Comprobante {invoice.number}")
    document.setAuthor("Mystic Learn")
    document.setSubject("Comprobante comercial interno")
    document.setFillColor(colors.HexColor("#070711"))
    document.rect(0, 0, width, height, fill=1, stroke=0)
    document.setStrokeColor(colors.HexColor("#22d3ee"))
    document.setLineWidth(2)
    document.roundRect(28, 28, width - 56, height - 56, 8, fill=0, stroke=1)

    if logo:
        try:
            document.drawImage(
                ImageReader(logo),
                42,
                height - 105,
                150,
                60,
                mask="auto",
                preserveAspectRatio=True,
            )
        except Exception:
            pass

    document.setFillColor(colors.HexColor("#4ade80"))
    document.setFont("Helvetica-Bold", 22)
    document.drawRightString(width - 44, height - 72, "COMPROBANTE")
    document.setFont("Courier-Bold", 12)
    document.drawRightString(width - 44, height - 94, invoice.number)

    rows = (
        ("Fecha", invoice.created_at.strftime("%d/%m/%Y %H:%M UTC")),
        ("Estudiante", invoice.buyer_name),
        ("Correo", invoice.buyer_email),
        ("Curso", invoice.course_title),
        ("ID del curso", invoice.course_reference),
        ("Pago", invoice.payment_reference),
    )

    y = height - 170

    for label, value in rows:
        document.setFillColor(colors.HexColor("#7c7c98"))
        document.setFont("Helvetica", 9)
        document.drawString(48, y, label.upper())
        document.setFillColor(colors.HexColor("#eeeeff"))
        document.setFont("Helvetica-Bold", 11)
        document.drawString(145, y, str(value)[:62])

        y -= 34

    document.setStrokeColor(colors.HexColor("#34344a"))
    document.line(48, y - 4, width - 48, y - 4)

    y -= 42

    for label, amount in (("Subtotal", invoice.subtotal), ("Total", invoice.total)):
        document.setFillColor(colors.HexColor("#eeeeff"))
        document.setFont("Helvetica-Bold" if label == "Total" else "Helvetica", 14)
        document.drawString(48, y, label)
        document.drawRightString(width - 48, y, f"{invoice.currency} {amount:.2f}")
        y -= 34

    document.setFillColor(colors.HexColor("#facc15"))
    document.setFont("Helvetica-Bold", 9)

    document.drawCentredString(
        width / 2,
        64,
        "Comprobante comercial interno — no constituye factura electrónica SRI",
    )

    document.save()
    return buffer.getvalue()
