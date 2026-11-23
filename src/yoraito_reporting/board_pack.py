"""Board pack generation: PDF via reportlab, PPTX via python-pptx."""

from __future__ import annotations

import io

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from pptx import Presentation


def build_pdf(title: str, lines: list[str]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    c.drawString(72, 750, title)
    y = 720
    for line in lines:
        c.drawString(72, y, line)
        y -= 14
        if y < 72:
            c.showPage()
            y = 750
    c.save()
    return buf.getvalue()


def build_pptx(title: str, slides: list[str]) -> bytes:
    prs = Presentation()
    title_slide = prs.slides.add_slide(prs.slide_layouts[0])
    title_slide.shapes.title.text = title
    for s in slides:
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = s
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()