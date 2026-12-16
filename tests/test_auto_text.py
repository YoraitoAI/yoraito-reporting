from yoraito_reporting.auto_text import resolve_placeholders, resolve_all


def test_resolve():
    assert resolve_placeholders("Revenue: {{revenue}}", {"revenue": 100}) == "Revenue: 100"


def test_resolve_missing():
    assert resolve_placeholders("Revenue: {{x}}", {}) == "Revenue: {{x}}"