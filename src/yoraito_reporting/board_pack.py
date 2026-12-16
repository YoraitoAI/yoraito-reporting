"""Board pack generation: PDF via reportlab, PPTX via python-pptx, with charts and commentary."""

from __future__ import annotations

import io

from reportlab.lib.pagesizes import letter
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from pptx import Presentation
from pptx.util import Inches

from .charts import render_png


from reportlab.lib.pagesizes import A4, letter, landscape, portrait

PAGE_SIZES = {"A4": A4, "Letter": letter}


def build_pdf(title: str, lines: list[str], charts: list[tuple[str, list[tuple[str, float]]]] | None = None,
              commentary: str | None = None, page_size: str = "Letter", orientation: str = "portrait") -> bytes:
    ps = PAGE_SIZES.get(page_size, letter)
    if orientation == "landscape":
        ps = landscape(ps)
    else:
        ps = portrait(ps)
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=ps)
    c.drawString(72, ps[1] - 50, title)
    y = ps[1] - 80
    for line in lines:
        c.drawString(72, y, line)
        y -= 14
        if y < 72:
            c.showPage()
            y = ps[1] - 50
    if charts:
        for chart_title, data in charts:
            img = ImageReader(io.BytesIO(render_png(chart_title, data)))
            c.drawImage(img, 72, y - 180, width=400, height=180)
            y -= 200
            if y < 72:
                c.showPage()
                y = ps[1] - 50
    if commentary:
        c.drawString(72, y, "Commentary:")
        y -= 14
        for line in commentary.split("\n"):
            c.drawString(72, y, line)
            y -= 14
            if y < 72:
                c.showPage()
                y = ps[1] - 50
    c.save()
    return buf.getvalue()


def build_pptx(title: str, slides: list[str],
               charts: list[tuple[str, list[tuple[str, float]]]] | None = None,
               commentary: str | None = None) -> bytes:
    prs = Presentation()
    title_slide = prs.slides.add_slide(prs.slide_layouts[0])
    title_slide.shapes.title.text = title
    for s in slides:
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = s
    if charts:
        for chart_title, data in charts:
            slide = prs.slides.add_slide(prs.slide_layouts[5])  # blank-ish
            try:
                slide.shapes.title.text = chart_title
            except Exception:
                pass
            png = render_png(chart_title, data)
            slide.shapes.add_picture(io.BytesIO(png), Inches(1), Inches(1.5), width=Inches(8))
    if commentary:
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = "Commentary"
        tf = slide.shapes.placeholders[1].text_frame
        tf.text = commentary
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def build_board_pack(title: str, values: dict, kpis: list[dict], commentary: str | None = None,
                     charts: list[tuple[str, list[tuple[str, float]]]] | None = None) -> dict:
    lines = [f"{k.get('name', k.get('code'))}: {k.get('value')}" for k in (kpis or [])]
    return {
        "title": title,
        "values": values or {},
        "kpis": kpis or [],
        "commentary": commentary,
        "charts": charts or [],
        "pdf": build_pdf(title, lines, charts=charts, commentary=commentary),
        "pptx": build_pptx(title, [k.get("name", k.get("code", "")) for k in (kpis or [])],
                           charts=charts, commentary=commentary),
    }