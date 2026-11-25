from yoraito_reporting.scheduled_reports import schedule_report, list_scheduled


def test_schedule():
    r = schedule_report("r1", "daily", ["a@b.com"], "pdf")
    assert r["status"] == "scheduled"


def test_list():
    r = schedule_report("r1", "daily")
    assert len(list_scheduled([r])) == 1