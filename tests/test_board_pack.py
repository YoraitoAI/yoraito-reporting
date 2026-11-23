from yoraito_reporting.board_pack import build_pdf, build_pptx, build_board_pack
from yoraito_reporting.charts import render_png


def test_build_pdf():
    data = build_pdf("Board Pack", ["Revenue: 100"])
    assert data.startswith(b"%PDF")


def test_build_pdf_with_chart():
    charts = [("Revenue", [("Q1", 10), ("Q2", 20)])]
    data = build_pdf("Board Pack", ["Revenue: 100"], charts=charts)
    assert data.startswith(b"%PDF")
    assert len(data) > 1000


def test_build_pdf_with_commentary():
    data = build_pdf("Board Pack", ["Revenue: 100"], commentary="Revenue grew.")
    assert data.startswith(b"%PDF")


def test_render_png():
    png = render_png("Chart", [("A", 1), ("B", 2)])
    assert png[:8] == b"\x89PNG\r\n\x1a\n"


def test_build_pptx():
    data = build_pptx("Board Pack", ["Slide 1"])
    assert data[:2] == b"PK"


def test_build_pptx_with_chart_and_commentary():
    charts = [("Revenue", [("Q1", 10), ("Q2", 20)])]
    data = build_pptx("Board Pack", ["Slide 1"], charts=charts, commentary="Grew.")
    assert data[:2] == b"PK"


def test_build_board_pack():
    bp = build_board_pack("BP", {"revenue": 100}, [{"code": "rev", "name": "Revenue", "value": "100"}],
                          commentary="Good", charts=[("Revenue", [("Q1", 10)])])
    assert "pdf" in bp and "pptx" in bp
    assert bp["pdf"].startswith(b"%PDF")
    assert bp["pptx"][:2] == b"PK"