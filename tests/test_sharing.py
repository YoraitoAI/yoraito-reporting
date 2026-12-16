from yoraito_reporting.sharing import share_report_email, view_only_access


def test_share():
    r = share_report_email("r1", ["a@b.com"], role="viewer")
    assert r["shared"] is True


def test_view_only():
    r = view_only_access("r1", "u1")
    assert r["granted"] is True