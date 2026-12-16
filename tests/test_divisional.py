from yoraito_reporting.divisional import divisional_summary, divisional_comparison


def test_summary():
    rows = [{"department": "Sales", "revenue": 100, "expenses": 40},
            {"department": "Sales", "revenue": 50, "expenses": 20},
            {"department": "Eng", "revenue": 80, "expenses": 60}]
    r = divisional_summary(rows, "department")
    assert len(r) == 2
    assert r[0]["value"] == "Sales"


def test_comparison():
    divs = [{"value": "Sales", "revenue": 100}, {"value": "Eng", "revenue": 80}]
    r = divisional_comparison(divs)
    assert r[0]["rank"] == 1