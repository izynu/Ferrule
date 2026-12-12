"""Verification rules.

Each rule takes a verification context (parsed pages, intent, discovery) and returns
zero or more results. Rules are pure: they read the context and produce findings. The
only I/O is reading files already listed in the context.

Rule ids come from skill/ferrule/references/gates.md, so a finding here and a rule a
human cites are the same thing. A rule with no mechanical implementation is not
pretended to have one; the engine reports it as UNVERIFIED with the reason.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from ferrule.engine import contrast as C  # noqa: E402
from ferrule.engine.proof import RuleResult, PASS, FAIL, UNVERIFIED, NOT_APPLICABLE, SKIPPED


@dataclass
class Page:
    path: str
    html: str
    title: str = ""
    lang: str = ""


@dataclass
class Context:
    """Everything a rule may read.

    `rendered` carries optional evidence from `ferrule.engine.browser`. None means
    the browser never ran. When present it is a dict with these keys, each of which
    may be absent:

        available: bool
            Whether the browser actually ran.
        reason: str
            Why it did not, when `available` is false.
        viewports: dict[str, dict] | list[str]
            Per-viewport probe data (`scrollWidth`, `clientWidth`, `overflowing`,
            `textNodes`, `focusWalk`). `full_report` also lists the viewport names
            here, so either shape is accepted.
        overflow: {"overflow": bool, "detail": tuple | None}
            Worst horizontal overflow; `detail` is (viewport, overflow_px, elements).
        focus: {"measured": bool, "total": int, "count": int,
                "without_focus": list[str]}
            From a real Tab walk; `measured` is false when no stop was found.
        contrast: {"checked": int, "count": int,
                   "failures": [{"text", "ratio", "need", "viewport"}]}
            Text pairs the browser painted, with inherited backgrounds resolved.
        measure: {"paragraphs": [{
                "text": str,              # optional preview
                "font_px": float,         # computed font-size
                "width_px": float,        # content-box width of the text column
                "chars_per_line": float,  # optional, measured from line boxes
                "line_px": float,         # optional, one line box height
            }]}
            Rendered body-text geometry for the reading-measure rules. The probe
            in `browser.py` does not emit it yet, so r05b and r09 stay UNVERIFIED
            until a caller supplies it; the `textNodes[].size` values it does emit
            are a font size with no line box, which is not enough to judge a measure.
        report: dict
            Raw `BrowserReport.as_dict()`, used when the summary keys are absent.

    A rule that reads `rendered` degrades to UNVERIFIED when the evidence it needs
    is absent or empty. No rule reports PASS on missing evidence.
    """

    root: str
    intent: object
    design_system: object
    pages: list[Page] = field(default_factory=list)
    stylesheets: list[tuple[str, str]] = field(default_factory=list)
    rendered: dict | None = None

    def text(self) -> str:
        return "\n".join(p.html for p in self.pages)


# --------------------------------------------------------------------------- helpers

TAG_RE = re.compile(r"<(h[1-6]|p|a|button|label|img|input|span|li|td|th|strong|em|small|code|div|section|main|nav|header|footer)\b([^>]*)>", re.I)
SCRIPT_STYLE = re.compile(r"<(script|style)\b[^>]*>.*?</\1>", re.S | re.I)


def markup(html: str) -> str:
    """HTML with script and style bodies removed.

    Markup read out of a JavaScript template string is not markup yet; counting it
    reported an unlabelled input that only exists inside a render function.
    """
    return SCRIPT_STYLE.sub("", html)
ATTR_RE = re.compile(r"([\w:-]+)\s*=\s*\"([^\"]*)\"|([\w:-]+)\s*=\s*'([^']*)'")
STYLE_BLOCK = re.compile(r"<style[^>]*>(.*?)</style>", re.S | re.I)
INLINE_STYLE = re.compile(r"style\s*=\s*\"([^\"]*)\"", re.I)
HEX = re.compile(r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?\b")
RGBA = re.compile(r"rgba?\(\s*([\d.]+)[ ,]+([\d.]+)[ ,]+([\d.]+)")


def attrs(raw: str) -> dict[str, str]:
    out = {}
    for m in ATTR_RE.finditer(raw):
        if m.group(1):
            out[m.group(1).lower()] = m.group(2)
        elif m.group(3):
            out[m.group(3).lower()] = m.group(4)
    return out


def _colours_in(text: str) -> list[str]:
    found = [m.group(0).lower() for m in HEX.finditer(text)]
    for m in RGBA.finditer(text):
        r, g, b = (int(float(x)) for x in m.groups())
        if 0 <= r <= 255 and 0 <= g <= 255 and 0 <= b <= 255:
            found.append("#%02x%02x%02x" % (r, g, b))
    return found


def _result(rid, title, status, tier, detail="", measured=None, evidence=None):
    return RuleResult(rid, title, status, tier, detail, measured or {}, evidence or [])


# ------------------------------------------------------- rendered evidence helpers
#
# The rendered dict has two shapes in practice: `browser.full_report` returns a
# summary with `overflow`, `focus`, `contrast` and a `viewports` list of names,
# while a caller may hand over a raw `BrowserReport.as_dict()` whose data lives
# under `viewports` as a dict. These helpers accept both, and return None rather
# than a default so a rule can tell "not measured" from "measured clean".


def _rendered(ctx: Context) -> dict:
    r = ctx.rendered
    return r if isinstance(r, dict) else {}


def _viewport_data(ctx: Context) -> dict[str, dict]:
    """Per-viewport probe data, from the summary or the raw report."""
    r = _rendered(ctx)
    vps = r.get("viewports")
    if isinstance(vps, dict):
        return {k: v for k, v in vps.items() if isinstance(v, dict)}
    report = r.get("report")
    if isinstance(report, dict):
        inner = report.get("viewports")
        if isinstance(inner, dict):
            return {k: v for k, v in inner.items() if isinstance(v, dict)}
    return {}


def _viewport_count(ctx: Context) -> int:
    """How many viewports the evidence covers, whether names or data were stored."""
    data = _viewport_data(ctx)
    if data:
        return len(data)
    vps = _rendered(ctx).get("viewports")
    return len(vps) if isinstance(vps, list) else 0


def _overflow_summary(ctx: Context) -> dict | None:
    """Worst-case overflow, or None when no viewport recorded a usable width."""
    r = _rendered(ctx)
    ov = r.get("overflow")
    if isinstance(ov, dict) and "overflow" in ov:
        # A clean summary is only evidence if it covers at least one viewport.
        if ov.get("overflow") or _viewport_count(ctx):
            return ov
        return None
    worst = None
    for name, data in _viewport_data(ctx).items():
        sw, cw = data.get("scrollWidth"), data.get("clientWidth")
        if not isinstance(sw, (int, float)) or not isinstance(cw, (int, float)):
            continue
        over = sw - cw
        if over > 1 and (worst is None or over > worst[1]):
            worst = (name, over, data.get("overflowing") or [])
    if worst is None and not _viewport_data(ctx):
        return None
    return {"overflow": worst is not None, "detail": worst}


def _focus_summary(ctx: Context) -> dict | None:
    """Keyboard-walk result, or None when no walk was taken."""
    r = _rendered(ctx)
    focus = r.get("focus")
    if isinstance(focus, dict) and focus.get("measured"):
        return focus
    total, missing = 0, []
    for name, data in _viewport_data(ctx).items():
        for stop in data.get("focusWalk") or []:
            if not isinstance(stop, dict):
                continue
            total += 1
            if not stop.get("outlineVisible"):
                missing.append(f"{stop.get('tag', '?')}:{stop.get('name', '')}")
    if not total:
        return None
    return {"total": total, "count": len(missing), "without_focus": missing[:10],
            "measured": True}


def _contrast_summary(ctx: Context) -> dict | None:
    """Rendered contrast result, or None when nothing was measured."""
    r = _rendered(ctx)
    c = r.get("contrast")
    if isinstance(c, dict):
        checked = c.get("checked")
        if isinstance(checked, int) and checked > 0:
            return c
    return None


def _measure_rows(ctx: Context) -> list[dict]:
    """Rendered body-text geometry rows, with a characters-per-line figure.

    A row supplies `chars_per_line` directly when the browser counted a line box,
    or is estimated from a rendered font size and column width otherwise. Each row
    records whether its figure was estimated so r09 can refuse to judge one.
    """
    r = _rendered(ctx)
    m = r.get("measure")
    if not isinstance(m, dict):
        return []
    rows = []
    for row in m.get("paragraphs") or []:
        if not isinstance(row, dict):
            continue
        size = row.get("font_px")
        width = row.get("width_px")
        cpl = row.get("chars_per_line")
        estimated = False
        if cpl is None:
            if not isinstance(size, (int, float)) or not isinstance(width, (int, float)) \
                    or size <= 0:
                continue
            # A proportional face averages near 0.5em per character. This is an
            # estimate, so it is flagged and only used when no line box was counted.
            cpl = width / (size * 0.5)
            estimated = True
        if isinstance(cpl, (int, float)) and cpl > 0:
            rows.append({"font_px": size, "width_px": width,
                         "chars_per_line": float(cpl), "estimated": estimated})
    return rows


def _rendered_font_sizes(ctx: Context) -> list[float]:
    """Font sizes the browser reported, when it gave sizes but no line geometry."""
    sizes = []
    m = _rendered(ctx).get("measure")
    if isinstance(m, dict):
        for row in m.get("paragraphs") or []:
            if isinstance(row, dict) and isinstance(row.get("font_px"), (int, float)):
                sizes.append(float(row["font_px"]))
    if sizes:
        return sizes
    for data in _viewport_data(ctx).values():
        for tn in data.get("textNodes") or []:
            if isinstance(tn, dict) and isinstance(tn.get("size"), (int, float)):
                sizes.append(float(tn["size"]))
    return sizes


def _reading_measure(ctx: Context, rid: str, title: str,
                     allow_estimate: bool) -> list[RuleResult]:
    all_rows = _measure_rows(ctx)
    rows = all_rows if allow_estimate else [r for r in all_rows if not r["estimated"]]
    if not rows:
        if all_rows or _rendered_font_sizes(ctx):
            why = ("rendered font sizes present but no line-box width; "
                   "characters per line cannot be computed")
        else:
            why = "needs rendered line boxes; no rendered text geometry"
        return [_result(rid, title, UNVERIFIED, "reflex", why)]
    cpls = [r["chars_per_line"] for r in rows]
    measured = {"paragraphs": len(rows), "min_chars": round(min(cpls), 1),
                "max_chars": round(max(cpls), 1)}
    if any(r["estimated"] for r in rows):
        measured["estimated"] = True
    off = [c for c in cpls if not 45 <= c <= 75]
    if off:
        return [_result(rid, title, FAIL, "reflex",
                        f"{len(off)} paragraph(s) outside 45 to 75 characters "
                        f"(min {min(cpls):.0f}, max {max(cpls):.0f})", measured)]
    return [_result(rid, title, PASS, "reflex", measured=measured)]


# --------------------------------------------------------------------------- rules


def f01_no_fabricated_proof(ctx: Context) -> list[RuleResult]:
    text = ctx.text()
    hits = []
    for pat, label in [
        (r"(?i)trusted by[^.\n]{0,30}\d", "trusted-by count"),
        (r"(?i)(loved|used) by[^.\n]{0,20}(thousands|millions|\d{2,})", "usage claim"),
        (r"(?i)\b\d{1,3}(?:,\d{3})*\+?\s+(customers|users|teams|companies|developers)\b", "counter"),
    ]:
        for m in re.finditer(pat, text):
            hits.append(m.group(0)[:60])
    if hits:
        return [_result("f01", "No fabricated proof", FAIL, "floor",
                        f"{len(hits)} unsourced social-proof claim(s): {'; '.join(hits[:3])}")]
    return [_result("f01", "No fabricated proof", PASS, "floor")]


def f03_contrast(ctx: Context) -> list[RuleResult]:
    """Text contrast, from declared colours first, then from rendered text.

    Only pairs the page actually declares are checked: an element that inherits its
    background cannot be judged from source, so the rendered pairs are used instead.
    When neither source has evidence the rule stays unverified rather than assuming
    the text is legible.
    """
    pairs = []
    for page in ctx.pages:
        for m in INLINE_STYLE.finditer(page.html):
            decl = m.group(1)
            fg = re.search(r"(?:^|;)\s*color\s*:\s*([^;]+)", decl)
            bg = re.search(r"background(?:-color)?\s*:\s*([^;]+)", decl)
            if fg and bg:
                f = _colours_in(fg.group(1))
                b = _colours_in(bg.group(1))
                if f and b:
                    pairs.append((page.path, f[0], b[0]))
    if not pairs:
        r = _contrast_summary(ctx)
        if r is None:
            return [_result("f03", "Body contrast", UNVERIFIED, "floor",
                            "no element declares both colour and background; "
                            "rendered text pairs are absent, so measure in a browser")]
        checked = r.get("checked") or 0
        failures = r.get("failures") or []
        count = r.get("count", len(failures))
        if count:
            worst = failures[0] if failures else {}
            return [_result("f03", "Body contrast", FAIL, "floor",
                            f"{count} rendered pair(s) below threshold",
                            {"worst": worst.get("ratio"), "text": str(worst.get("text", ""))[:40],
                             "pairs": checked})]
        return [_result("f03", "Body contrast", PASS, "floor",
                        measured={"pairs": checked})]
    worst = None
    for path, fg, bg in pairs:
        r = C.wcag_ratio(C.parse_hex(fg), C.parse_hex(bg))
        if worst is None or r < worst[0]:
            worst = (r, path, fg, bg)
    status = PASS if worst[0] >= 4.5 else FAIL
    return [_result("f03", "Body contrast", status, "floor",
                    f"worst pair {worst[2]} on {worst[3]} in {os.path.basename(worst[1])}",
                    {"ratio": round(worst[0], 2)})]


def f06_semantics(ctx: Context) -> list[RuleResult]:
    hits = []
    for page in ctx.pages:
        for m in re.finditer(r"<(div|span)\b([^>]*)onclick=", page.html, re.I):
            hits.append(f"{page.path}: <{m.group(1)} onclick>")
        for m in re.finditer(r"<a\b([^>]*)href=\"#\"[^>]*>", page.html, re.I):
            if "button" in (attrs(m.group(1)).get("role") or ""):
                hits.append(f"{page.path}: anchor styled as button")
    if hits:
        return [_result("f06", "Semantic interactive elements", FAIL, "floor",
                        f"{len(hits)} clickable non-controls: {hits[0]}")]
    return [_result("f06", "Semantic interactive elements", PASS, "floor")]


def f07_labels(ctx: Context) -> list[RuleResult]:
    missing = []
    for page in ctx.pages:
        page_html = markup(page.html)
        label_for = {attrs(m.group(1)).get("for") for m in
                     re.finditer(r"<label\b([^>]*)>", page_html, re.I)}
        for m in re.finditer(r"<input\b([^>]*)>", page_html, re.I):
            a = attrs(m.group(1))
            if a.get("type") in ("hidden", "submit", "button", "reset"):
                continue
            if a.get("aria-label") or a.get("aria-labelledby"):
                continue
            if a.get("id") and a["id"] in label_for:
                continue
            missing.append(f"{page.path}: input#{a.get('id','<no id>')}")
    if missing:
        return [_result("f07", "Form labels", FAIL, "floor",
                        f"{len(missing)} unlabelled input(s): {missing[0]}")]
    return [_result("f07", "Form labels", PASS, "floor")]


def f08_headings(ctx: Context) -> list[RuleResult]:
    issues = []
    for page in ctx.pages:
        levels = [int(m.group(1)) for m in
                  re.finditer(r"<h([1-6])\b", markup(page.html), re.I)]
        h1 = levels.count(1)
        if h1 != 1:
            issues.append(f"{page.path}: {h1} h1 elements")
        prev = 0
        for lvl in levels:
            if prev and lvl > prev + 1:
                issues.append(f"{page.path}: h{prev} to h{lvl}")
                break
            prev = lvl
    if issues:
        return [_result("f08", "Heading order", FAIL, "floor", "; ".join(issues[:3]))]
    return [_result("f08", "Heading order", PASS, "floor")]


def f09_no_hscroll(ctx: Context) -> list[RuleResult]:
    """No horizontal scroll, from the rendered scroll widths across viewports."""
    r = _overflow_summary(ctx)
    if r is None:
        return [_result("f09", "No horizontal scroll", UNVERIFIED, "floor",
                        "needs a rendered page; source alone cannot prove it")]
    if r.get("overflow"):
        detail = r.get("detail")
        where = detail[0] if isinstance(detail, (tuple, list)) and detail else detail
        amount = detail[1] if isinstance(detail, (tuple, list)) and len(detail) > 1 else None
        measured = {"viewport": where}
        if isinstance(amount, (int, float)):
            measured["overflow_px"] = amount
        return [_result("f09", "No horizontal scroll", FAIL, "floor",
                        f"horizontal overflow at {where}", measured)]
    return [_result("f09", "No horizontal scroll", PASS, "floor",
                    measured={"viewports": _viewport_count(ctx)})]


def f10_reduced_motion(ctx: Context) -> list[RuleResult]:
    css = "\n".join(text for _, text in ctx.stylesheets)
    css += "\n".join(m.group(1) for m in STYLE_BLOCK.finditer(ctx.text()))
    if not re.search(r"(animation|transition)\s*:", css):
        return [_result("f10", "Reduced motion", NOT_APPLICABLE, "floor", "no animation declared")]
    if "prefers-reduced-motion" in css:
        return [_result("f10", "Reduced motion", PASS, "floor")]
    return [_result("f10", "Reduced motion", FAIL, "floor",
                    "animation without a prefers-reduced-motion path")]


def f11_placeholder(ctx: Context) -> list[RuleResult]:
    text = ctx.text()
    if re.search(r"(?i)lorem ipsum|dolor sit amet", text):
        return [_result("f11", "No placeholder copy", FAIL, "floor", "lorem ipsum present")]
    return [_result("f11", "No placeholder copy", PASS, "floor")]


def f12_emoji_icons(ctx: Context) -> list[RuleResult]:
    hits = [ch for ch in ctx.text() if "\U0001F300" <= ch <= "\U0001FAFF"]
    if hits:
        return [_result("f12", "No emoji as icons", FAIL, "floor",
                        f"{len(hits)} emoji character(s)")]
    return [_result("f12", "No emoji as icons", PASS, "floor")]


def f13_alt(ctx: Context) -> list[RuleResult]:
    missing = []
    for page in ctx.pages:
        for m in re.finditer(r"<img\b([^>]*)>", markup(page.html), re.I):
            if "alt" not in attrs(m.group(1)):
                missing.append(f"{page.path}: <img> without alt")
    if missing:
        return [_result("f13", "Image alternatives", FAIL, "floor", missing[0])]
    return [_result("f13", "Image alternatives", PASS, "floor")]


def f14_not_colour_alone(ctx: Context) -> list[RuleResult]:
    css = "\n".join(t for _, t in ctx.stylesheets)
    red_only = re.findall(r"\.(?:error|invalid|danger)\b[^{]*\{[^}]*color\s*:", css)
    if red_only and not re.search(r"(aria-invalid|role=\"alert\"|\.error\s*[^{]*\{[^}]*border)", ctx.text() + css):
        return [_result("f14", "Status not by colour alone", UNVERIFIED, "floor",
                        "error styling found; confirm an icon or text channel exists")]
    return [_result("f14", "Status not by colour alone", PASS, "floor")]


def f15_glass_fallback(ctx: Context) -> list[RuleResult]:
    css = "\n".join(t for _, t in ctx.stylesheets)
    css += "\n".join(m.group(1) for m in STYLE_BLOCK.finditer(ctx.text()))
    if "backdrop-filter" not in css:
        return [_result("f15", "Glass fallback", NOT_APPLICABLE, "floor", "no backdrop-filter")]
    has_support = "@supports not" in css
    has_rt = "prefers-reduced-transparency" in css
    if has_support and has_rt:
        return [_result("f15", "Glass fallback", PASS, "floor")]
    missing = [n for n, ok in (("@supports fallback", has_support),
                               ("prefers-reduced-transparency", has_rt)) if not ok]
    return [_result("f15", "Glass fallback", FAIL, "floor", f"missing {', '.join(missing)}")]


def r03_purple_gradient(ctx: Context) -> list[RuleResult]:
    css = "\n".join(t for _, t in ctx.stylesheets)
    css += "\n".join(m.group(1) for m in STYLE_BLOCK.finditer(ctx.text()))
    for m in re.finditer(r"(linear|radial)-gradient\(([^)]*)\)", css):
        body = m.group(2).lower()
        if re.search(r"#(7c3aed|8b5cf6|a855f7|9333ea|6d28d9|7e22ce)|violet|purple|indigo", body):
            return [_result("r03", "No default purple gradient", FAIL, "reflex",
                            "purple or violet gradient used as a design default")]
    return [_result("r03", "No default purple gradient", PASS, "reflex")]


def r04_pill_buttons(ctx: Context) -> list[RuleResult]:
    css = "\n".join(t for _, t in ctx.stylesheets)
    css += "\n".join(m.group(1) for m in STYLE_BLOCK.finditer(ctx.text()))
    if re.search(r"border-radius\s*:\s*9999?px", css) or re.search(r"(width|height)\s*:\s*9999?px", css):
        return [_result("r04", "No default pill geometry", FAIL, "reflex")]
    return [_result("r04", "No default pill geometry", PASS, "reflex")]


def r05_body_size(ctx: Context) -> list[RuleResult]:
    css = "\n".join(t for _, t in ctx.stylesheets)
    css += "\n".join(m.group(1) for m in STYLE_BLOCK.finditer(ctx.text()))
    sizes = re.findall(r"font-size\s*:\s*([\d.]+)px", css)
    if not sizes:
        return [_result("r05", "Body text size", UNVERIFIED, "reflex", "no px font sizes declared")]
    body = [float(s) for s in sizes if 12 <= float(s) <= 24]
    if not body:
        return [_result("r05", "Body text size", SKIPPED, "reflex", "no body-range size found")]
    smallest = min(body)
    if smallest > 18:
        return [_result("r05", "Body text size", FAIL, "reflex",
                        f"body copy at {smallest}px reads as inflated", {"px": smallest})]
    return [_result("r05", "Body text size", PASS, "reflex", measured={"smallest_px": smallest})]


VAR_DEF = re.compile(r"(--[\w-]+)\s*:\s*([^;}{]+)")


def css_vars(css: str) -> dict[str, str]:
    """Declared custom properties, so a token can be resolved to its real value."""
    out = {}
    for m in VAR_DEF.finditer(css):
        out.setdefault(m.group(1), m.group(2).strip())
    return out


def resolve_token(value: str, env: dict[str, str], depth: int = 0) -> str:
    if depth > 6:
        return value
    m = re.fullmatch(r"var\(\s*(--[\w-]+)\s*(?:,\s*([^)]*))?\)", value.strip())
    if not m:
        return value
    name, fallback = m.group(1), m.group(2)
    if name in env:
        return resolve_token(env[name], env, depth + 1)
    return fallback or ""


def r06_font_families(ctx: Context) -> list[RuleResult]:
    css = "\n".join(t for _, t in ctx.stylesheets)
    css += "\n".join(m.group(1) for m in STYLE_BLOCK.finditer(ctx.text()))
    env = css_vars(css)
    families = set()
    for m in re.finditer(r"font-family\s*:\s*([^;}{]+)", css):
        first = m.group(1).split(",")[0].strip().strip("'\"")
        # A token is not a family: resolve it, and if it resolves to nothing usable,
        # skip it rather than counting the token's own name as a typeface.
        first = resolve_token(first, env).split(",")[0].strip().strip("'\"")
        low = first.lower()
        if first and low not in ("inherit", "initial", "unset", "revert", "") and not low.startswith("var("):
            families.add(low)
    limit = ctx.intent.max_font_families
    # A monospace face is a utility for code and numerals, not a voice. typography.md
    # allows "two families plus a utility face", so a mono does not spend the budget.
    mono = {f for f in families if any(
        k in f for k in ("mono", "courier", "consolas", "menlo", "code"))}
    expressive = families - mono
    if len(expressive) > limit:
        return [_result("r06", "Font family budget", FAIL, "reflex",
                        f"{len(expressive)} expressive families "
                        f"({', '.join(sorted(expressive))}), limit {limit} "
                        f"plus one utility face")]
    return [_result("r06", "Font family budget", PASS, "reflex",
                    measured={"expressive": len(expressive), "utility": len(mono),
                              "limit": limit})]


def r08_spacing_scale(ctx: Context) -> list[RuleResult]:
    css = "\n".join(t for _, t in ctx.stylesheets)
    css += "\n".join(m.group(1) for m in STYLE_BLOCK.finditer(ctx.text()))
    values = set()
    for m in re.finditer(r"(?:padding|margin|gap)[a-z-]*\s*:\s*([^;}{]+)", css):
        # A value inside clamp(), calc() or min() is a computed expression, not a
        # scale step: its bounds are deliberately fluid and cannot be off-scale.
        expr = re.sub(r"(clamp|calc|min|max)\([^)]*\)", " ", m.group(1))
        for num in re.findall(r"([\d.]+)px", expr):
            v = float(num)
            # Values under 4px are hairlines and optical tweaks, not scale steps:
            # a 1px inset shadow or a 2px nudge is not an off-scale spacing decision.
            if v >= 4:
                values.add(v)
    off = sorted(v for v in values if v and abs(v % 4) > 0.01)
    if len(off) > 3:
        return [_result("r08", "Spacing scale", FAIL, "reflex",
                        f"{len(off)} off-scale values: {', '.join(f'{v:g}px' for v in off[:5])}")]
    return [_result("r08", "Spacing scale", PASS, "reflex", measured={"off_scale": len(off)})]


def r11_motion_purpose(ctx: Context) -> list[RuleResult]:
    text = ctx.text()
    if re.search(r"cursor\s*:\s*url\(", text):
        return [_result("r11", "Motion restraint", FAIL, "reflex", "custom cursor")]
    css = "\n".join(t for _, t in ctx.stylesheets)
    if re.search(r"scroll-behavior\s*:\s*smooth", css + text) and "prefers-reduced-motion" not in css:
        return [_result("r11", "Motion restraint", FAIL, "reflex",
                        "smooth scroll without a reduced-motion guard")]
    return [_result("r11", "Motion restraint", PASS, "reflex")]


def r18_chroma(ctx: Context) -> list[RuleResult]:
    css = "\n".join(t for _, t in ctx.stylesheets)
    css += "\n".join(m.group(1) for m in STYLE_BLOCK.finditer(ctx.text()))
    oklch = re.findall(r"oklch\(\s*([\d.]+%?)\s+([\d.]+)\s+([\d.]+)", css)
    over = []
    for L, Cc, H in oklch:
        l = float(L.rstrip("%")) / (100 if L.endswith("%") else 1)
        c = float(Cc)
        if 0.55 <= l <= 0.75 and c > 0.16:
            over.append(f"oklch({L} {C} {H})")
    if over:
        return [_result("r18", "UI chroma budget", FAIL, "reflex",
                        f"{len(over)} colour(s) above 0.16: {', '.join(over[:3])}")]
    return [_result("r18", "UI chroma budget", PASS if oklch else NOT_APPLICABLE, "reflex")]


def r05b_reading_measure(ctx: Context) -> list[RuleResult]:
    """Reading measure, from rendered line boxes when the browser measured them.

    A width divided by the font size is an estimate, so it may only narrow a
    verdict when no line box was counted.
    """
    return _reading_measure(ctx, "r05b", "Reading measure", allow_estimate=True)


def r09_measure(ctx: Context) -> list[RuleResult]:
    """Measure 45 to 75 characters, from a measured line box only.

    This is the stricter of the two: an estimated character count is not enough
    evidence to report PASS or FAIL, so it stays unverified and says so.
    """
    return _reading_measure(ctx, "r09", "Measure 45 to 75ch", allow_estimate=False)


# Rules with no mechanical implementation. They are reported, never faked.
MANUAL_RULES = {
    "r01": ("One visual direction", "reflex", "requires design judgement across the whole surface"),
    "r02": ("Material budget", "reflex", "requires identifying which materials are expressive"),
    "r07": ("State matrix", "reflex", "requires interacting with each control"),
    "r10": ("Dark mode derived", "reflex", "requires comparing both themes"),
    "r13": ("Font license verified", "reflex", "requires reading the foundry license"),
    "r14": ("Text spacing overrides", "reflex", "needs the text-spacing bookmarklet or 1.4.12 check"),
    "r15": ("Host tokens reused", "reflex", "requires knowing the host system's intent"),
    "r16": ("Real icon set", "reflex", "requires inspecting the icon source"),
    "r17": ("Empty, loading and error states", "reflex", "requires triggering each state"),
    "r19": ("Four glass fallbacks", "reflex", "partially mechanical; f15 covers support and transparency"),
    "r20": ("No em dashes in UI copy", "reflex", "mechanical in the audit command, not the page scan"),
    "f05": ("No hover-only affordance", "floor", "requires pointer and keyboard comparison"),
    "s01": ("Optical size compensation", "finish", "requires font metrics for the paired faces"),
    "s02": ("Tabular numerals", "finish", "requires a rendered numeric column"),
}


def f04_keyboard(ctx: Context) -> list[RuleResult]:
    """Keyboard operable, judged from a real Tab walk.

    A programmatic .focus() never matches :focus-visible, so only the walk counts.
    Every focus stop must have a visible outline; no walk means no verdict.
    """
    focus = _focus_summary(ctx)
    if focus is None:
        return [_result("f04", "Keyboard operable", UNVERIFIED, "floor",
                        "needs a keyboard walk; source alone cannot prove it")]
    total = focus.get("total") or 0
    missing = focus.get("count") or 0
    if not total:
        return [_result("f04", "Keyboard operable", UNVERIFIED, "floor",
                        "keyboard walk reached no focusable stop")]
    if missing:
        without = focus.get("without_focus") or []
        first = without[0] if without else ""
        return [_result("f04", "Keyboard operable", FAIL, "floor",
                        f"{missing} of {total} focus stop(s) without a visible indicator"
                        + (f": {first}" if first else ""),
                        {"stops": total, "missing": missing})]
    return [_result("f04", "Keyboard operable", PASS, "floor",
                    measured={"stops": total})]



RULES = [
    ("f01", f01_no_fabricated_proof), ("f03", f03_contrast), ("f04", f04_keyboard),
    ("f06", f06_semantics),
    ("f07", f07_labels), ("f08", f08_headings), ("f09", f09_no_hscroll),
    ("f10", f10_reduced_motion), ("f11", f11_placeholder), ("f12", f12_emoji_icons),
    ("f13", f13_alt), ("f14", f14_not_colour_alone), ("f15", f15_glass_fallback),
    ("r03", r03_purple_gradient), ("r04", r04_pill_buttons), ("r05", r05_body_size),
    ("r05b", r05b_reading_measure), ("r09", r09_measure),
    ("r06", r06_font_families), ("r08", r08_spacing_scale), ("r11", r11_motion_purpose),
    ("r18", r18_chroma),
]

FLOOR_IDS = {"f01", "f03", "f06", "f07", "f08", "f09", "f11", "f12", "f13", "f15"}


def run_all(ctx: Context, include_manual: bool = True) -> list[RuleResult]:
    # The extra rules live in their own module so the core list stays readable; both
    # sets obey the same contract and are merged here.
    from . import rules_extra
    results = []
    for rid, fn in list(RULES) + list(rules_extra.EXTRA_RULES):
        try:
            results.extend(fn(ctx))
        except Exception as exc:  # a rule must never take the run down
            results.append(_result(rid, rid, UNVERIFIED, "floor",
                                   f"rule crashed: {type(exc).__name__}: {exc}"))
    if include_manual:
        for rid, (title, tier, why) in MANUAL_RULES.items():
            results.append(_result(rid, title, UNVERIFIED, tier,
                                   f"not machine-checkable here: {why}"))
    return results


def by_id(results: list[RuleResult]) -> dict[str, RuleResult]:
    return {r.id: r for r in results}


def failing(results: list[RuleResult]) -> list[RuleResult]:
    return [r for r in results if r.status == FAIL]
