"""Tests for the deterministic engine.

Every test asserts a property the documentation claims, so a change that breaks the
claim breaks the build. Reference values come from published standards, not from this
implementation's output.
"""

import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ferrule.engine import contrast as C          # noqa: E402
from ferrule.engine import intent as I           # noqa: E402
from ferrule.engine import discovery, rules      # noqa: E402


# ----------------------------------------------------------------- colour


def test_black_on_white_is_21():
    assert round(C.wcag_ratio(C.parse_hex("#000000"), C.parse_hex("#ffffff")), 2) == 21.0


def test_white_on_black_is_21_symmetric():
    assert round(C.wcag_ratio(C.parse_hex("#ffffff"), C.parse_hex("#000000")), 2) == 21.0


def test_apca_magnitude_matches_published():
    # APCA-W3 puts black on white at about Lc 106 to 111 depending on the constant set;
    # this implementation lands at 111.3 and must stay within 2 of the reference.
    lc = C.apca(C.parse_hex("#000000"), C.parse_hex("#ffffff"))
    assert 104 <= lc <= 113
    assert lc > 0  # dark text on light is positive


def test_apca_is_signed():
    assert C.apca(C.parse_hex("#ffffff"), C.parse_hex("#000000")) < 0


def test_oklab_round_trips():
    for hexv in ("#c4707f", "#0a0b0f", "#ffffff", "#000000", "#8fa9c9"):
        assert C.oklch_to_hex(*C.hex_to_oklch(hexv)) == hexv


def test_ramp_is_monotonic_in_lightness():
    L, Cc, H = C.hex_to_oklch("#c4707f")
    ramp = C.build_ramp(H, 0.13)
    ls = [ramp[k][0] for k in ("50", "100", "200", "300", "400", "500",
                               "600", "700", "800", "900", "950")]
    assert ls == sorted(ls, reverse=True)


def test_gamut_clamp_keeps_colours_displayable():
    for hue in (9, 82, 195, 254):
        for l in (0.55, 0.65, 0.75):
            c = C.clamp_chroma(l, 0.3, hue)
            rgb = C.oklch_to_linear(l, c, hue)
            assert all(-0.001 <= v <= 1.001 for v in rgb), (hue, l, c, rgb)


def test_gold_has_a_lower_ceiling_than_rose():
    gold = C.clamp_chroma(0.55, 0.4, 85)
    rose = C.clamp_chroma(0.55, 0.4, 9)
    assert gold < rose
    assert 0.10 < gold < 0.12


# ----------------------------------------------------------------- intent


def test_default_intent_is_valid():
    issues = I.validate(I.Intent(I.default()))
    assert not I.errors(issues)


def test_unknown_direction_is_an_error():
    d = I.default()
    d["identity"]["direction"] = "vibes"
    errs = I.errors(I.validate(I.Intent(d)))
    assert any(e.path == "identity.direction" for e in errs)


def test_missing_section_is_an_error():
    d = I.default()
    del d["accessibility"]
    errs = I.errors(I.validate(I.Intent(d)))
    assert any(e.path == "accessibility" for e in errs)


def test_short_waiver_reason_is_rejected():
    d = I.default()
    d["exceptions"] = [{"rule": "f12", "reason": "ok"}]
    errs = I.errors(I.validate(I.Intent(d)))
    assert any("exceptions[0].reason" in e.path for e in errs)


def test_fingerprint_changes_with_content():
    a = I.Intent(I.default("a"))
    b = I.Intent(I.default("a"))
    c = I.Intent(I.default("b"))
    assert a.fingerprint() == b.fingerprint()
    assert a.fingerprint() != c.fingerprint()


def test_diff_finds_nested_change():
    a = I.default()
    b = I.default()
    b["identity"]["density"] = "compact"
    changes = I.diff(a, b)
    assert any(c["path"] == "identity.density" for c in changes)


def test_intent_round_trips_through_yaml():
    root = tempfile.mkdtemp()
    path = os.path.join(root, "intent.yaml")
    d = I.default("roundtrip")
    I.write(path, d)
    back = I.load(path)
    assert back.data["project"]["name"] == "roundtrip"
    assert back.direction == "minimalism"


# ----------------------------------------------------------------- rules


def _ctx(html, css="", root=None):
    root = root or tempfile.mkdtemp()
    page = rules.Page(os.path.join(root, "index.html"), html)
    return rules.Context(root=root, intent=I.Intent(I.default()), design_system=None,
                         pages=[page], stylesheets=[("style.css", css)] if css else [])


def _by(results):
    return {r.id: r for r in results}


def test_placeholder_copy_fails():
    r = _by(rules.run_all(_ctx("<h1>x</h1><p>Lorem ipsum dolor sit</p>"), include_manual=False))
    assert r["f11"].status == "FAIL"


def test_heading_skip_fails():
    r = _by(rules.run_all(_ctx("<h1>a</h1><h3>b</h3>"), include_manual=False))
    assert r["f08"].status == "FAIL"


def test_single_h1_passes():
    r = _by(rules.run_all(_ctx("<h1>a</h1><h2>b</h2>"), include_manual=False))
    assert r["f08"].status == "PASS"


def test_unlabelled_input_fails():
    r = _by(rules.run_all(_ctx('<h1>a</h1><input id="x">'), include_manual=False))
    assert r["f07"].status == "FAIL"


def test_labelled_input_passes():
    r = _by(rules.run_all(_ctx('<h1>a</h1><label for="x">X</label><input id="x">'),
                          include_manual=False))
    assert r["f07"].status == "PASS"


def test_img_without_alt_fails():
    r = _by(rules.run_all(_ctx('<h1>a</h1><img src="x.png">'), include_manual=False))
    assert r["f13"].status == "FAIL"


def test_purple_gradient_fails():
    r = _by(rules.run_all(_ctx("<h1>a</h1>", ".x{background:linear-gradient(90deg,#7c3aed,#000)}"),
                          include_manual=False))
    assert r["r03"].status == "FAIL"


def test_pill_geometry_fails():
    r = _by(rules.run_all(_ctx("<h1>a</h1>", ".b{border-radius:999px}"), include_manual=False))
    assert r["r04"].status == "FAIL"


def test_animation_without_reduced_motion_fails():
    r = _by(rules.run_all(_ctx("<h1>a</h1>", ".x{animation:spin 1s linear infinite}"),
                          include_manual=False))
    assert r["f10"].status == "FAIL"


def test_reduced_motion_guard_passes():
    css = ".x{animation:spin 1s}@media (prefers-reduced-motion: reduce){.x{animation:none}}"
    r = _by(rules.run_all(_ctx("<h1>a</h1>", css), include_manual=False))
    assert r["f10"].status == "PASS"


def test_horizontal_scroll_is_unverified_not_pass():
    r = _by(rules.run_all(_ctx("<h1>a</h1>"), include_manual=False))
    assert r["f09"].status == "UNVERIFIED"


def test_manual_rules_are_never_reported_as_pass():
    results = rules.run_all(_ctx("<h1>a</h1>"), include_manual=True)
    for rid in ("f04", "f05", "r01", "r07"):
        assert _by(results)[rid].status == "UNVERIFIED"


def test_a_crashing_rule_does_not_take_the_run_down():
    ctx = _ctx("<h1>a</h1>")
    ctx.pages = None  # type: ignore
    results = rules.run_all(ctx, include_manual=False)
    assert results
    assert all(r.status in ("UNVERIFIED", "NOT_APPLICABLE", "PASS", "FAIL", "SKIPPED")
               for r in results)


# ----------------------------------------------------------------- discovery


def test_discovery_reads_tokens_and_breakpoints():
    root = tempfile.mkdtemp()
    os.makedirs(os.path.join(root, "src"))
    open(os.path.join(root, "src", "theme.css"), "w").write(
        ":root{--c-bg:#0a0b0f;--c-text:#e9e7e2}"
        "@media (min-width: 640px){.a{color:#c4707f}}")
    ds = discovery.discover(root)
    assert "--c-bg" in ds.tokens
    assert ds.tokens["--c-bg"] == "#0a0b0f"
    assert "640px" in ds.breakpoints


def test_discovery_detects_duplicate_token_values():
    root = tempfile.mkdtemp()
    open(os.path.join(root, "a.css"), "w").write(":root{--a:#ffffff;--b:#ffffff}")
    ds = discovery.discover(root)
    kinds = [f.kind for f in ds.findings]
    assert "duplicate-token-value" in kinds
