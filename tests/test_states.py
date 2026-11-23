from yoraito_reporting.states import check_transition, TransitionError, DRAFT, GENERATING, READY, PUBLISHED, ARCHIVED


def test_happy_path():
    s = DRAFT
    s = check_transition(s, "generate")
    assert s == GENERATING
    s = check_transition(s, "complete")
    assert s == READY
    s = check_transition(s, "publish")
    assert s == PUBLISHED


def test_invalid_transition():
    try:
        check_transition(DRAFT, "publish")
    except TransitionError:
        return
    assert False


def test_unknown_action():
    try:
        check_transition(DRAFT, "nope")
    except TransitionError:
        return
    assert False


def test_archive():
    s = check_transition(READY, "archive")
    assert s == ARCHIVED