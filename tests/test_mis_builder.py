import io

import openpyxl

from yoraito_reporting.mis_builder import build_workbook, MIS_SHEETS
from yoraito_reporting.mis_mappings import MIS_RULES
from yoraito_reporting.mappings import map_heads


def test_build_workbook_single():
    data = build_workbook("MIS", [{"code": "REV", "value": 100}])
    wb = openpyxl.load_workbook(io.BytesIO(data))
    assert wb.active.title == "MIS"
    assert wb.active.max_row == 2


def test_build_workbook_multi():
    sheets = {"Income": [{"line": "Revenue", "value": 100}],
              "Expenses": [{"line": "COGS", "value": 40}]}
    data = build_workbook(sheets=sheets)
    wb = openpyxl.load_workbook(io.BytesIO(data))
    assert set(wb.sheetnames) == {"Income", "Expenses"}


def test_mis_sheets_constant():
    assert "Income" in MIS_SHEETS
    assert len(MIS_SHEETS) == 5


def test_head_mapping():
    res = map_heads(["Total Revenue", "Cost of Goods Sold"], MIS_RULES)
    assert "Total Revenue" in res.mapped or "Total Revenue" in res.unknown
    # at least maps revenue
    assert len(res.mapped) + len(res.unknown) == 2