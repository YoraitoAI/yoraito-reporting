"""Review/sign-off in a tamper-evident log, and the MIS workbook."""

import io
from decimal import Decimal

import pytest
from openpyxl import load_workbook

from yoraito_reporting import checks, revenue_fx
from yoraito_reporting.analysis import drivers_by_group, pct_of_revenue
from yoraito_reporting.budget import budget_vs_actual
from yoraito_reporting.events import EventLog
from yoraito_reporting.executive_summary import narrative
from yoraito_reporting.mis_report import build_mis_report
from yoraito_reporting.review import ReviewError, ReviewStore, data_hash

OPEN = {"has_data": True, "gate_open": True, "pass": 5, "warn": 0, "fail": 0, "critical": 0, "blockers": []}
WARN = {**OPEN, "pass": 4, "warn": 1}
CLOSED = {**OPEN, "gate_open": False, "critical": 1, "blockers": ["Trial balance balances: out by 5.00"]}


@pytest.fixture
def store(tmp_path):
    return ReviewStore(EventLog(tmp_path / "reviews.jsonl"))


H1, H2 = data_hash({"v": 1}), data_hash({"v": 2})


def test_full_lifecycle(store):
    assert store.status("r1")["status"] == "pending"
    assert store.act("r1", "submit", "Asha", fingerprint=H1)["status"] == "submitted"
    s = store.act("r1", "approve", "Ben", fingerprint=H1, checks=OPEN)
    assert s["status"] == "approved" and s["prepared_by"] == "Asha" and s["approved_by"] == "Ben" and s["four_eyes"] is True
    assert s["can"] == {"submit": False, "approve": False, "reject": True, "reopen": True}
    assert [a["action"] for a in s["audit"]] == ["approved", "submitted"]                    # newest first


def test_cannot_approve_through_a_critical_failure_or_without_checks(store):
    store.act("r1", "submit", "Asha", fingerprint=H1)
    with pytest.raises(ReviewError, match="critical check fails.*out by 5.00"):
        store.act("r1", "approve", "Ben", fingerprint=H1, checks=CLOSED)
    with pytest.raises(ReviewError, match="without checks"):
        store.act("r1", "approve", "Ben", fingerprint=H1)
    with pytest.raises(ReviewError, match="without checks"):
        store.act("r1", "approve", "Ben", fingerprint=H1, checks={"has_data": False})
    assert store.status("r1")["status"] == "submitted"


def test_warnings_need_an_acknowledging_comment(store):
    store.act("r1", "submit", "Asha", fingerprint=H1)
    with pytest.raises(ReviewError, match="warning"):
        store.act("r1", "approve", "Ben", fingerprint=H1, checks=WARN)
    assert store.act("r1", "approve", "Ben", "travel spike is the annual conference", H1, WARN)["status"] == "approved"


def test_a_report_must_be_submitted_before_it_can_be_approved(store):
    with pytest.raises(ReviewError, match="must be submitted for review first"):
        store.act("r1", "approve", "Ben", fingerprint=H1, checks=OPEN)
    assert store.status("r1")["status"] == "pending"


def test_reject_and_reopen_rules(store):
    with pytest.raises(ReviewError, match="Only a submitted or approved"):
        store.act("r1", "reject", "Ben", "no", H1)
    store.act("r1", "submit", "Asha", fingerprint=H1)
    with pytest.raises(ReviewError, match="needs a comment"):
        store.act("r1", "reject", "Ben", fingerprint=H1)
    assert store.act("r1", "reject", "Ben", "bank fees missing", H1)["status"] == "rejected"
    assert store.act("r1", "submit", "Asha", fingerprint=H1)["status"] == "submitted"       # fixed and resubmitted
    store.act("r1", "approve", "Ben", fingerprint=H1, checks=OPEN)
    with pytest.raises(ReviewError, match="add a comment"):
        store.act("r1", "reopen", "Ben", fingerprint=H1)
    s = store.act("r1", "reopen", "Ben", "late invoice", H1)
    assert s["status"] == "pending" and s["prepared_by"] is None and s["approved_by"] is None
    with pytest.raises(ReviewError, match="Nothing to reopen"):
        store.act("r1", "reopen", "Ben", "again", H1)


def test_a_name_is_required_and_actions_are_validated(store):
    for who in ("", "   ", None):
        with pytest.raises(ReviewError, match="Enter your name"):
            store.act("r1", "submit", who, fingerprint=H1)
    with pytest.raises(ReviewError, match="Unknown action"):
        store.act("r1", "bless", "Asha")
    with pytest.raises(ReviewError, match="Enter your name"):
        store.comment("r1", "", "hello")


def test_the_preparer_cannot_approve_their_own_work_whatever_the_case_or_spaces(store):
    store.act("r1", "submit", "Asha", fingerprint=H1)
    for who in ("Asha", " asha ", "ASHA"):
        with pytest.raises(ReviewError, match="cannot also approve"):
            store.act("r1", "approve", who, fingerprint=H1, checks=OPEN)
    assert store.status("r1")["status"] == "submitted"
    assert store.act("r1", "approve", "Ben", fingerprint=H1, checks=OPEN)["four_eyes"] is True


def test_an_approval_does_not_outlive_the_data(store):
    store.act("r1", "submit", "Asha", fingerprint=H1)
    store.act("r1", "approve", "Ben", fingerprint=H1, checks=OPEN)
    assert store.status("r1", H1)["status"] == "approved" and store.status("r1")["status"] == "approved"      # no hash: nothing to compare
    s = store.status("r1", H2)
    assert s["status"] == "pending" and s["stale"] is True and s["recorded_status"] == "approved"
    assert "changed after it was approved" in s["reset_reason"] and s["approved_by"] is None
    assert s["can"]["approve"] is True                                                    # it can be reviewed again
    assert store.act("r1", "submit", "Asha", fingerprint=H2)["status"] == "submitted"     # and submitted on the new data


def test_data_hash_is_stable_and_order_independent():
    assert data_hash({"a": 1, "b": [1, 2]}) == data_hash({"b": [1, 2], "a": 1}) != data_hash({"a": 1, "b": [2, 1]})


def test_comments_are_kept_in_order_and_do_not_change_the_status(store):
    store.comment("r1", "Asha", "Called the bank", line="Travel")
    store.comment("r1", "Ben", "Cheque cleared")
    s = store.status("r1")
    assert [(c["author"], c["text"], c["line"]) for c in s["comments"]] == [("Asha", "Called the bank", "Travel"), ("Ben", "Cheque cleared", None)]
    assert s["status"] == "pending"
    with pytest.raises(ReviewError, match="empty"):
        store.comment("r1", "Asha", "  ")


def test_reports_are_independent_and_the_log_is_tamper_evident(store, tmp_path):
    store.act("a", "submit", "Asha", fingerprint=H1)
    store.act("b", "submit", "Ben", fingerprint=H1)
    store.act("a", "reject", "Carl", "no", H1)
    assert store.status("a")["status"] == "rejected" and store.status("b")["status"] == "submitted"
    assert store.log.verify() == (True, None)
    path = tmp_path / "reviews.jsonl"
    path.write_text(path.read_text(encoding="utf-8").replace('"Ben"', '"Eve"', 1), encoding="utf-8")     # someone edits history
    assert store.log.verify()[0] is False


# -- MIS workbook ------------------------------------------------------------------------------------------------

LINES = [
    {"line": "Sales", "section": "income", "group": "Revenue", "actual": 1200, "budget": 1000},
    {"line": "Fees", "section": "income", "group": "Revenue", "actual": 400, "budget": 500},
    {"line": "Salaries", "section": "expense", "group": "People", "actual": 600, "budget": 600},
    {"line": "Ads", "section": "expense", "group": "Marketing", "actual": 450, "budget": 300},
]


def build(**kw):
    bva = budget_vs_actual(LINES)
    args = dict(period="Aug-26", currency="USD", narrative_text=narrative(bva, ["Aug-26"]), ratios=pct_of_revenue(LINES),
                groups=drivers_by_group(LINES), checks=checks.run_battery({"lines": LINES, "tb": {"debit": 5, "credit": 5}}))
    args.update(kw)
    return load_workbook(io.BytesIO(build_mis_report("Test Co", bva, **args)))


def find(ws, text, col=1):
    return next(r for r in range(1, ws.max_row + 1) if ws.cell(row=r, column=col).value == text)


def test_sheets_present_and_optional_ones_omitted():
    assert build().sheetnames == ["Summary", "P&L", "Drivers", "% of revenue", "Checks"]
    assert build(groups=None, ratios=None, checks=None).sheetnames == ["Summary", "P&L"]
    fx = revenue_fx.fx_decomposition([{"name": "EU", "budget_foreign": 100, "actual_foreign": 110, "budget_rate": 1, "actual_rate": 1.1}])
    assert "Revenue FX" in build(fx=fx).sheetnames


def test_pl_variance_totals_and_net_are_live_formulas():
    ws = build()["P&L"]
    sales = find(ws, "Sales  (Revenue)")
    assert ws.cell(row=sales, column=2).value == 1000 and ws.cell(row=sales, column=3).value == 1200          # data cells hold the numbers
    assert ws.cell(row=sales, column=4).value == f"=C{sales}-B{sales}"                                        # everything derived is a formula
    assert ws.cell(row=sales, column=5).value == f'=IF(B{sales}=0,"",D{sales}/ABS(B{sales}))'
    assert ws.cell(row=sales, column=6).value == f"=D{sales}"                                                  # income above budget helps profit
    ads = find(ws, "Ads  (Marketing)")
    assert ws.cell(row=ads, column=6).value == f"=-D{ads}"                                                     # expense above budget hurts profit
    ti, te, net = find(ws, "Total income"), find(ws, "Total expenses"), find(ws, "Net profit")
    assert ws.cell(row=ti, column=3).value == f"=SUM(C{ti - 2}:C{ti - 1})"
    assert ws.cell(row=net, column=3).value == f"=C{ti}-C{te}" and ws.cell(row=net, column=2).value == f"=B{ti}-B{te}"


def test_status_cells_and_summary_figures():
    wb = build()
    ws = wb["P&L"]
    assert ws.cell(row=find(ws, "Ads  (Marketing)"), column=7).value == "adverse"
    assert ws.cell(row=find(ws, "Sales  (Revenue)"), column=7).value == "favourable"
    s = wb["Summary"]
    assert s["A1"].value == "Test Co" and s["A2"].value == "Aug-26"
    assert s.cell(row=find(s, "Net profit"), column=3).value == 550 and s.cell(row=find(s, "Income"), column=4).value == 100
    text = " ".join(str(c.value) for row in s.iter_rows() for c in row if c.value)
    assert "Commentary" in text and "In short" in text and "sign-off gate open" in text


def test_checks_sheet_lists_every_check():
    ws = build()["Checks"]
    names = [ws.cell(row=r, column=1).value for r in range(5, ws.max_row + 1)]
    assert "Trial balance balances" in names and len(names) == 4
    assert ws.cell(row=5, column=2).value == "pass"


def test_empty_sections_do_not_break_the_totals():
    bva = budget_vs_actual([{"line": "S", "section": "income", "actual": 10, "budget": 5}])
    ws = load_workbook(io.BytesIO(build_mis_report("T", bva)))["P&L"]
    te = find(ws, "Total expenses")
    assert ws.cell(row=te, column=2).value == 0 and ws.cell(row=te, column=3).value == 0


def test_sheet_titles_never_contain_illegal_characters():
    from yoraito_reporting.mis_report import _title
    assert _title("A/B:C?") == "A-B-C-" and len(_title("x" * 50)) == 31 and _title("") == "Sheet"
