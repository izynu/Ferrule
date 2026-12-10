#!/usr/bin/env python3
"""Assemble the static site from partials and page bodies.

No dependencies. Run from the repository root:

    python3 scripts/build_site.py

Reads site/_partials/head.html, header.html, footer.html and every file in
site/_pages/*.html, writes the final pages to site/.
"""

from __future__ import annotations

import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")
PAGES = os.path.join(SITE, "_pages")
PARTIALS = os.path.join(SITE, "_partials")

NAV = [
    ("method", "Method"),
    ("styles", "Styles"),
    ("color", "Color"),
    ("type", "Type"),
    ("motion", "Motion"),
    ("evidence", "Evidence"),
    ("verify", "Verify"),
    ("install", "Install"),
]

BASE_URL = "https://izynu.github.io/Ferrule"

META = {
    "index": {
        "title": "Ferrule: one skill for design decisions",
        "desc": "Ferrule is an agent skill that binds art direction, color, type, interface, motion, and evidence into one method. Deterministic tools, verified data, no fabricated claims.",
    },
    "method": {
        "title": "Method: seven passes | Ferrule",
        "desc": "The seven passes Ferrule runs on every interface task, from direction and composition through evidence. Depth scales, order does not change.",
    },
    "styles": {
        "title": "Style routing | Ferrule",
        "desc": "Thirty-one documented visual directions, each with the context it fits and the context where it harms the product, plus the combination rules that prevent a style collage.",
    },
    "color": {
        "title": "Color system | Ferrule",
        "desc": "OKLCH ramps, chroma budgets, WCAG 2.2 and APCA contrast gates. Run the live lab or the command line to produce tokens instead of guessing hex values.",
    },
    "type": {
        "title": "Typography | Ferrule",
        "desc": "Constraint-filtered font shortlists, curated pairings, a fluid type scale, and the loading rules that prevent layout shift.",
    },
    "motion": {
        "title": "Motion | Ferrule",
        "desc": "The purpose test, the technique ladder, durations that read as professional, and a real reduced-motion contract.",
    },
    "evidence": {
        "title": "Evidence | Ferrule",
        "desc": "Every claim in a Ferrule deliverable is labeled verified, inferred, or unverified. A claim ledger and an audit pass make the difference visible.",
    },
    "verify": {
        "title": "Verification | Ferrule",
        "desc": "What Ferrule actually checks, how it distinguishes a pass from a thing it could not run, and what it measured on this site.",
    },
    "install": {
        "title": "Install | Ferrule",
        "desc": "Install Ferrule as a user skill, a project skill, or a plugin. It auto-activates on interface work; no command is required.",
    },
    "privacy": {
        "title": "Privacy policy | Ferrule",
        "desc": "What the Ferrule site stores, what it does not, and how the skill handles data.",
    },
    "terms": {
        "title": "Terms and conditions | Ferrule",
        "desc": "License, acceptable use, and warranty terms for the Ferrule skill and site.",
    },
    "404": {
        "title": "Page not found | Ferrule",
        "desc": "The requested page does not exist.",
    },
}


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def nav_html(current: str) -> str:
    out = []
    for slug, label in NAV:
        cur = ' aria-current="page"' if slug == current else ""
        out.append(f'<a href="{slug}.html"{cur}>{label}</a>')
    return "\n".join(out)


def mobile_nav_html(current: str) -> str:
    out = []
    for slug, label in NAV:
        cur = ' aria-current="page"' if slug == current else ""
        out.append(f'<li><a href="{slug}.html"{cur}>{label}</a></li>')
    return "\n".join(out)


CLEAN = True
# Root-absolute paths so a page inside /method/ links to /color/, not /method/color/.
BASE_PATH = "/Ferrule/"


def clean_url(href: str) -> str:
    """Directory-style URLs: index.html becomes ./, page.html becomes page/."""
    if not href.endswith(".html") or href.startswith(("http", "//", "mailto:")):
        return href
    if href == "index.html":
        return "./"
    return href[:-5] + "/"


def rewrite_links(html: str) -> str:
    import re as _re

    def repl(m):
        target = clean_url(m.group(1))
        return f'href="{BASE_PATH}{"" if target == "./" else target}"'

    html = _re.sub(r'href="([a-z0-9_-]+\.html)"', repl, html)
    html = re.sub(r'\bhref="assets/', f'href="{BASE_PATH}assets/', html)
    html = re.sub(r'\bsrc="assets/', f'src="{BASE_PATH}assets/', html)
    # a root-absolute home link
    html = html.replace(f'href="{BASE_PATH}./"', f'href="{BASE_PATH}"')
    return html


def make_scroll_regions_focusable(html: str) -> str:
    """Wide tables and code blocks scroll; keyboard users must be able to scroll them."""
    html = html.replace('<div class="table-wrap">',
                        '<div class="table-wrap" tabindex="0" role="region" aria-label="Table, scrollable">')
    html = html.replace('<div class="table-wrap" style="margin-top:16px">',
                        '<div class="table-wrap" tabindex="0" role="region" aria-label="Table, scrollable" style="margin-top:16px">')
    html = html.replace('<pre><code', '<pre tabindex="0" role="region" aria-label="Code, scrollable"><code')
    html = html.replace('<pre><code', '<pre tabindex="0" role="region" aria-label="Code, scrollable"><code')
    return html


def page_url(slug: str) -> str:
    return BASE_URL + "/" if slug == "index" else f"{BASE_URL}/{slug}/"


def render(slug: str, body: str) -> str:
    meta = META[slug]
    head = read(os.path.join(PARTIALS, "head.html"))
    header = read(os.path.join(PARTIALS, "header.html"))
    footer = read(os.path.join(PARTIALS, "footer.html"))
    year_placeholder = "{{YEAR}}"
    return (
        head.replace("{{BASE}}", BASE_URL)
        .replace("{{TITLE}}", meta["title"])
        .replace("{{DESC}}", meta["desc"])
        .replace("{{SLUG}}", slug)
        .replace("{{CANON}}", page_url(slug))
        + header.replace("{{NAV}}", nav_html(slug))
        .replace("{{MOBILE_NAV}}", mobile_nav_html(slug))
        + body
        + footer.replace(year_placeholder, "2026")
    )


def main():
    names = sorted(n for n in os.listdir(PAGES) if n.endswith(".html"))
    written = []
    for name in names:
        slug = name[:-5]
        if slug not in META:
            raise SystemExit(f"no metadata for page {slug}")
        body = make_scroll_regions_focusable(read(os.path.join(PAGES, name)))
        out = render(slug, body)
        if CLEAN and slug == "index":
            # Home stays at the site root: that is what a server returns for "/".
            out = rewrite_links(out)
            target = os.path.join(SITE, "index.html")
        elif CLEAN:
            out = rewrite_links(out)
            if slug == "404":
                target = os.path.join(SITE, "404.html")
            else:
                target = os.path.join(SITE, slug, "index.html")
                os.makedirs(os.path.dirname(target), exist_ok=True)
        else:
            target = os.path.join(SITE, f"{slug}.html")
        with open(target, "w", encoding="utf-8") as fh:
            fh.write(out)
        written.append(name)
    print(f"built {len(written)} pages: {', '.join(written)}")


if __name__ == "__main__":
    main()
