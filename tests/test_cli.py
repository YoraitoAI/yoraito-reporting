import json
import os
import tempfile
from pathlib import Path

import pytest

from yoraito_reporting.cli import main


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("YORAITO_REPORTING_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("YORAITO_HOME", str(tmp_path / "yoraito"))
    return tmp_path


def test_version():
    try:
        main(["--version"])
    except SystemExit as e:
        assert e.code == 0


def test_verify_empty():
    rc = main(["verify"])
    assert rc == 0


def test_kpi_known():
    rc = main(["kpi", "revenue"])
    assert rc == 0


def test_kpi_unknown():
    rc = main(["kpi", "nope_xyz"])
    assert rc == 1


def test_ingest_and_query(tmp_path):
    f = tmp_path / "rows.json"
    f.write_text(json.dumps([{"tenant_id": "default", "source_system": "t", "report_name": "P&L",
                             "report_key": "k", "row_index": 1, "row_kind": "data",
                             "column_index": 0, "row_label": "Rev", "value_amount": 5,
                             "source_ref": "r"}]))
    assert main(["ingest", str(f), "--dataset", "report_cells"]) == 0
    rc = main(["query", "SELECT COUNT(*) AS n FROM report_cells"])
    assert rc == 0


def test_report_mis(tmp_path):
    out = tmp_path / "out.xlsx"
    assert main(["report", "mis", "--title", "MIS", "--output", str(out)]) == 0
    assert out.exists()


def test_report_executive_summary(tmp_path, capsys):
    inp = tmp_path / "v.json"
    inp.write_text(json.dumps({"revenue": 100, "net_income": 20}))
    rc = main(["report", "executive_summary", "--input", str(inp)])
    assert rc == 0
    captured = capsys.readouterr()
    assert "Revenue" in captured.out


def test_report_pack(tmp_path):
    out = tmp_path / "pack.json"
    inp = tmp_path / "v.json"
    inp.write_text(json.dumps({"values": {"revenue": 100}, "kpis": []}))
    assert main(["report", "report_pack", "--title", "P", "--input", str(inp), "--output", str(out)]) == 0
    assert out.exists()


def test_report_board_pack(tmp_path):
    out = tmp_path / "bp.pdf"
    assert main(["report", "board_pack", "--title", "BP", "--output", str(out)]) == 0
    assert out.exists() and out.read_bytes().startswith(b"%PDF")