from yoraito_reporting.comments import add_comment, list_comments
from yoraito_reporting.events import EventLog
from pathlib import Path
import tempfile, os


def test_comments():
    d = tempfile.mkdtemp()
    log = EventLog(Path(d) / "events.jsonl")
    c = add_comment("r1", "u1", "Great report", log)
    assert c["text"] == "Great report"
    cs = list_comments("r1", log)
    assert len(cs) == 1