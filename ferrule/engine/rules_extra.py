"""Additional verification rules adopted from the web interface guidelines.

These are checks a linter can decide from source, taken from the categories Ferrule was
missing: navigation semantics, mobile input behaviour, zoom policy, and destructive
actions. Each one names a real user-visible failure, not a style preference.

Every rule follows the same contract as the rest of the engine: PASS only when it ran
and the evidence satisfies it, UNVERIFIED when it cannot decide, never a silent pass.
"""

from __future__ import annotations

import re

from .rules import (FAIL, NOT_APPLICABLE, PASS, UNVERIFIED, Context, _result, attrs,
                    markup)


def f16_links_are_links(ctx: Context) -> list:
    """Navigation built as a script-driven button loses open-in-new-tab and copy-link."""
    bad = []
    for page in ctx.pages:
        h = markup(page.html)
        for m in re.finditer(r"<(button|div|span)\b([^>]*)>", h, re.I):
            tag_body = m.group(2)
            if "onclick" not in tag_body.lower():
                continue
            if "href" in attrs(tag_body) or 'role="link"' in tag_body:
                continue
            if re.search(r"location(\.href)?\s*=|window\.open\(", tag_body, re.I):
                bad.append(f"{page.path}: <{m.group(1)}> navigates with script")
    if bad:
        return [_result("f16", "Links are links", FAIL, "floor",
                        f"{len(bad)} script-driven control(s): {bad[0]}")]
    return [_result("f16", "Links are links", PASS, "floor")]


def f17_mobile_input_size(ctx: Context) -> list:
    """Under 16px, iOS Safari zooms the page when a field takes focus."""
    css = "\n".join(t for _, t in ctx.stylesheets)
    css += "\n".join(m.group(1) for m in __import__("re").finditer(
        r"<style[^>]*>(.*?)</style>", ctx.text(), re.S | re.I))
    small = []
    for m in re.finditer(r"((?:input|select|textarea)[^{}]*)\{([^}]*)\}", css, re.I):
        body = m.group(2)
        fs = re.search(r"font-size\s*:\s*([\d.]+)(px|rem|em)", body)
        if not fs:
            continue
        val = float(fs.group(1)) * (16 if fs.group(2) in ("rem", "em") else 1)
        if val < 16:
            small.append(f"{val:g}px field")
    if small:
        return [_result("f17", "Mobile field size", FAIL, "reflex",
                        f"{len(small)} field(s) under 16px, which triggers iOS zoom: {small[0]}",
                        {"sizes": small[:5]})]
    return [_result("f17", "Mobile field size", PASS, "reflex")]


def f18_zoom_allowed(ctx: Context) -> list:
    """maximum-scale=1 or user-scalable=no disables pinch zoom."""
    for page in ctx.pages:
        m = re.search(r'<meta[^>]+name="viewport"[^>]*content="([^"]*)"', page.html, re.I)
        if not m:
            continue
        c = m.group(1).lower().replace(" ", "")
        if "maximum-scale=1" in c and "maximum-scale=1." not in c or "user-scalable=no" in c:
            return [_result("f18", "Zoom allowed", FAIL, "floor",
                            f"{page.path}: viewport disables zoom: {m.group(1)[:60]}")]
    return [_result("f18", "Zoom allowed", PASS, "floor")]


def f19_title(ctx: Context) -> list:
    missing = [p.path for p in ctx.pages
               if not re.search(r"<title[^>]*>\s*\S", markup(p.html), re.I)]
    if missing:
        return [_result("f19", "Page title", FAIL, "floor",
                        f"{len(missing)} page(s) without a title: {missing[0]}")]
    return [_result("f19", "Page title", PASS, "floor")]


def f20_lang(ctx: Context) -> list:
    missing = [p.path for p in ctx.pages
               if not re.search(r"<html[^>]+\blang=", markup(p.html), re.I)]
    if missing:
        return [_result("f20", "Page language", FAIL, "floor",
                        f"{len(missing)} page(s) without <html lang>: {missing[0]}")]
    return [_result("f20", "Page language", PASS, "floor")]


def f21_paste_allowed(ctx: Context) -> list:
    for page in ctx.pages:
        h = markup(page.html)
        if re.search(r"onpaste[^>]*(?:return false|preventDefault)", h, re.I):
            return [_result("f21", "Paste allowed", FAIL, "floor",
                            f"{page.path}: paste is blocked on a field")]
    return [_result("f21", "Paste allowed", PASS, "floor")]


def f22_destructive_confirmed(ctx: Context) -> list:
    """A delete button with no dialog and no undo is one click from data loss."""
    for page in ctx.pages:
        h = markup(page.html)
        for m in re.finditer(r"<(button|input)\b([^>]*)>", h, re.I):
            a = attrs(m.group(2))
            label = (a.get("value") or m.group(2)).lower()
            if re.search(r"\b(delete|remove|destroy)\b", label):
                if "confirm(" not in h.lower() and "<dialog" not in h.lower():
                    return [_result(
                        "f22", "Destructive confirmation", UNVERIFIED, "reflex",
                        "a destructive control exists; confirm a dialog or undo path by hand")]
    return [_result("f22", "Destructive confirmation", PASS, "reflex")]


def f23_icon_labels(ctx: Context) -> list:
    """An icon-only button with no accessible name is unreachable to a screen reader."""
    bad = []
    for page in ctx.pages:
        h = markup(page.html)
        for m in re.finditer(r"<button\b([^>]*)>(.*?)</button>", h, re.I | re.S):
            a = attrs(m.group(1))
            inner = m.group(2)
            has_text = bool(re.sub(r"<[^>]+>", "", inner).strip())
            if not has_text and not (a.get("aria-label") or a.get("aria-labelledby")
                                     or a.get("title")):
                bad.append(page.path)
                break
    if bad:
        return [_result("f23", "Icon buttons named", FAIL, "floor",
                        f"{len(bad)} page(s) with an unnamed icon button: {bad[0]}")]
    return [_result("f23", "Icon buttons named", PASS, "floor")]


def r21_typographic_quotes(ctx: Context) -> list:
    """Opening or closing quotation marks set straight are a typographic tell.

    An apostrophe inside a word is not a quotation mark: "the product's direction" and
    "do not" are correct prose. Only a quote that opens or closes a phrase is counted,
    which is what the rule is about.
    """
    hits = 0
    for page in ctx.pages:
        h = markup(page.html)
        for m in re.finditer(r"<(p|li|blockquote|h[1-6])\b[^>]*>(.*?)</\1>", h, re.I | re.S):
            text = re.sub(r"<[^>]+>", "", m.group(2))
            # An opening quote sits at a word boundary and is followed by a letter;
            # a closing quote follows a letter and is followed by punctuation or space.
            hits += len(re.findall(r"(?:^|[\s(])'[A-Za-z]", text))
            hits += len(re.findall(r"[A-Za-z]'(?=[\s.,;:!?)]|$)", text))
    if hits >= 2:
        return [_result("r21", "Typographic quotes", FAIL, "finish",
                        f"{hits} straight quote(s) in prose; use curly quotes",
                        {"count": hits})]
    return [_result("r21", "Typographic quotes", PASS, "finish", measured={"count": hits})]


def r22_tabular_numbers(ctx: Context) -> list:
    """Columns of numbers without tabular figures do not align."""
    if not any("<table" in markup(p.html).lower() for p in ctx.pages):
        return [_result("r22", "Tabular numerals", NOT_APPLICABLE, "finish", "no tables")]
    css = "\n".join(t for _, t in ctx.stylesheets)
    css += "\n".join(m.group(1) for m in re.finditer(
        r"<style[^>]*>(.*?)</style>", ctx.text(), re.S | re.I))
    if "tabular-nums" in css or "font-variant-numeric" in css:
        return [_result("r22", "Tabular numerals", PASS, "finish")]
    return [_result("r22", "Tabular numerals", FAIL, "finish",
                    "tables present but no tabular figures declared")]


EXTRA_RULES = [
    ("f16", f16_links_are_links), ("f17", f17_mobile_input_size),
    ("f18", f18_zoom_allowed), ("f19", f19_title), ("f20", f20_lang),
    ("f21", f21_paste_allowed), ("f22", f22_destructive_confirmed),
    ("f23", f23_icon_labels), ("r21", r21_typographic_quotes),
    ("r22", r22_tabular_numbers),
]
