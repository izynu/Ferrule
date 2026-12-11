"""Tests for the static linter."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ferrule.engine import lint as L


def ids(findings):
    return {f.id for f in findings}


def sev(findings, severity):
    return [f for f in findings if f.severity == severity]


def test_transition_all_fails():
    f = L.lint(css=".a{transition: all 200ms}")
    assert "r11" in ids(f)
    assert sev(f, L.FAIL)


def test_animating_width_fails():
    f = L.lint(css=".a{transition: width 200ms ease}")
    assert any("width" in x.message for x in f)


def test_literal_hex_outside_root_warns():
    f = L.lint(css=".a{color:#123456}")
    assert any(x.severity == L.WARN and "literal colour" in x.message for x in f)


def test_hex_inside_root_is_fine():
    f = L.lint(css=":root{--ink:#123456}\n.a{color:var(--ink)}")
    assert not [x for x in f if "literal colour" in x.message]


def test_pure_black_outside_root_fails():
    f = L.lint(css=".a{background:#000}")
    assert any(x.severity == L.FAIL and "#000" in x.message for x in f)


def test_overflow_hidden_fails():
    f = L.lint(css="body{overflow-x:hidden}")
    assert any(x.severity == L.FAIL and "overflow-x" in x.message for x in f)


def test_focus_without_focus_visible_fails():
    f = L.lint(css="a:focus{outline:none}")
    assert "f04" in ids(f)


def test_focus_visible_alone_is_fine():
    f = L.lint(html="<a href='#'>x</a>", css="a:focus-visible{outline:2px solid red}")
    assert not [x for x in f if x.id == "f04"]


def test_animation_without_reduced_motion_fails():
    f = L.lint(css=".a{animation: spin 1s infinite}")
    assert "f10" in ids(f)


def test_animation_with_reduced_motion_passes():
    f = L.lint(css=".a{animation: spin 1s}\n@media (prefers-reduced-motion: reduce){.a{animation:none}}")
    assert "f10" not in ids(f)


def test_purple_gradient_fails():
    f = L.lint(css=".a{background:linear-gradient(90deg,#7c3aed,#0000ff)}")
    assert "r03" in ids(f)


def test_warm_gradient_passes():
    f = L.lint(css=".a{background:linear-gradient(90deg,#c4707f,#c6a15b)}")
    assert "r03" not in ids(f)


def test_emoji_in_a_button_fails():
    f = L.lint(html="<button>Save \U0001F680</button>")
    assert any(x.id == "f12" and x.severity == L.FAIL for x in f)


def test_emoji_inside_an_svg_does_not_fail():
    f = L.lint(html="<button><svg><path/></svg>Save</button>")
    assert not [x for x in f if x.id == "f12"]


def test_1fr_without_minmax_warns():
    f = L.lint(css=".g{grid-template-columns: 1fr 1fr}")
    assert any("minmax" in x.fix for x in f)


def test_1fr_with_minmax_guard_passes():
    f = L.lint(css=".g{grid-template-columns: minmax(0,1fr) 1fr}")
    assert not [x for x in f if "minmax" in x.fix]


def test_slow_transition_warns():
    f = L.lint(css=".a{transition: opacity 900ms}")
    assert any(x.severity == L.WARN and "900ms" in x.message for x in f)


def test_clean_file_produces_nothing():
    css = (":root{--ink:#e9e7e2;--f:'Instrument Sans'}\n"
           "p{color:var(--ink);font-family:var(--f)}\n"
           "a:focus-visible{outline:2px solid var(--ink)}\n"
           "@media (prefers-reduced-motion: reduce){*{animation:none}}")
    assert L.lint(html="<p>text</p>", css=css) == []


def test_every_finding_has_a_line():
    f = L.lint(css="\n\n.a{transition: all}")
    assert all(x.line >= 1 for x in f)


def test_findings_are_sorted_and_deduplicated():
    css = ".a{transition: all}\n.a{transition: all}"
    f = L.lint(css=css)
    keys = [(x.path, x.line, x.id) for x in f]
    assert keys == sorted(keys)
    assert len(keys) == len(set(keys))
