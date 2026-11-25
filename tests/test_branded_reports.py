from yoraito_reporting.branded_reports import branded_pdf, branded_pptx


def test_branded_pdf():
    data = branded_pdf("Report", ["Line 1"], brand={"company_name": "Acme"})
    assert data.startswith(b"%PDF")


def test_branded_pptx():
    data = branded_pptx("Report", ["Slide 1"], brand={"company_name": "Acme"})
    assert data[:2] == b"PK"