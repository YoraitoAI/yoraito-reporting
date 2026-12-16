"""Saved datasets: the building block behind the app's data (accounts and sign-in were removed: the app has one local user)."""

import json

import pytest

from yoraito_reporting.datasets import DatasetError, DatasetStore, slugify


# -- datasets ----------------------------------------------------------------------------------------------------

SAMPLE = {"title": "Acme", "client_name": "Acme Ltd", "lines": [{"line": "Sales", "section": "income", "actual": 1, "budget": 1}]}


@pytest.fixture
def ds(tmp_path):
    return DatasetStore(tmp_path)


def test_first_start_seeds_an_active_sample(ds):
    assert ds.list() == [] and ds.active_id() is None
    assert ds.ensure_seeded(lambda: SAMPLE) == "sample"
    rec = ds.get("sample")
    assert rec["demo"] is True and rec["title"] == "Acme Ltd (sample data)" and ds.active_id() == "sample"
    assert ds.ensure_seeded(lambda: pytest.fail("must not seed twice")) == "sample"


def test_create_makes_unique_slugs_and_save_clears_the_demo_flag(ds):
    ds.ensure_seeded(lambda: SAMPLE)
    a, b = ds.create("My Report!", SAMPLE), ds.create("My Report!", SAMPLE)
    assert a["id"] == "my-report" and b["id"] == "my-report-2" and slugify("") == "dataset" and slugify("Ünï Cödé 2026") == "n-c-d-2026"
    rec = ds.save("sample", {**SAMPLE, "lines": []}, title="Mine now")
    assert rec["demo"] is False and ds.get("sample")["title"] == "Mine now"


def test_activate_delete_rules(ds):
    ds.ensure_seeded(lambda: SAMPLE)
    other = ds.create("Other", SAMPLE)["id"]
    ds.activate(other)
    assert ds.active_id() == other
    with pytest.raises(DatasetError, match="active dataset"):
        ds.delete(other)
    ds.delete("sample")
    with pytest.raises(DatasetError, match="No dataset"):
        ds.get("sample")
    (ds.dir / "_active.json").unlink()                                        # no active pointer, and only one dataset left
    with pytest.raises(DatasetError, match="at least one"):
        ds.delete(other)


def test_ids_are_validated_so_a_path_can_never_escape_the_folder(ds):
    for bad in ("../x", "a/b", "A", "", "x" * 61, ".hidden"):
        with pytest.raises(DatasetError):
            ds.get(bad)


def test_a_damaged_file_does_not_break_the_list(ds, tmp_path):
    ds.ensure_seeded(lambda: SAMPLE)
    (tmp_path / "datasets" / "broken.json").write_text("{nope")
    assert [d["id"] for d in ds.list()] == ["sample"]


def test_list_summarises_without_loading_the_data(ds):
    ds.ensure_seeded(lambda: {**SAMPLE, "months": ["Jun-26"]})
    d = ds.list()[0]
    assert d == {"id": "sample", "title": "Acme Ltd (sample data)", "updated_at": d["updated_at"], "demo": True, "lines": 1, "months": ["Jun-26"]}
    assert json.loads((ds.dir / "_active.json").read_text()) == {"id": "sample"}
