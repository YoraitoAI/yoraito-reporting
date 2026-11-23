from yoraito_reporting.executive_summary import generate
from yoraito_reporting.report_pack import build, to_markdown, to_json


def test_executive_summary():
    s = generate({"revenue": 100, "net_income": 20})
    assert "Revenue: 100" in s
    assert "Net Income: 20" in s


def test_report_pack():
    pack = build("Q3", {"revenue": 100}, [{"code": "rev", "name": "Revenue", "value": "100"}])
    md = to_markdown(pack)
    assert "# Q3" in md
    j = to_json(pack)
    assert "Q3" in j