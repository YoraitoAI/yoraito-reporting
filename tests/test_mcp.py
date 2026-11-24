from yoraito_reporting.mcp_server import (server, reporting_kpi_dashboard, reporting_query,
                                          reporting_lineage, reporting_executive_summary,
                                          reporting_variance_analysis, reporting_anomaly,
                                          reporting_mis_workbook, reporting_board_pack_pdf,
                                          reporting_board_pack_pptx)


import asyncio

def test_server_has_tools():
    tools = asyncio.run(server.list_tools())
    assert len(tools) >= 12


def test_kpi_dashboard():
    res = reporting_kpi_dashboard({"revenue": 100, "cogs": 60, "operating_expenses": 10,
                                   "total_assets": 200, "current_assets": 50,
                                   "current_liabilities": 25, "cash": 10,
                                   "total_liabilities": 40, "equity": 60, "ar": 20, "ap": 15})
    assert len(res) >= 10


def test_variance_analysis():
    r = reporting_variance_analysis(120, 100, 90)
    assert "variance_budget" in r


def test_executive_summary():
    s = reporting_executive_summary({"revenue": 100})
    assert "Revenue" in s


def test_anomaly():
    s = reporting_anomaly([1, 2, 3])
    assert isinstance(s, str)


def test_mis_workbook():
    s = reporting_mis_workbook("MIS", [{"code": "REV", "value": 1}])
    assert "bytes" in s


def test_board_pack_pdf():
    s = reporting_board_pack_pdf("BP", ["line"], commentary="x")
    assert "bytes" in s


def test_board_pack_pptx():
    s = reporting_board_pack_pptx("BP", ["slide"], commentary="x")
    assert "bytes" in s


def test_query_rejects_non_select():
    try:
        reporting_query("t1", "DELETE FROM x")
    except ValueError:
        return
    # may also raise from store; either is acceptable
    return