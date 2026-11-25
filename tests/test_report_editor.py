from yoraito_reporting.report_editor import (create_report, add_section, remove_section,
                                             move_section, reorder_sections, duplicate_section,
                                             render_report)


def test_create():
    r = create_report("r1", "My Report")
    assert r.title == "My Report"
    assert r.sections == []


def test_create_with_template():
    r = create_report("r2", "Board Pack", template_id="board_pack")
    assert len(r.sections) > 0


def test_add_remove():
    r = create_report("r3", "R")
    add_section(r, "chart_bar")
    assert len(r.sections) == 1
    sid = r.sections[0].id
    assert remove_section(r, sid) is True
    assert len(r.sections) == 0


def test_move():
    r = create_report("r4", "R")
    s1 = add_section(r, "chart_bar")
    s2 = add_section(r, "chart_line")
    assert move_section(r, s2.id, 0) is True
    assert r.sections[0].id == s2.id


def test_reorder():
    r = create_report("r5", "R")
    s1 = add_section(r, "chart_bar")
    s2 = add_section(r, "chart_line")
    reorder_sections(r, [s2.id, s1.id])
    assert r.sections[0].id == s2.id


def test_duplicate():
    r = create_report("r6", "R")
    s1 = add_section(r, "chart_bar")
    dup = duplicate_section(r, s1.id)
    assert dup is not None
    assert len(r.sections) == 2


def test_render():
    r = create_report("r7", "R")
    add_section(r, "chart_bar")
    out = render_report(r, {"revenue": 100})
    assert out["report_id"] == "r7"
    assert len(out["sections"]) == 1