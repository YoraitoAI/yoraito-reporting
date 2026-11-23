from yoraito_reporting.board_pack import build_pdf, build_pptx


def test_build_pdf():
    data = build_pdf("Board Pack", ["Revenue: 100"])
    assert data.startswith(b"%PDF")


def test_build_pptx():
    data = build_pptx("Board Pack", ["Slide 1"])
    assert len(data) > 0
    # pptx is a zip
    assert data[:2] == b"PK"