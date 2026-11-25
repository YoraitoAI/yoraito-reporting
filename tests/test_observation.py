from yoraito_reporting.observation import evaluate_rules, auto_observe


def test_evaluate():
    rules = [{"kpi": "revenue", "operator": ">", "threshold": 50, "message": "Revenue high"}]
    msgs = evaluate_rules(rules, {"revenue": 100})
    assert len(msgs) == 1


def test_auto():
    assert auto_observe({"revenue": 100}, None) == []