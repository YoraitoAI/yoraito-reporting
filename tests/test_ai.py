from yoraito_reporting.ai import draft_commentary, suggest_anomaly


def test_draft_commentary():
    def llm(p):
        return "Revenue grew."
    assert draft_commentary(llm, {"revenue": 100}) == "Revenue grew."


def test_suggest_anomaly():
    def llm(p):
        return "No anomalies."
    assert suggest_anomaly(llm, [1, 2, 3]) == "No anomalies."