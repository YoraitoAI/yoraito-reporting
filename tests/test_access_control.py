from yoraito_reporting.access_control import (has_permission, check_permission, share_report,
                                              list_permissions)


def test_has_permission():
    assert has_permission("owner", "edit") is True
    assert has_permission("viewer", "edit") is False


def test_check_permission():
    import pytest
    with pytest.raises(PermissionError):
        check_permission("viewer", "edit")


def test_share():
    r = share_report("r1", "user1", "viewer")
    assert r["shared"] is True


def test_list():
    assert "view" in list_permissions("viewer")