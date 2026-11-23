from yoraito_reporting.lineage import LineageStore, LineageRecord


def test_record_and_query():
    store = LineageStore()
    store.record(LineageRecord(kpi_id="rev", period="2026-Q3", source_type="report_cell",
                              source_id="rc1", source_system="qbo"))
    recs = store.for_kpi("rev", "2026-Q3")
    assert len(recs) == 1
    assert recs[0].source_id == "rc1"


def test_all():
    store = LineageStore()
    store.record(LineageRecord(kpi_id="rev", period="2026-Q3", source_type="t", source_id="1"))
    assert len(store.all()) == 1