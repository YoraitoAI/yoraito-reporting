from yoraito_reporting.mappings import map_heads, default_rules


def test_map_heads():
    rules = default_rules()
    res = map_heads(["Total Revenue", "Cost of Goods Sold", "Unknown Head"], rules)
    assert res.mapped["Total Revenue"] == "REV"
    assert res.mapped["Cost of Goods Sold"] == "COGS"
    assert "Unknown Head" in res.unknown


def test_default_rules():
    assert len(default_rules()) >= 1