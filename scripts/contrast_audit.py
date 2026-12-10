#!/usr/bin/env python3
"""Contrast audit for a rendered page or stylesheet.

Reads HTML/CSS, resolves the effective foreground and background of text nodes well
enough to catch the common failures, and computes WCAG 2.2 and APCA for each pair.

WHAT IT RESOLVES:
  - inline style attributes and <style> blocks
  - stylesheet links in the same directory
  - simple class and element selectors, and :root variables referenced by var()
  - inheritance of color down the tree
  - body and html background, falling back to white

WHAT IT DOES NOT DO:
  - cascade order, specificity beyond simple selectors, media queries, or @supports
  - background images, gradients, glass, or opacity stacks
  - computed styles from a browser

For a real page, open it in a browser and measure the computed style. This tool is for
catching the obvious failures before that, and it says what it skipped.

    python3 scripts/contrast_audit.py page.html
    python3 scripts/contrast_audit.py page.html --json
    python3 scripts/contrast_audit.py styles.css

Exit codes: 0 every pair meets its threshold, 1 a pair failed, 2 cannot read input.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import decide  # noqa: E402

NAMED = {
    "black": "#000000", "white": "#ffffff", "transparent": None,
    "red": "#ff0000", "green": "#008000", "blue": "#0000ff",
    "gray": "#808080", "grey": "#808080", "silver": "#c0c0c0",
    "maroon": "#800000", "navy": "#000080", "teal": "#008080",
    "olive": "#808000", "lime": "#00ff00", "aqua": "#00ffff",
    "fuchsia": "#ff00ff", "yellow": "#ffff00", "purple": "#800080",
}

TAG_RE = re.compile(r"<([a-zA-Z][\w-]*)([^>]*)>")
ATTR_RE = re.compile(r"([\w:-]+)\s*=\s*(\"([^\"]*)\"|'([^']*)')")


def color_value(raw: str, vars_: dict[str, str]) -> str | None:
    v = raw.strip().lower().rstrip(";")
    v = re.sub(r"\s*!important\s*$", "", v)
    if v in NAMED:
        return NAMED[v]
    m = re.fullmatch(r"var\(\s*(--[\w-]+)\s*(?:,\s*([^)]+))?\)", v)
    if m:
        name = m.group(1)
        if name in vars_:
            return color_value(vars_[name], {})
        return color_value(m.group(2), vars_) if m.group(2) else None
    if v.startswith("#"):
        return v if re.fullmatch(r"#[0-9a-f]{3}|#[0-9a-f]{6,8}", v) else None
    m = re.fullmatch(r"rgba?\(([^)]+)\)", v)
    if m:
        parts = [p.strip() for p in re.split(r"[,\s/]+", m.group(1)) if p.strip()]
        if len(parts) >= 3:
            def ch(p):
                return float(p[:-1]) * 2.55 if p.endswith("%") else float(p)
            rgb = [max(0.0, min(255.0, ch(p))) for p in parts[:3]]
            alpha = 1.0
            if len(parts) >= 4:
                alpha = float(parts[3][:-1]) / 100 if parts[3].endswith("%") else float(parts[3])
            if alpha < 0.999:
                return f"alpha:{alpha}:{'#%02x%02x%02x' % tuple(int(c) for c in rgb)}"
            return "#%02x%02x%02x" % tuple(int(c) for c in rgb)
    return None


def parse_decls(block: str) -> dict[str, str]:
    out = {}
    for decl in block.split(";"):
        if ":" not in decl:
            continue
        k, v = decl.split(":", 1)
        out[k.strip().lower()] = v.strip()
    return out


def load_css(html_path: str, html: str) -> list[tuple[str, dict[str, str]]]:
    """Return (selector, declarations) in source order."""
    sheets: list[str] = re.findall(r"<style[^>]*>(.*?)</style>", html, re.S | re.I)
    for m in re.findall(r"<link[^>]+rel=[\"']stylesheet[\"'][^>]*>", html, re.I):
        attrs = dict((a[0], a[2] or a[3]) for a in ATTR_RE.findall(m))
        href = attrs.get("href")
        if href and not href.startswith(("http://", "https://", "//")):
            p = os.path.join(os.path.dirname(os.path.abspath(html_path)), href)
            if os.path.exists(p):
                sheets.append(open(p, encoding="utf-8", errors="replace").read())
    rules: list[tuple[str, dict[str, str]]] = []
    for sheet in sheets:
        sheet = re.sub(r"/\*.*?\*/", "", sheet, flags=re.S)
        for sel, body in re.findall(r"([^{}@]+)\{([^{}]*)\}", sheet):
            rules.append((sel.strip(), parse_decls(body)))
    return rules


def collect_vars(rules) -> dict[str, str]:
    vars_: dict[str, str] = {}
    for sel, decl in rules:
        if ":root" in sel or "html" in sel.split(","):
            for k, v in decl.items():
                if k.startswith("--"):
                    vars_[k] = v
    return vars_


def color_from(decl: dict[str, str], vars_: dict[str, str]) -> str | None:
    if "color" in decl:
        return color_value(decl["color"], vars_)
    return None


def background_from(decl: dict[str, str], vars_: dict[str, str]) -> str | None:
    if "background" in decl:
        v = decl["background"]
        m = re.search(r"(#[0-9a-f]{3,8}|rgba?\([^)]*\)|\bvar\([^)]*\)|\b[a-z]+\b)\s*$", v.strip())
        if m:
            c = color_value(m.group(1), vars_)
            if c:
                return c
    for key in ("background-color", "background"):
        if key in decl:
            c = color_value(decl[key], vars_)
            if c:
                return c
    return None


def selector_matches(sel: str, tag: str, classes: set[str], ident: str | None) -> bool:
    sel = sel.strip()
    if not sel or sel.startswith("@") or ":" in sel.split(" ")[0].replace(":root", ""):
        if ":root" not in sel:
            return False
    for part in sel.split(","):
        part = part.strip()
        if not part:
            continue
        if part.startswith(":root") or part in ("html", "body"):
            if tag in ("html", "body"):
                return True
        m = re.fullmatch(r"([a-zA-Z][\w-]*)?((?:[.#][\w-]+)*)", part)
        if not m:
            continue
        want_tag = m.group(1)
        if want_tag and want_tag.lower() != tag.lower():
            continue
        rest = re.findall(r"([.#])([\w-]+)", m.group(2) or "")
        ok = True
        for kind, name in rest:
            if kind == "." and name not in classes:
                ok = False
            if kind == "#" and name != ident:
                ok = False
        if ok and (rest or want_tag):
            return True
    return False


def font_size_px(decl: dict[str, str]) -> float | None:
    v = decl.get("font-size")
    if not v:
        return None
    m = re.fullmatch(r"([\d.]+)\s*(px|rem|em)?", v.strip())
    if not m:
        return None
    n = float(m.group(1))
    unit = m.group(2) or "px"
    return n * 16 if unit in ("rem", "em") else n


def parse_style_attr(raw: str, vars_: dict[str, str]) -> dict[str, str]:
    return parse_decls(raw.replace("\n", " "))


def audit(path: str) -> tuple[list[dict], list[str]]:
    html = open(path, encoding="utf-8", errors="replace").read()
    rules = load_css(path, html)
    vars_ = collect_vars(rules)
    is_css = path.endswith(".css")

    skipped: list[str] = []
    pairs: list[dict] = []

    if is_css:
        for sel, decl in rules:
            fg = color_from(decl, vars_)
            if not fg:
                continue
            bg = background_from(decl, vars_)
            if not bg:
                continue
            pairs.append(measure(sel, fg, bg, font_size_px(decl)))
        return pairs, ["CSS mode compares each rule against its own background only; use an HTML file for inheritance."]

    # HTML: track a color stack through the tag stream.
    default_bg = "#ffffff"
    body_bg = None
    for sel, decl in rules:
        if "body" in sel.split(",") or "html" in sel.split(","):
            b = background_from(decl, vars_)
            if b:
                body_bg = b
    if body_bg:
        default_bg = body_bg
    else:
        skipped.append("no body background found; assuming white")
    if re.search(r"background-image|linear-gradient|radial-gradient", html):
        skipped.append("page uses background images or gradients; those are not measured")

    stack: list[tuple[str, str, float | None]] = [("html", default_bg, None)]
    fg_stack: list[tuple[str, str, float | None]] = [("inherited", "#000000", None)]

    for m in TAG_RE.finditer(html):
        tag = m.group(1).lower()
        if tag in ("head", "script", "style", "meta", "link", "title"):
            continue
        attrs = dict((a[0], a[2] or a[3]) for a in ATTR_RE.findall(m.group(2)))
        classes = set((attrs.get("class") or "").split())
        ident = attrs.get("id")
        decl: dict[str, str] = {}
        for sel, d in rules:
            if selector_matches(sel, tag, classes, ident):
                decl.update(d)
        if attrs.get("style"):
            decl.update(parse_style_attr(attrs["style"], vars_))
        fg = color_from(decl, vars_) or fg_stack[-1][1]
        bg = background_from(decl, vars_) or stack[-1][1]
        size = font_size_px(decl) or None
        if tag == "body" and not background_from(decl, vars_):
            bg = default_bg
        if tag == "html" and not background_from(decl, vars_):
            bg = default_bg
        # A control or input paints its own background; other elements inherit.
        inherits_bg = tag not in ("button", "input", "select", "textarea", "a", "td", "th")
        fg_stack.append((tag, fg, size))
        if inherits_bg:
            stack.append((tag, background_from(decl, vars_) or stack[-1][1], size))
        else:
            stack.append((tag, background_from(decl, vars_) or default_bg, size))
        # the tag's own text is measured when the next tag closes it; approximate here
        if tag in ("p", "h1", "h2", "h3", "h4", "a", "button", "label", "li", "td", "th", "span", "small", "strong", "em"):
            pairs.append(measure(f"{tag}{'.' + '.'.join(sorted(classes)) if classes else ''}", fg, bg, size))

    return pairs, skipped


def measure(label: str, fg: str, bg: str, size: float | None) -> dict:
    alpha_note = None
    if fg.startswith("alpha:") or bg.startswith("alpha:"):
        # composite a translucent color over the other opaque one
        a_spec = fg if fg.startswith("alpha:") else bg
        _, a, hexc = a_spec.split(":")
        a = float(a)
        other = bg if a_spec is fg else fg
        comp = blend(hexc, other, a)
        fg, bg = (comp, other) if a_spec is fg else (other, comp)
        alpha_note = f"composited translucent layer at alpha {a:.2f}"
    frgb = decide.parse_color(fg)
    brgb = decide.parse_color(bg)
    ratio = decide.wcag_ratio(frgb, brgb)
    lc = decide.apca(frgb, brgb)
    large = size is not None and size >= 24
    need = 3.0 if large else 4.5
    return {"label": label, "fg": fg, "bg": bg, "wcag": round(ratio, 2),
            "apca": round(lc, 1), "need": need, "pass": ratio >= need, "note": alpha_note}


def blend(hexc: str, under: str, alpha: float) -> str:
    top = decide.parse_color(hexc)
    bot = decide.parse_color(under)
    return decide.linear_to_hex(tuple(t * alpha + b * (1 - alpha) for t, b in zip(top, bot)))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    if not os.path.exists(args.path):
        print(f"Error: cannot read {args.path}")
        return 2

    pairs, skipped = audit(args.path)
    seen = set()
    unique = []
    for p in pairs:
        key = (p["label"], p["fg"], p["bg"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(p)
    failing = [p for p in unique if not p["pass"]]

    if args.json:
        print(json.dumps({"pairs": unique, "skipped": skipped, "failing": len(failing)}, indent=2))
    else:
        for p in unique:
            state = "ok  " if p["pass"] else "FAIL"
            print(f"{state} {p['label']:<22} {p['fg']} on {p['bg']}  {p['wcag']:>5}:1  "
                  f"(need {p['need']})  APCA {p['apca']:>6.1f}")
            if p["note"]:
                print(f"       {p['note']}")
        for s in skipped:
            print(f"note  {s}")
        print()
        if failing:
            print(f"{len(failing)} of {len(unique)} pairs fail; fix these before shipping")
        else:
            print(f"{len(unique)} pairs checked, all pass")
    return 1 if failing else 0


if __name__ == "__main__":
    sys.exit(main())
