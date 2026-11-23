from yoraito_reporting.events import EventLog
from yoraito_reporting.paths import events_path


def test_append_and_read():
    log = EventLog(events_path())
    ev = log.append("report_created", "r1", "alice", {"title": "Q3"})
    assert ev["report_id"] == "r1"
    events = log.read()
    assert len(events) == 1
    assert events[0]["type"] == "report_created"


def test_verify_intact():
    log = EventLog(events_path())
    log.append("report_created", "r1", "alice")
    ok, line = log.verify()
    assert ok is True
    assert line is None


def test_filter_by_report():
    log = EventLog(events_path())
    log.append("report_created", "r1", "alice")
    log.append("report_created", "r2", "bob")
    assert len(log.read("r1")) == 1
    assert len(log.read("r2")) == 1