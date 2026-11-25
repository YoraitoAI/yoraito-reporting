from decimal import Decimal
from yoraito_reporting.goalseek import goalseek, scenario_analysis


def test_goalseek():
    r = goalseek(Decimal("1000"), Decimal("800"), "revenue", Decimal("0.5"))
    assert r["gap"] == Decimal("200")
    assert r["required_change"] == Decimal("400")


def test_scenario():
    base = {"revenue": 100}
    scenarios = {"best": {"revenue": 150}, "worst": {"revenue": 50}}
    r = scenario_analysis(base, scenarios)
    assert len(r) == 2