from yoraito_reporting.non_financial_consolidation import consolidate_non_financial


def test_consolidate():
    r = consolidate_non_financial({"A": {"employees": 10}, "B": {"employees": 20}}, "employees")
    assert r["total"] == 30