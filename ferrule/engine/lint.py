"""Static lint.

The rules in references/gates.md describe defects a human can see. A subset can also
be found by reading the source, and those are worth automating because they are the
ones a model repeats: a literal colour outside the token block, ``transition: all``,
an animation with no reduced-motion path, an emoji standing in for an icon.

This linter is deliberately narrow. It reads CSS rule blocks and HTML tags with
regular expressions. It does not build a DOM, resolve the cascade, evaluate media
queries, or compute styles. Everything it cannot see is listed in LIMITS and repeated
in the output, because a linter that implies it checked more than it did is worse than
no linter.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

FAIL = "fail"
WARN = "warn"
NOTE = "note"

LIMITS = (
    "regex-based: no cascade, no specificity, no media-query evaluation, no computed "
    "styles; a rule inside @supports or a state selector is read as if it were top level",
)

HEX = re.compile(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})\b")
CSS_BLOCK = re.compile(r"([^{}]+)\{([^{}]*)\}", re.S)
STYLE_TAG = re.compile(r"<style[^>]*>(.*?)</style>", re.S | re.I)
ROOT_BLOCK = re.compile(r":root[^{]*\{[^}]*\}|\[data-theme[^\]]*\][^{]*\{[^}]*\}", re.S)

EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿]")
TAG = re.compile(r"<([a-zA-Z][\w-]*)([^>]*)>")
ATTR = re.compile(r"([\w:-]+)\s*=\s*\"([^\"]*)\"|([\w:-]+)\s*=\s*'([^']*)'")

EMOJI_CONTEXT = re.compile(
    r"<(button|a|summary)\b[^>]*>[^<]*[\U0001F300-\U0001FAFF☀-➿]"
    r"|[\U0001F300-\U0001FAFF☀-➿][^<]*</(button|a)>")

PURPLE_GRADIENT = re.compile(
    r"(?:linear|radial|conic)-gradient\([^)]*(?:#(?:7c3aed|8b5cf6|a855f7|9333ea|6d28d9|7e22ce)"
    r"|purple|violet|indigo|#0ff|#00ffff|cyan)", re.I)


@dataclass
class Finding:
    id: str
    tier: str
    severity: str
    message: str
    fix: str
    path: str = ""
    line: int = 0

    def as_dict(self):
        return {"id": self.id, "tier": self.tier, "severity": self.severity,
                "message": self.message, "fix": self.fix,
                "path": self.path, "line": self.line}


def _line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def _css_text(html: str, css: str) -> str:
    """Inline <style> content plus any stylesheet passed in."""
    inline = "\n".join(m.group(1) for m in STYLE_TAG.finditer(html))
    return (css or "") + "\n" + inline


def _is_in_root(text: str, pos: int) -> bool:
    for m in ROOT_BLOCK.finditer(text):
        if m.start() <= pos < m.end():
            return True
    return False


def _check_tokens(css: str, path: str) -> list[Finding]:
    out = []
    for m in re.finditer(r"([a-z-]+)\s*:\s*([^;{}]+)", css):
        prop, value = m.group(1), m.group(2)
        pos = m.start()
        if _is_in_root(css, pos):
            continue
        if prop in ("color", "background", "background-color", "border-color",
                    "box-shadow", "border", "fill", "stroke", "outline"):
            for h in HEX.finditer(value):
                v = h.group(0)
                if v.lower() in ("#000", "#fff", "#000000", "#ffffff"):
                    out.append(Finding(
                        "r07", "floor", FAIL,
                        f"pure {v} used as a colour outside the token block",
                        "tint the surface toward the brand hue, chroma 0.005 or more",
                        path, _line_of(css, pos)))
                else:
                    out.append(Finding(
                        "r15", "reflex", WARN,
                        f"literal colour {v} outside the token block",
                        "declare it once on :root or a theme block and reference the token",
                        path, _line_of(css, pos)))
        if prop in ("font-family",) and "var(--" not in value:
            out.append(Finding(
                "r15", "reflex", WARN,
                "font-family declared with no token",
                "declare the family as a token and reference it",
                path, _line_of(css, pos)))
    return out


def _check_motion(css: str, path: str) -> list[Finding]:
    out = []
    for m in re.finditer(r"transition\s*:\s*all\b", css, re.I):
        out.append(Finding("r11", "floor", FAIL, "transition: all",
                           "name the properties; all animates layout on every frame",
                           path, _line_of(css, m.start())))
    for m in re.finditer(r"transition[^;{}]*\b(width|height|top|left|margin|padding)\b", css, re.I):
        out.append(Finding("r11", "floor", FAIL,
                           f"animating {m.group(1)}, which forces layout every frame",
                           "animate transform and opacity instead",
                           path, _line_of(css, m.start())))
    if re.search(r"animation\s*:", css) and "prefers-reduced-motion" not in css:
        pos = re.search(r"animation\s*:", css).start()
        out.append(Finding("f10", "floor", FAIL,
                           "animation declared with no prefers-reduced-motion path",
                           "add a reduce block that removes or shortens it",
                           path, _line_of(css, pos)))
    for m in re.finditer(r"transition[^;{}]*?(\d{3,4})\s*ms", css):
        ms = int(m.group(1))
        if ms > 400:
            out.append(Finding("r11", "reflex", WARN,
                               f"{ms}ms transition reads as sticky",
                               "hover and focus belong under 200ms; panels under 320ms",
                               path, _line_of(css, m.start())))
    return out


def _check_overflow(css: str, path: str) -> list[Finding]:
    out = []
    for m in re.finditer(r"(html|body)\s*[^{}]*\{[^}]*overflow-x\s*:\s*hidden", css, re.I):
        out.append(Finding("f09", "floor", FAIL,
                           f"overflow-x: hidden on {m.group(1)} hides an overflow bug",
                           "find the element that will not shrink; use clip only after that",
                           path, _line_of(css, m.start())))
    return out


def _check_grid(css: str, path: str) -> list[Finding]:
    out = []
    for m in re.finditer(r"grid-template-columns\s*:\s*([^;{}]+)", css):
        value = m.group(1)
        if "1fr" in value and "minmax(0" not in value and "auto-fit" not in value:
            out.append(Finding("f09", "reflex", WARN,
                               "a 1fr grid track with no minmax(0, ...) guard",
                               "grid children refuse to shrink below their content; use minmax(0, 1fr)",
                               path, _line_of(css, m.start())))
    return out


def _check_focus(css: str, html: str, path: str) -> list[Finding]:
    out = []
    has_focus_style = re.search(r":focus(?!-visible)", css) is not None
    has_visible = ":focus-visible" in css
    if has_focus_style and not has_visible:
        pos = re.search(r":focus(?!-visible)", css).start()
        out.append(Finding("f04", "floor", FAIL,
                           ":focus styled but :focus-visible missing",
                           "use :focus-visible so a pointer click does not draw a ring",
                           path, _line_of(css, pos)))
    interactive = len(re.findall(r"<(a|button|input|select|textarea)\b", html, re.I))
    if interactive and not has_visible and not has_focus_style:
        out.append(Finding("f04", "floor", FAIL,
                           f"{interactive} interactive elements and no focus style at all",
                           "add :focus-visible with an outline of at least 2px",
                           path, 1))
    return out


def _check_gradients(css: str, path: str) -> list[Finding]:
    out = []
    for m in PURPLE_GRADIENT.finditer(css):
        out.append(Finding("r03", "floor", FAIL,
                           "purple, violet or cyan-on-dark gradient",
                           "one anchor hue and a solid ink",
                           path, _line_of(css, m.start())))
    return out


def _check_typography(css: str, path: str) -> list[Finding]:
    out = []
    sizes = [float(x) for x in re.findall(r"font-size\s*:\s*([\d.]+)px", css)]
    tiny = [s for s in sizes if s < 12]
    if len(set(tiny)) > 3:
        out.append(Finding("r05", "reflex", WARN,
                           f"{len(set(tiny))} distinct sizes below 12px",
                           "two small steps is enough; more reads as noise",
                           path, 1))
    for m in re.finditer(r"letter-spacing\s*:\s*([\d.]+)em", css):
        if float(m.group(1)) > 0.08:
            out.append(Finding("r05", "reflex", WARN,
                               f"letter-spacing {m.group(1)}em is wide for body text",
                               "tracking above 0.08em belongs on short labels only",
                               path, _line_of(css, m.start())))
    return out


def _check_shadows(css: str, path: str) -> list[Finding]:
    out = []
    for m in re.finditer(r"box-shadow\s*:\s*([^;{}]+)", css):
        value = m.group(1)
        layers = len([p for p in value.split(",") if p.strip()])
        if layers > 2 and "inset" not in value:
            out.append(Finding("r02", "reflex", WARN,
                               f"{layers} shadow layers",
                               "two layers reads as depth; more reads as a filter",
                               path, _line_of(css, m.start())))
    return out


def _check_html(html: str, path: str) -> list[Finding]:
    out = []
    for m in TAG.finditer(html):
        tag = m.group(1).lower()
        if tag not in ("button", "a", "summary"):
            continue
        close = html.find("</" + tag + ">", m.end())
        if close == -1:
            continue
        inner = html[m.end():close]
        if EMOJI.search(inner) and not re.search(r"<svg|<img", inner):
            out.append(Finding("f12", "floor", FAIL,
                               f"emoji used as content inside a <{tag}>",
                               "use a real icon set sized on the type scale",
                               path, _line_of(html, m.start())))
    return out


def lint(html: str = "", css: str = "", path: str = "") -> list[Finding]:
    """Run every static rule over one page or stylesheet."""
    findings: list[Finding] = []
    css_all = _css_text(html, css)
    if css_all.strip():
        findings += _check_tokens(css_all, path)
        findings += _check_motion(css_all, path)
        findings += _check_overflow(css_all, path)
        findings += _check_grid(css_all, path)
        findings += _check_focus(css_all, html, path)
        findings += _check_gradients(css_all, path)
        findings += _check_typography(css_all, path)
        findings += _check_shadows(css_all, path)
    if html.strip():
        findings += _check_html(html, path)
    seen = set()
    unique = []
    for f in findings:
        key = (f.id, f.message, f.line)
        if key in seen:
            continue
        seen.add(key)
        unique.append(f)
    unique.sort(key=lambda f: (f.path, f.line, f.id))
    return unique


SKIP = {"node_modules", ".git", "dist", "build", ".next", ".ferrule", "__pycache__",
        "tests", "site"}


def lint_path(root: str) -> list[Finding]:
    """Lint every HTML and CSS file under a directory."""
    out: list[Finding] = []
    for base, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP and not d.startswith(".")]
        for n in sorted(names):
            p = os.path.join(base, n)
            rel = os.path.relpath(p, root)
            try:
                if n.endswith((".html", ".htm")):
                    out += lint(html=open(p, encoding="utf-8", errors="replace").read(), path=rel)
                elif n.endswith((".css", ".scss", ".less")):
                    out += lint(css=open(p, encoding="utf-8", errors="replace").read(), path=rel)
            except OSError:
                continue
    return out


def counts(findings: list[Finding]) -> dict:
    c = {FAIL: 0, WARN: 0, NOTE: 0}
    for f in findings:
        c[f.severity] = c.get(f.severity, 0) + 1
    return c
