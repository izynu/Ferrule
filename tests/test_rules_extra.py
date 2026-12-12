"""Tests for the rules adopted from the web interface guidelines.

Each test plants the defect the rule exists to find, and a companion test proves the
rule stays quiet on correct markup. A rule that cannot fail is not a check.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ferrule.engine import intent as I
from ferrule.engine import rules, rules_extra as X


def ctx(html="", css=""):
    return rules.Context(
        root=".", intent=I.Intent(I.default()), design_system=None,
        pages=[rules.Page("p.html", html)],
        stylesheets=[("s.css", css)] if css else [])


def one(fn, html="", css=""):
    return fn(ctx(html, css))[0]


# ------------------------------------------------------------------ links

def test_script_navigation_fails():
    r = one(X.f16_links_are_links, "<h1>x</h1><button onclick=\"location.href='/a'\">Go</button>")
    assert r.status == "FAIL"


def test_a_real_link_passes():
    r = one(X.f16_links_are_links, '<h1>x</h1><a href="/a">Go</a>')
    assert r.status == "PASS"


def test_a_button_with_a_role_of_link_passes():
    r = one(X.f16_links_are_links,
            '<h1>x</h1><button role="link" onclick="location.href=\'/a\'">Go</button>')
    assert r.status == "PASS"


# ------------------------------------------------------------------ mobile input

def test_small_field_font_fails():
    r = one(X.f17_mobile_input_size, "<h1>x</h1>", "input{font-size:14px}")
    assert r.status == "FAIL"


def test_sixteen_px_field_passes():
    r = one(X.f17_mobile_input_size, "<h1>x</h1>", "input{font-size:16px}")
    assert r.status == "PASS"


def test_rem_field_is_converted_before_comparing():
    r = one(X.f17_mobile_input_size, "<h1>x</h1>", "input{font-size:0.75rem}")
    assert r.status == "FAIL"


# ------------------------------------------------------------------ zoom

def test_maximum_scale_one_fails():
    r = one(X.f18_zoom_allowed,
            '<html><head><meta name="viewport" content="width=device-width, maximum-scale=1"></head></html>')
    assert r.status == "FAIL"


def test_user_scalable_no_fails():
    r = one(X.f18_zoom_allowed,
            '<html><head><meta name="viewport" content="width=device-width, user-scalable=no"></head></html>')
    assert r.status == "FAIL"


def test_a_plain_viewport_passes():
    r = one(X.f18_zoom_allowed, '<html><head><meta name="viewport" content="width=device-width, initial-scale=1"></head></html>')
    assert r.status == "PASS"


# ------------------------------------------------------------------ identity

def test_missing_title_fails():
    assert one(X.f19_title, "<html><body><h1>x</h1></body></html>").status == "FAIL"


def test_title_passes():
    assert one(X.f19_title, "<html><head><title>A</title></head></html>").status == "PASS"


def test_missing_lang_fails():
    assert one(X.f20_lang, "<html><body><h1>x</h1></body></html>").status == "FAIL"


def test_lang_passes():
    assert one(X.f20_lang, '<html lang="en"><body></body></html>').status == "PASS"


# ------------------------------------------------------------------ paste

def test_blocked_paste_fails():
    r = one(X.f21_paste_allowed,
            '<html><body><input onpaste="return false"></body></html>')
    assert r.status == "FAIL"


def test_normal_paste_passes():
    assert one(X.f21_paste_allowed, "<html><body><input></body></html>").status == "PASS"


# ------------------------------------------------------------------ destructive

def test_delete_without_dialog_is_unverified_not_pass():
    r = one(X.f22_destructive_confirmed,
            '<html><body><button type="submit" value="Delete account">Delete</button></body></html>')
    assert r.status == "UNVERIFIED"


def test_delete_with_a_dialog_passes():
    r = one(X.f22_destructive_confirmed,
            '<html><body><button type="submit" value="Delete">x</button>'
            '<dialog>confirm?</dialog></body></html>')
    assert r.status == "PASS"


# ------------------------------------------------------------------ icons

def test_unnamed_icon_button_fails():
    r = one(X.f23_icon_labels, "<html><body><button><svg><path/></svg></button></body></html>")
    assert r.status == "FAIL"


def test_named_icon_button_passes():
    r = one(X.f23_icon_labels,
            '<html><body><button aria-label="Close"><svg><path/></svg></button></body></html>')
    assert r.status == "PASS"


def test_icon_inside_a_labelled_button_passes():
    r = one(X.f23_icon_labels, "<html><body><button><svg></svg>Save</button></body></html>")
    assert r.status == "PASS"


# ------------------------------------------------------------------ typography

def test_straight_quotes_in_prose_fail():
    # A quotation mark set straight, not the apostrophe in a contraction.
    r = one(X.r21_typographic_quotes,
            "<html><body><p>He called it 'the template look' and meant it</p></body></html>")
    assert r.status == "FAIL"


def test_apostrophes_in_prose_are_not_quotes():
    r = one(X.r21_typographic_quotes,
            "<html><body><p>Don't ship the product's default; it's wrong</p></body></html>")
    assert r.status == "PASS"


def test_curly_quotes_pass():
    r = one(X.r21_typographic_quotes,
            "<html><body><p>Don’t ship it, it’s wrong</p></body></html>")
    assert r.status == "PASS"


def test_quotes_inside_attributes_are_not_prose():
    r = one(X.r21_typographic_quotes, '<html><body><p class="don\'t">x</p></body></html>')
    assert r.status == "PASS"


# ------------------------------------------------------------------ tabular

def test_tables_without_tabular_numerals_fail():
    r = one(X.r22_tabular_numbers, "<html><body><table><tr><td>1</td></tr></table></body></html>")
    assert r.status == "FAIL"


def test_tables_with_tabular_numerals_pass():
    r = one(X.r22_tabular_numbers,
            "<html><body><table><tr><td>1</td></tr></table></body></html>",
            "td{font-variant-numeric:tabular-nums}")
    assert r.status == "PASS"


def test_no_tables_is_not_applicable():
    r = one(X.r22_tabular_numbers, "<html><body><p>x</p></body></html>")
    assert r.status == "NOT_APPLICABLE"


# ------------------------------------------------------------------ integration

def test_extra_rules_are_in_the_run():
    ids = {r.id for r in rules.run_all(ctx("<html lang='en'><title>x</title>"), include_manual=False)}
    for rid in ("f16", "f17", "f18", "f19", "f20", "f21", "f22", "f23", "r21", "r22"):
        assert rid in ids, rid


def test_every_extra_rule_returns_a_status():
    for rid, fn in X.EXTRA_RULES:
        r = fn(ctx("<html lang='en'><title>x</title><body><h1>a</h1></body></html>"))[0]
        assert r.status in ("PASS", "FAIL", "UNVERIFIED", "NOT_APPLICABLE", "SKIPPED"), rid
