import yoraito_core.ledger as ledger
from yoraito_reporting import schemas


def test_datasets_registered():
    for name in schemas.REPORTING_DATASETS:
        assert name in ledger.DATASETS


def test_no_conflict():
    # re-register should not raise
    schemas.register()


def test_kpi_definitions_has_source_ref():
    schema = ledger.DATASETS["kpi_definitions"]
    names = schema.names
    assert "source_ref" in names
    assert "tenant_id" in names