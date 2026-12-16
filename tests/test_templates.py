from yoraito_reporting.templates import list_templates, get_template, apply_template


def test_list():
    assert len(list_templates()) >= 5


def test_get():
    t = get_template("board_pack")
    assert t is not None
    assert "sections" in t


def test_apply():
    r = apply_template("board_pack", {"revenue": 100})
    assert r["template"] == "Board Pack"