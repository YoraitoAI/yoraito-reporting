from yoraito_reporting.insights import portfolio_summary, alerts_dashboard, kpi_tracking


def test_portfolio():
    ents = {"A": {"revenue": 100}, "B": {"revenue": 200}}
    r = portfolio_summary(ents, ["revenue"])
    assert "revenue" in r


def test_alerts():
    ents = {"A": {"revenue": 100}}
    r = alerts_dashboard(ents)
    assert isinstance(r, list)


def test_tracking():
    ents = {"A": {"revenue": 100}, "B": {"revenue": 200}}
    r = kpi_tracking(ents, "revenue")
    assert len(r) == 2