from yoraito_reporting.executive_summary import generate, generate_from_kpis
from yoraito_reporting.report_pack import build, to_markdown, to_json, from_kpis


def test_executive_summary():
    s = generate({"revenue": 100, "net_income": 20, "cogs": 40})
    assert "Revenue: 100.00" in s
    assert "Net Income: 20.00" in s
    assert "Gross Margin:" in s


def test_executive_summary_missing_sections():
    s = generate({"revenue": 100})
    assert "Revenue: 100.00" in s
    assert "Cash:" not in s


def test_generate_from_kpis():
    s = generate_from_kpis([{"code": "revenue", "value": 50}])
    assert "Revenue: 50.00" in s


def test_report_pack():
    pack = build("Q3", {"revenue": 100}, kpis=[{"code": "rev", "name": "Revenue", "value": "100"}],
                evidence={"source": "lake"})
    md = to_markdown(pack)
    assert "# Q3" in md
    assert "## Evidence" in md
    j = to_json(pack)
    assert "Q3" in j


def test_from_kpis():
    pack = from_kpis("P", [{"code": "r", "name": "R", "value": "1"}])
    assert pack["title"] == "P"