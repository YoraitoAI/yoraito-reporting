from yoraito_reporting.events import EventLog
from yoraito_reporting.paths import events_path
from yoraito_reporting.service import ReportService, Actor, NotFound
from yoraito_reporting.states import check_transition


def test_create_get():
    svc = ReportService(EventLog(events_path()))
    actor = Actor("alice", frozenset({"owner"}))
    r = svc.create(actor, "Q3 Board Pack", kind="board_pack", period="2026-Q3")
    assert r["title"] == "Q3 Board Pack"
    assert r["status"] == "draft"
    got = svc.get(r["report_id"])
    assert got["report_id"] == r["report_id"]


def test_lifecycle():
    svc = ReportService(EventLog(events_path()))
    actor = Actor("alice", frozenset({"owner"}))
    r = svc.create(actor, "Report")
    rid = r["report_id"]
    r = svc.generate(actor, rid)
    assert r["status"] == "ready"
    r = svc.publish(actor, rid)
    assert r["status"] == "published"
    r = svc.archive(actor, rid)
    assert r["status"] == "archived"


def test_not_found():
    svc = ReportService(EventLog(events_path()))
    try:
        svc.get("nope")
    except NotFound:
        return
    assert False


def test_all():
    svc = ReportService(EventLog(events_path()))
    actor = Actor("alice", frozenset({"owner"}))
    svc.create(actor, "A")
    svc.create(actor, "B")
    assert len(svc.all()) == 2