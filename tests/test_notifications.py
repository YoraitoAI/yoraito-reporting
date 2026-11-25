from yoraito_reporting.notifications import create_notification, list_notifications


def test_create():
    n = create_notification("u1", "Title", "Msg")
    assert n["read"] is False


def test_list():
    n = create_notification("u1", "T", "M")
    assert len(list_notifications("u1", [n])) == 1