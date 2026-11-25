from decimal import Decimal
from yoraito_reporting.benchmarking import benchmark, segment, anonymize, percentile_rank


def test_benchmark():
    ents = {"A": {"revenue": 100}, "B": {"revenue": 200}}
    r = benchmark(ents, "revenue")
    assert r[0]["entity"] == "B"
    assert r[0]["percentile"] is not None


def test_segment():
    ents = {"A": {"revenue": 100}, "B": {"revenue": 200}, "C": {"revenue": 150}, "D": {"revenue": 50}}
    s = segment(ents, "revenue", 2)
    assert len(s) == 2


def test_anonymize():
    ents = {"A": {"revenue": 100}, "B": {"revenue": 200}}
    r = anonymize(ents, "revenue")
    assert r[0]["entity"] == "Company 1"


def test_percentile():
    assert percentile_rank([Decimal(10), Decimal(20), Decimal(30)], Decimal(20)) is not None