from yoraito_reporting.events import EventLog
from yoraito_reporting.paths import events_path
from yoraito_reporting.replay import replay, replay_one
from yoraito_reporting.service import Actor


def test_replay_reconstructs():
    log = EventLog(events_path())
    log.append("report_created", "r1", "alice", {"title": "Q3", "kind": "board_pack"})
    log.append("report_generating", "r1", "alice", {})
    log.append("report_generated", "r1", "alice", {})
    reports = replay(log.read())
    assert "r1" in reports
    assert reports["r1"]["status"] == "ready"
    assert reports["r1"]["title"] == "Q3"


def test_replay_one():
    log = EventLog(events_path())
    log.append("report_created", "r1", "alice", {"title": "T"})
    r = replay_one(log.read(), "r1")
    assert r is not None
    assert r["title"] == "T"
    assert replay_one(log.read(), "nope") is None


def test_replay_publish_archive():
    log = EventLog(events_path())
    log.append("report_created", "r1", "alice", {})
    log.append("report_generating", "r1", "alice", {})
    log.append("report_generated", "r1", "alice", {})
    log.append("report_published", "r1", "alice", {})
    log.append("report_archived", "r1", "alice", {})
    reports = replay(log.read())
    assert reports["r1"]["status"] == "archived"


def test_service_state_is_replay():
    from yoraito_reporting.service import ReportService
    log = EventLog(events_path())
    svc = ReportService(log)
    actor = Actor("alice", frozenset({"owner"}))
    r = svc.create(actor, "R")
    rid = r["report_id"]
    svc.generate(actor, rid)
    # state should match replay
    from yoraito_reporting.replay import replay_one
    rep = replay_one(log.read(), rid)
    assert rep["status"] == svc.get(rid)["status"]