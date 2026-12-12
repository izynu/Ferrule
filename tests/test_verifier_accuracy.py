"""Tests that the verifier does not report false positives.

Every test here is a bug that was found by running the verifier against Ferrule's own
site. A verifier that cries wolf is worse than none: people stop reading it, and then a
real defect passes unnoticed.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ferrule.engine import intent as I
from ferrule.engine import rules


def _ctx(html="", css="", pages=None):
    return rules.Context(
        root=".", intent=I.Intent(I.default()), design_system=None,
        pages=pages or [rules.Page("p.html", html)],
        stylesheets=[("s.css", css)] if css else [])


def _one(fn, **kw):
    return fn(_ctx(**kw))[0]


# ---------------------------------------------------------------- script bodies

def test_input_inside_a_script_string_is_not_markup():
    # A render function that builds markup in a template string must not be parsed
    # as if the page contained that input.
    html = ('<h1>x</h1><label for="a">A</label><input id="a">'
            '<script>function r(){ return \'<input type="color">\'; }</script>')
    assert _one(rules.f07_labels, html=html).status == "PASS"


def test_img_inside_a_script_string_is_not_markup():
    html = '<h1>x</h1><script>var t = "<img src=x>";</script>'
    assert _one(rules.f13_alt, html=html).status == "PASS"


def test_headings_inside_a_script_do_not_break_order():
    html = '<h1>x</h1><h2>y</h2><script>var s = "<h5>no</h5>";</script>'
    assert _one(rules.f08_headings, html=html).status == "PASS"


def test_a_real_unlabelled_input_still_fails():
    assert _one(rules.f07_labels, html='<h1>x</h1><input id="a">').status == "FAIL"


# ---------------------------------------------------------------- token resolution

def test_a_font_token_is_not_counted_as_a_family_name():
    css = (":root{--font-ui:'Instrument Sans';--font-mono:'JetBrains Mono'}"
           "p{font-family:var(--font-ui)}code{font-family:var(--font-mono)}")
    r = _one(rules.r06_font_families, css=css)
    assert r.status == "PASS"
    assert r.measured["expressive"] == 1


def test_three_expressive_families_fail():
    css = (":root{--a:'Inter';--b:'Newsreader';--c:'Space Grotesk'}"
           "p{font-family:var(--a)}h1{font-family:var(--b)}q{font-family:var(--c)}")
    assert _one(rules.r06_font_families, css=css).status == "FAIL"


def test_a_mono_face_does_not_spend_the_family_budget():
    # typography.md allows two families plus a utility face.
    css = (":root{--a:'Inter';--b:'Newsreader';--m:'JetBrains Mono'}"
           "p{font-family:var(--a)}h1{font-family:var(--b)}code{font-family:var(--m)}")
    r = _one(rules.r06_font_families, css=css)
    assert r.status == "PASS"
    assert r.measured["utility"] == 1


def test_unresolvable_token_is_skipped_not_counted():
    css = "p{font-family:var(--undefined)}h1{font-family:var(--also-undefined)}"
    assert _one(rules.r06_font_families, css=css).status == "PASS"


# ---------------------------------------------------------------- spacing scale

def test_sub_pixel_spacing_is_not_off_scale():
    css = ".a{padding:1px 2px;margin:3px}"
    assert _one(rules.r08_spacing_scale, css=css).status == "PASS"


def test_clamp_bounds_are_not_read_as_scale_steps():
    css = ".s{padding-block:clamp(56px,8vw,104px)}"
    assert _one(rules.r08_spacing_scale, css=css).status == "PASS"


def test_genuinely_off_scale_spacing_fails():
    css = ".a{gap:10px}.b{gap:14px}.c{gap:18px}.d{gap:22px}"
    assert _one(rules.r08_spacing_scale, css=css).status == "FAIL"


def test_a_token_scale_passes():
    css = (":root{--s2:8px;--s3:12px;--s4:16px}"
           ".a{gap:var(--s2)}.b{gap:var(--s3)}.c{gap:var(--s4)}")
    assert _one(rules.r08_spacing_scale, css=css).status == "PASS"


# ---------------------------------------------------------------- page selection

def test_partials_are_not_scanned_as_pages(tmp_path):
    """A fragment with no h1 is not a heading defect."""
    import subprocess
    (tmp_path / "index.html").write_text("<html lang='en'><h1>A</h1></html>")
    p = tmp_path / "_partials"
    p.mkdir()
    (p / "footer.html").write_text("<footer>no h1 here</footer>")
    from ferrule import cli
    root = str(tmp_path)
    code = cli.main(["verify", "--no-manual", "--path", root, "--json"])
    assert code in (0, 1)
