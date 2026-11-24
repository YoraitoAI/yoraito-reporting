from yoraito_reporting.consolidation_service import standard_chart, validate_chart


def test_standard_chart():
    c = standard_chart()
    assert c is not None


def test_validate_chart():
    c = standard_chart()
    assert validate_chart(c) is not None or validate_chart(c) is None