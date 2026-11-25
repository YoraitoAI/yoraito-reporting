from yoraito_reporting.presentation import presentation_mode


def test_presentation():
    r = presentation_mode({"id": "r1", "title": "Report"}, [])
    assert r["mode"] == "presentation"
    assert r["fullscreen"] is True