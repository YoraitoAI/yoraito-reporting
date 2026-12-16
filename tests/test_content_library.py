from yoraito_reporting.content_library import list_content, get_content, content_count


def test_count():
    assert content_count() >= 90


def test_list():
    assert len(list_content()) >= 90


def test_get():
    c = get_content("chart_bar")
    assert c is not None