"""Tests for the rules that consume browser evidence.

Each rule is asserted twice: once against a rendered dict that should pass, once
against one that should fail. A further set asserts that missing evidence degrades
to UNVERIFIED, because a rule must never report PASS on a check it did not run.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ferrule.engine import intent as I          # noqa: E402
from ferrule.engine import rules                # noqa: E402


# ----------------------------------------------------------------- fixtures


def _ctx(html="<h1>a</h1><p>body</p>", rendered=None, css=""):
    root = os.path.join(os.sep, "tmp", "ferrule-rendered-test")
    page = rules.Page(os.path.join(root, "index.html"), html)
    return rules.Context(root=root, intent=I.Intent(I.default()),
                         design_system=None, pages=[page],
                         stylesheets=[("style.css", css)] if css else [],
                         rendered=rendered)


def _passing():
    """Full `full_report`-shaped evidence for a clean page."""
    return {
        "available": True,
        "viewports": ["mobile-320", "mobile-390", "tablet-768", "laptop-1280", "desktop-1440"],
        "overflow": {"overflow": False, "detail": None},
        "focus": {"total": 4, "without_focus": [], "count": 0,
                  "method": "tab walk", "measured": True},
        "contrast": {"checked": 11, "failures": [], "count": 0},
        "measure": {"paragraphs": [
            {"text": "A body paragraph", "font_px": 16.0, "width_px": 640.0,
             "chars_per_line": 61.0, "line_px": 25.6},
        ]},
    }


def _failing():
    """The same shape, with every check failing."""
    return {
        "available": True,
        "viewports": ["mobile-320", "laptop-1280"],
        "overflow": {"overflow": True, "detail": ("mobile-320", 28,
                                                  [{"tag": "div", "cls": "hero"}])},
        "focus": {"total": 4, "without_focus": ["a:Home"], "count": 1,
                  "method": "tab walk", "measured": True},
        "contrast": {"checked": 11,
                     "failures": [{"viewport": "laptop-1280", "text": "muted body",
                                   "ratio": 2.9, "need": 4.5}],
                     "count": 1},
        "measure": {"paragraphs": [
            {"text": "Too wide", "font_px": 16.0, "width_px": 1600.0,
             "chars_per_line": 150.0, "line_px": 25.6},
        ]},
    }


def _one(fn, ctx):
    results = fn(ctx)
    assert len(results) == 1, results
    return results[0]


# ----------------------------------------------------------------- f09


def test_f09_passes_when_no_viewport_overflows():
    r = _one(rules.f09_no_hscroll, _ctx(rendered=_passing()))
    assert r.status == "PASS"
    assert r.measured["viewports"] == 5


def test_f09_fails_on_rendered_overlap_and_names_the_viewport():
    r = _one(rules.f09_no_hscroll, _ctx(rendered=_failing()))
    assert r.status == "FAIL"
    assert r.measured["viewport"] == "mobile-320"
    assert r.measured["overflow_px"] == 28
    assert "mobile-320" in r.detail


def test_f09_reads_a_raw_browser_report():
    rendered = {"available": True, "viewports": {
        "mobile-320": {"scrollWidth": 348, "clientWidth": 320, "overflowing": []},
        "laptop-1280": {"scrollWidth": 1280, "clientWidth": 1280, "overflowing": []},
    }}
    r = _one(rules.f09_no_hscroll, _ctx(rendered=rendered))
    assert r.status == "FAIL"
    assert r.measured["viewport"] == "mobile-320"


def test_f09_unverified_without_rendered_data():
    assert _one(rules.f09_no_hscroll, _ctx()).status == "UNVERIFIED"
    assert _one(rules.f09_no_hscroll, _ctx(rendered={})).status == "UNVERIFIED"
    assert _one(rules.f09_no_hscroll,
                _ctx(rendered={"available": False, "reason": "no browser"})).status == "UNVERIFIED"


def test_f09_clean_summary_without_viewports_is_not_a_pass():
    # "No overflow" with no viewport behind it is vacuous evidence.
    rendered = {"available": True, "overflow": {"overflow": False, "detail": None}}
    assert _one(rules.f09_no_hscroll, _ctx(rendered=rendered)).status == "UNVERIFIED"


# ----------------------------------------------------------------- f04


def test_f04_passes_when_every_stop_has_an_outline():
    r = _one(rules.f04_keyboard, _ctx(rendered=_passing()))
    assert r.status == "PASS"
    assert r.measured["stops"] == 4


def test_f04_fails_when_a_stop_lacks_an_outline():
    r = _one(rules.f04_keyboard, _ctx(rendered=_failing()))
    assert r.status == "FAIL"
    assert r.measured["missing"] == 1
    assert "a:Home" in r.detail


def test_f04_reads_a_raw_tab_walk():
    rendered = {"available": True, "viewports": {
        "laptop-1280": {"focusWalk": [
            {"tag": "a", "name": "Home", "outlineVisible": True},
            {"tag": "button", "name": "Save", "outlineVisible": False},
        ]},
    }}
    r = _one(rules.f04_keyboard, _ctx(rendered=rendered))
    assert r.status == "FAIL"
    assert r.measured == {"stops": 2, "missing": 1}


def test_f04_unverified_without_a_walk():
    assert _one(rules.f04_keyboard, _ctx()).status == "UNVERIFIED"
    empty = {"available": True, "viewports": {"laptop-1280": {"focusWalk": []}}}
    assert _one(rules.f04_keyboard, _ctx(rendered=empty)).status == "UNVERIFIED"


# ----------------------------------------------------------------- f03


def test_f03_uses_rendered_pairs_when_source_declares_no_colours():
    r = _one(rules.f03_contrast, _ctx(rendered=_passing()))
    assert r.status == "PASS"
    assert r.measured["pairs"] == 11


def test_f03_fails_on_a_rendered_pair_below_threshold():
    r = _one(rules.f03_contrast, _ctx(rendered=_failing()))
    assert r.status == "FAIL"
    assert r.measured["worst"] == 2.9


def test_f03_prefers_declared_colours_over_rendered_ones():
    html = '<h1>a</h1><p style="color:#000000;background:#ffffff">x</p>'
    r = _one(rules.f03_contrast, _ctx(html=html, rendered=_failing()))
    assert r.status == "PASS"          # the declared pair wins
    assert "ratio" in r.measured


def test_f03_unverified_when_neither_source_nor_render_has_evidence():
    assert _one(rules.f03_contrast, _ctx()).status == "UNVERIFIED"
    assert _one(rules.f03_contrast,
                _ctx(rendered={"contrast": {"checked": 0, "count": 0,
                                            "failures": []}})).status == "UNVERIFIED"


# ----------------------------------------------------------------- r05b / r09


def test_r05b_passes_on_a_measured_measure():
    r = _one(rules.r05b_reading_measure, _ctx(rendered=_passing()))
    assert r.status == "PASS"
    assert r.measured["min_chars"] == 61.0


def test_r05b_fails_outside_45_to_75():
    r = _one(rules.r05b_reading_measure, _ctx(rendered=_failing()))
    assert r.status == "FAIL"
    assert "outside 45 to 75" in r.detail


def test_r09_passes_on_a_measured_line_box():
    r = _one(rules.r09_measure, _ctx(rendered=_passing()))
    assert r.status == "PASS"


def test_r09_fails_on_a_measured_line_box():
    r = _one(rules.r09_measure, _ctx(rendered=_failing()))
    assert r.status == "FAIL"


def test_r09_unverified_on_an_estimate_r05b_may_still_judge():
    # No line-box count: r05b estimates from width and size, r09 refuses to.
    rendered = {"measure": {"paragraphs": [
        {"font_px": 16.0, "width_px": 480.0},
    ]}}
    assert _one(rules.r05b_reading_measure, _ctx(rendered=rendered)).status == "PASS"
    r = _one(rules.r09_measure, _ctx(rendered=rendered))
    assert r.status == "UNVERIFIED"
    assert "line-box" in r.detail


def test_reading_measure_unverified_without_geometry():
    assert _one(rules.r05b_reading_measure, _ctx()).status == "UNVERIFIED"
    assert _one(rules.r09_measure, _ctx()).status == "UNVERIFIED"
    # Font size alone is not enough for either rule.
    size_only = {"measure": {"paragraphs": [{"font_px": 16.0}]}}
    assert _one(rules.r05b_reading_measure, _ctx(rendered=size_only)).status == "UNVERIFIED"
    assert _one(rules.r09_measure, _ctx(rendered=size_only)).status == "UNVERIFIED"


def test_reading_measure_says_why_sizes_alone_are_insufficient():
    # A raw browser report carries font sizes but no line-box width.
    rendered = {"available": True, "viewports": {
        "laptop-1280": {"textNodes": [{"text": "x", "size": 16.0}]}}}
    for fn in (rules.r05b_reading_measure, rules.r09_measure):
        r = _one(fn, _ctx(rendered=rendered))
        assert r.status == "UNVERIFIED"
        assert "no line-box width" in r.detail


# ----------------------------------------------------------------- wiring


def test_r05b_and_r09_are_real_rules_not_manual_placeholders():
    results = rules.run_all(_ctx(), include_manual=True)
    ids = [r.id for r in results]
    assert ids.count("r05b") == 1
    assert ids.count("r09") == 1
    assert "r05b" not in rules.MANUAL_RULES
    assert "r09" not in rules.MANUAL_RULES


def test_run_all_reports_renderable_rules_unverified_without_a_browser():
    by = rules.by_id(rules.run_all(_ctx(), include_manual=False))
    for rid in ("f03", "f04", "f09", "r05b", "r09"):
        assert by[rid].status == "UNVERIFIED", (rid, by[rid].status)


def test_run_all_consumes_rendered_evidence_end_to_end():
    by = rules.by_id(rules.run_all(_ctx(rendered=_passing()), include_manual=False))
    for rid in ("f03", "f04", "f09", "r05b", "r09"):
        assert by[rid].status == "PASS", (rid, by[rid].status)
    by = rules.by_id(rules.run_all(_ctx(rendered=_failing()), include_manual=False))
    for rid in ("f03", "f04", "f09", "r05b", "r09"):
        assert by[rid].status == "FAIL", (rid, by[rid].status)


def test_a_malformed_rendered_dict_never_produces_a_pass():
    for bad in (None, {}, {"overflow": "nope"}, {"focus": []},
                {"contrast": {"checked": "many"}}, {"measure": {"paragraphs": "x"}},
                {"viewports": ["a"]}, {"report": "x"}):
        by = rules.by_id(rules.run_all(_ctx(rendered=bad), include_manual=False))
        for rid in ("f04", "f09", "r05b", "r09"):
            assert by[rid].status != "PASS", (bad, rid, by[rid].status)
