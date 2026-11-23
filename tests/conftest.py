"""Every test gets its own data folder."""

import pytest


@pytest.fixture(autouse=True)
def yoraito_home(tmp_path, monkeypatch):
    home = tmp_path / "yoraito-home"
    monkeypatch.setenv("YORAITO_HOME", str(home))
    monkeypatch.setenv("YORAITO_REPORTING_HOME", str(home / "reporting"))
    return home