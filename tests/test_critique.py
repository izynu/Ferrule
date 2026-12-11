"""Tests for the pre-build critique."""

import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ferrule.engine import critique as C


def _c(spec="4,5,3,2,4,3", note="specificity is low; led with the real log instead of a dashboard"):
    return C.parse(spec, note)


def test_comma_scores_parse():
    c = _c()
    assert c.scores["specificity"] == 2
    assert c.weakest == "specificity"


def test_letter_scores_parse():
    c = C.parse("P5 H4 E5 S3 R5 V4", "specificity is the weakness; led with the terminal")
    assert c.scores["philosophy"] == 5
    assert c.scores["specificity"] == 3


def test_below_three_needs_revision():
    assert _c().revision_needed()
    assert not _c("4,4,4,4,4,4").revision_needed()


def test_short_note_is_rejected():
    try:
        C.parse("4,4,4,4,4,4", "fine")
    except ValueError as exc:
        assert "24" in str(exc)
    else:
        raise AssertionError("a four-character note must be rejected")


def test_wrong_score_count_is_rejected():
    try:
        C.parse("4,5,3", "a note long enough to name the weakest axis plainly")
    except ValueError as exc:
        assert "six" in str(exc)
    else:
        raise AssertionError("three scores must be rejected")


def test_stamp_names_the_weakest_axis():
    stamp = _c().stamp()
    assert "weakest: S" in stamp
    assert "P4" in stamp and "V3" in stamp


def test_log_appends_and_reads_back():
    root = tempfile.mkdtemp()
    path = C.log(root, _c())
    assert os.path.exists(path)
    C.log(root, _c("5,5,5,5,5,4", "variety is the only weak axis; the last three builds differed"))
    hist = C.history(root)
    assert len(hist) == 2
    assert hist[0]["scores"]["specificity"] == 2


def test_similarity_counts_shared_structural_axes():
    a = {"structural": {"ground": "dark", "type_lead": "serif", "symmetry": "split",
                        "lede": "log", "section_count": 6, "action": "start"}}
    b = {"structural": {"ground": "dark", "type_lead": "serif", "symmetry": "centred",
                        "lede": "log", "section_count": 6, "action": "book"}}
    assert C.similarity(a, b) == 4
    assert C.similarity(a, a) == 6


def test_render_flags_a_repeat():
    c = _c()
    hist = [{"plan_kind": "software", "structural": {"ground": "dark", "type_lead": "serif",
                                                     "symmetry": "split", "lede": "log",
                                                     "section_count": 6, "action": "start"}}]
    c.structural = hist[0]["structural"]
    md = C.render(c, hist)
    assert "repeats the last build" in md


def test_history_missing_returns_empty():
    assert C.history(tempfile.mkdtemp()) == []


def test_json_serialisable():
    json.dumps(_c().as_dict())
