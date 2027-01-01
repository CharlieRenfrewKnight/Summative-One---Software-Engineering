from booking import clean_text


def test_clean_text_strips_and_collapses_whitespace():
    assert clean_text("  run   PhyTip \n method  ") == "run PhyTip method"


def test_clean_text_truncates_to_max_length():
    assert len(clean_text("x" * 500, max_length=200)) == 200


def test_clean_text_removes_html_tags():
    assert clean_text("<script>alert(1)</script>Run") == "alert(1)Run"


def test_clean_text_removes_control_characters():
    assert clean_text("Run\x00\x07 one") == "Run one"
