"""Every test gets its own data folder."""

import pytest


@pytest.fixture(autouse=True)
def yoraito_home(tmp_path, monkeypatch):
    home = tmp_path / "yoraito-home"
    monkeypatch.setenv("YORAITO_HOME", str(home))
    monkeypatch.setenv("YORAITO_REPORTING_HOME", str(home / "reporting"))
    # Tests must never use a model running on this machine or a key in the user's profile.
    monkeypatch.setenv("YORAITO_AI_PROVIDER", "none")
    # The review log names the computer's user; tests expect the old fixed label.
    monkeypatch.setattr("getpass.getuser", lambda: "me")
    for name in ("YORAITO_AI_KEY", "OPENCODE_GO_API_KEY", "YORAITO_AI_API_KEY",
                 "YORAITO_AI_BASE_URL", "YORAITO_AI_MODEL", "YORAITO_AI_ENDPOINT"):
        monkeypatch.delenv(name, raising=False)
    return home