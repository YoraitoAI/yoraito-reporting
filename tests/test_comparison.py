from yoraito_reporting.comparison import compare_entities, rank_entities, best_worst


def test_compare():
    ents = {"A": {"revenue": 100}, "B": {"revenue": 200}}
    r = compare_entities(ents, "revenue")
    assert r[0]["entity"] == "B"
    assert r[0]["rank"] == 1


def test_best_worst():
    ents = {"A": {"revenue": 100}, "B": {"revenue": 200}}
    bw = best_worst(ents, "revenue")
    assert bw["best"]["entity"] == "B"
    assert bw["worst"]["entity"] == "A"


def test_rank():
    ents = {"A": {"revenue": 100, "margin": 10}, "B": {"revenue": 200, "margin": 5}}
    r = rank_entities(ents, ["revenue", "margin"])
    assert "revenue" in r and "margin" in r