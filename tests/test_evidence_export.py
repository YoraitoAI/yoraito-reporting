import io, zipfile

from yoraito_reporting.evidence_export import build_evidence_pack, verify


def test_build_and_verify():
    out = build_evidence_pack("yoraito-reporting", "0.1.0",
                             files={"a.txt": b"hello"}, records=[{"kind": "record", "subject": "s"}],
                             output="/tmp/scratchpad/ev.zip")
    assert out.exists()
    res = verify(out)
    assert res["ok"] is True
    assert res["files"] == 1