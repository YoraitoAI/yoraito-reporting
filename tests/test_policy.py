from yoraito_reporting.policy import can_view, can_edit, can_publish, Policy, PolicyError, check_can_view, check_can_edit, check_can_publish


def test_viewer_can_view():
    assert can_view("viewer") is True


def test_viewer_cannot_edit():
    assert can_edit("viewer") is False


def test_owner_can_publish():
    assert can_publish("owner") is True


def test_editor_cannot_publish():
    assert can_publish("editor") is False


def test_check_can_edit_raises():
    try:
        check_can_edit("viewer")
    except PolicyError:
        return
    assert False


def test_check_can_view_ok():
    check_can_view("viewer")


def test_check_can_publish_ok():
    check_can_publish("owner")