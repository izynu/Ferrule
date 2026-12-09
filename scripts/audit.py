#!/usr/bin/env python3
"""Repository audit: structural checks, anti-slop rules, and site contract.

Runs without third-party packages. Exit code 0 means clean.

    python3 scripts/audit.py
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, "skill", "ferrule")
SITE = os.path.join(ROOT, "site")
DATA = os.path.join(ROOT, "data")

REQUIRED_SKILL_REFS = [
    "design-routing.md", "composition.md", "color.md", "typography.md",
    "interface.md", "liquid-glass.md", "motion.md", "evidence.md",
]
SITE_PAGES = [
    "index.html", "method.html", "styles.html", "color.html", "type.html",
    "motion.html", "evidence.html", "install.html", "privacy.html", "terms.html",
]

errors = []
warnings = []
checked = 0


def fail(msg):
    errors.append(msg)


def warn(msg):
    warnings.append(msg)


def ok(label):
    global checked
    checked += 1


def check_frontmatter():
    path = os.path.join(SKILL, "SKILL.md")
    text = open(path, encoding="utf-8").read()
    if not text.startswith("---\n"):
        return fail("SKILL.md missing YAML frontmatter")
    end = text.find("\n---\n", 4)
    if end == -1:
        return fail("SKILL.md frontmatter not closed")
    fm = text[4:end]
    for field in ("name:", "description:", "license:", "metadata:"):
        if field not in fm:
            fail(f"SKILL.md frontmatter missing {field}")
    name = re.search(r"^name:\s*(\S+)", fm, re.M)
    if not name or name.group(1) != "ferrule":
        fail("SKILL.md name must be 'ferrule'")
    desc = re.search(r"^description:\s*(.+)$", fm, re.M)
    if desc and len(desc.group(1)) < 80:
        warn("description is short; auto-activation depends on it")
    if len(text.splitlines()) > 220:
        fail(f"SKILL.md is {len(text.splitlines())} lines; keep it under 220")
    ok("skill frontmatter")


def check_refs():
    for ref in REQUIRED_SKILL_REFS:
        p = os.path.join(SKILL, "references", ref)
        if not os.path.exists(p):
            fail(f"missing reference {ref}")
            continue
        body = open(p, encoding="utf-8").read()
        if len(body) < 800:
            warn(f"{ref} looks thin ({len(body)} chars)")
        ok(f"ref {ref}")


def check_data():
    routes = json.load(open(os.path.join(DATA, "routes.json")))
    if len(routes["routes"]) != 31:
        fail(f"expected 31 routes, found {len(routes['routes'])}")
    for r in routes["routes"]:
        for k in ("id", "label", "family", "use_when", "avoid_when"):
            if k not in r:
                fail(f"route {r.get('id')} missing {k}")
    fonts = json.load(open(os.path.join(DATA, "fonts.json")))
    if len(fonts["fonts"]) != 165:
        fail(f"expected 165 fonts, found {len(fonts['fonts'])}")
    for f in fonts["fonts"]:
        if not str(f["source"]).startswith("https://"):
            fail(f"font {f['slug']} source not https")
        if f["license"] not in ("OFL-1.1", "Apache-2.0", "MIT", "UFL-1.0", "ITF-FFL-1.0", "Custom-OFL-based"):
            fail(f"font {f['slug']} unexpected license {f['license']}")
    pairs = json.load(open(os.path.join(DATA, "pairings.json")))["pairings"]
    slugs = {f["slug"] for f in fonts["fonts"]}
    for p in pairs:
        if p["heading"] not in slugs or p["body"] not in slugs:
            fail(f"pairing {p['id']} references unknown slug")
        if p["heading"] == p["body"]:
            fail(f"pairing {p['id']} pairs a font with itself")
    ok("data layer")


def check_pages_exist():
    for page in SITE_PAGES:
        if not os.path.exists(os.path.join(SITE, page)):
            fail(f"missing page {page}")
            continue
        ok(page)
    for extra in ("404.html", "CNAME", "robots.txt", "sitemap.xml",
                  os.path.join("assets", "favicon.svg"),
                  os.path.join("assets", "apple-touch-icon.png")):
        if not os.path.exists(os.path.join(SITE, extra)):
            fail(f"missing site file {extra}")


def check_html_contract():
    for page in SITE_PAGES + ["404.html"]:
        p = os.path.join(SITE, page)
        if not os.path.exists(p):
            continue
        body = open(p, encoding="utf-8").read()
        if 'lang="en"' not in body:
            fail(f"{page}: missing lang")
        if "<title>" not in body or "<h1" not in body:
            fail(f"{page}: missing title or h1")
        if body.count("<h1") != 1:
            fail(f"{page}: expected exactly one h1, found {body.count('<h1')}")
        if 'name="description"' not in body:
            fail(f"{page}: missing meta description")
        if "{{" in body:
            fail(f"{page}: unresolved template placeholder")
        if 'href="privacy.html"' not in body or 'href="terms.html"' not in body:
            fail(f"{page}: footer must link privacy and terms")
        # inner links resolve
        for href in re.findall(r'href="([a-z0-9\-]+\.html)"', body):
            if not os.path.exists(os.path.join(SITE, href)):
                fail(f"{page}: dead internal link {href}")
        if body.count("<main") != 1:
            fail(f"{page}: expected exactly one main")
        if 'data-theme="dark"' not in body:
            fail(f"{page}: must default to dark theme")
    ok("html contract")


def check_banned_content():
    banned = [
        (r"(?i)made with (?:claude|ai|ferrule)", "Made with AI tag"),
        (r"—", "em dash"),
        (r"(?i)lorem ipsum", "lorem ipsum"),
        (r"(?i)(trusted by|as seen in|loved by)\s*<?\s*(?:\d{2,}|thousands|millions)", "fabricated social proof"),
        (r"border-radius:\s*9999?px", "pill radius token"),
        (r"cursor:\s*url\(", "custom cursor"),
        (r"[\U0001F300-\U0001FAFF]", "emoji in markup"),
        (r"linear-gradient\([^)]*(#7c3aed|#8b5cf6|#a855f7|violet|purple)", "purple gradient"),
    ]
    for page in SITE_PAGES + ["404.html"]:
        p = os.path.join(SITE, page)
        if not os.path.exists(p):
            continue
        body = open(p, encoding="utf-8").read()
        for pattern, label in banned:
            if re.search(pattern, body):
                fail(f"{page}: banned content ({label})")
    ok("banned content")


def check_python():
    for name in ("decide.py", "audit.py", "build_site.py", "make_icons.py"):
        p = os.path.join(ROOT, "scripts", name)
        if not os.path.exists(p):
            fail(f"missing script {name}")
            continue
        r = subprocess.run([sys.executable, "-m", "py_compile", p], capture_output=True)
        if r.returncode != 0:
            fail(f"{name} does not compile: {r.stderr.decode()[:200]}")
        ok(name)


def check_contrast_smoke():
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import importlib
    decide = importlib.import_module("decide")
    importlib.reload(decide)
    c = decide.parse_color("#000000")
    w = decide.parse_color("#ffffff")
    ratio = decide.wcag_ratio(c, w)
    if abs(ratio - 21.0) > 0.05:
        fail(f"contrast math wrong: black on white = {ratio}")
    if abs(decide.apca(c, w) - 111.3) > 2.0:
        fail(f"APCA math off: {decide.apca(c, w)}")
    # site pairs
    pairs = [("#e9e7e2", "#08090d"), ("#8a8e99", "#0e1016"), ("#c6a15b", "#08090d"),
             ("#b3b5bd", "#0e1016")]
    for fg, bg in pairs:
        r = decide.wcag_ratio(decide.parse_color(fg), decide.parse_color(bg))
        if r < 4.5:
            fail(f"site pair {fg} on {bg} is {r:.2f}, below 4.5")
    ok("contrast math")


def check_icons():
    try:
        from PIL import Image
    except ImportError:
        warn("Pillow not installed; skipping icon dimension check")
        return
    jobs = {"favicon-32.png": (32, 32), "apple-touch-icon.png": (180, 180),
            "icon-192.png": (192, 192), "icon-512.png": (512, 512)}
    for name, size in jobs.items():
        p = os.path.join(SITE, "assets", name)
        if not os.path.exists(p):
            fail(f"missing icon {name}")
            continue
        with Image.open(p) as im:
            if im.size != size:
                fail(f"{name} is {im.size}, expected {size}")
            if im.mode not in ("RGBA", "RGB"):
                fail(f"{name} unexpected mode {im.mode}")
    ok("icons")


def check_plugin_manifest():
    p = os.path.join(ROOT, ".claude-plugin", "plugin.json")
    if not os.path.exists(p):
        return fail("missing .claude-plugin/plugin.json")
    manifest = json.load(open(p))
    if manifest.get("name") != "ferrule":
        fail("plugin name must be ferrule")
    for key in ("version", "description", "license", "repository"):
        if key not in manifest:
            fail(f"plugin.json missing {key}")
    for cmd, spec in manifest.get("commands", {}).items():
        src = os.path.join(ROOT, spec["source"].lstrip("./"))
        if not os.path.exists(src):
            fail(f"plugin command {cmd} -> missing {spec['source']}")
    for skill_path in manifest.get("skills", []):
        if not os.path.exists(os.path.join(ROOT, skill_path.lstrip("./"))):
            fail(f"plugin skill path missing: {skill_path}")
    ok("plugin manifest")


def check_links_absolute():
    body = open(os.path.join(SITE, "index.html"), encoding="utf-8").read()
    for bad in ("https://izynu.github.com", "github.com/izynu/github.com"):
        if bad in body:
            fail(f"malformed repository URL present: {bad}")
    ok("urls")


def main():
    check_frontmatter()
    check_refs()
    check_data()
    check_pages_exist()
    check_html_contract()
    check_banned_content()
    check_python()
    check_contrast_smoke()
    check_icons()
    check_plugin_manifest()
    check_links_absolute()

    for w in warnings:
        print(f"warn  {w}")
    for e in errors:
        print(f"FAIL  {e}")
    if errors:
        print(f"\n{len(errors)} error(s), {len(warnings)} warning(s)")
        return 1
    print(f"audit clean: {checked} checks passed, {len(warnings)} warning(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
