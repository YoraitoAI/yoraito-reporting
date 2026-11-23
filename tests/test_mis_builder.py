from yoraito_reporting.mis_builder import build_workbook
import openpyxl, io


def test_build_workbook():
    data = build_workbook("MIS", [{"code": "REV", "value": 100}])
    wb = openpyxl.load_workbook(io.BytesIO(data))
    assert wb.active.title == "MIS"
    assert wb.active.max_row == 2