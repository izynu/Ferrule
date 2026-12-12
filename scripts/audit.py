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
    "interface.md", "liquid-glass.md", "motion.md", "evidence.md", "gates.md",
]
# Clean directory URLs: index.html at the root, every other page at <slug>/index.html.
SITE_PAGES = [
    "index.html", "method/index.html", "styles/index.html", "color/index.html",
    "type/index.html", "motion/index.html", "evidence/index.html",
    "verify/index.html", "install/index.html", "privacy/index.html", "terms/index.html",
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


SPEC_KEYS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}


def check_frontmatter():
    path = os.path.join(SKILL, "SKILL.md")
    raw = open(path, "rb").read()
    if not raw.startswith(b"---"):
        return fail("SKILL.md must start with --- as the first three bytes, no BOM or blank line")
    if not raw.startswith(b"---\n"):
        fail("SKILL.md opening delimiter has trailing content")
    text = raw.decode("utf-8")
    end = text.find("\n---\n", 4)
    if end == -1:
        return fail("SKILL.md frontmatter not closed by a line containing only ---")
    fm = text[4:end]
    try:
        import yaml
        parsed = yaml.safe_load(fm)
    except ImportError:
        parsed = None
    except Exception as exc:  # noqa: BLE001
        return fail(f"SKILL.md frontmatter is not valid YAML: {exc}")
    if parsed is not None:
        keys = set(parsed)
        extra = keys - SPEC_KEYS
        if extra:
            fail(f"SKILL.md has non-spec keys: {sorted(extra)}")
        name = parsed.get("name", "")
        if name != os.path.basename(SKILL):
            fail(f"SKILL.md name '{name}' must equal its directory name '{os.path.basename(SKILL)}'")
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name or ""):
            fail("SKILL.md name must be lowercase kebab-case")
        desc = parsed.get("description", "")
        if not (0 < len(desc) <= 1024):
            fail(f"description must be 1 to 1024 chars, found {len(desc)}")
        if len(desc) > 700:
            warn(f"description is {len(desc)} chars; Claude Code truncates the listing near 1,536 with when_to_use, keep it lean")
        if re.search(r"\b(first|then|next|finally)\b.*\b(then|next)\b", desc, re.I):
            warn("description reads like a workflow; describe problems and symptoms, not steps")
        compat = parsed.get("compatibility", "") or ""
        if len(compat) > 500:
            fail("compatibility must be at most 500 chars")
        if parsed.get("license") not in ("MIT", "Apache-2.0", "BSD-3-Clause", "ISC"):
            warn(f"license '{parsed.get('license')}' is unusual for this repository")
    for field in ("name:", "description:", "license:"):
        if field not in fm:
            fail(f"SKILL.md frontmatter missing {field}")
    if len(text.splitlines()) > 250:
        fail(f"SKILL.md is {len(text.splitlines())} lines; keep it under 250")
    ok("skill frontmatter")


def check_refs():
    for ref in REQUIRED_SKILL_REFS:
        p = os.path.join(SKILL, "references", ref)
        if not os.path.exists(p):
            fail(f"missing reference {ref}")
            continue
        body = open(p, encoding="utf-8").read()
        if len(body) < 900:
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
    for d in ("method", "color", "type", "motion", "evidence", "verify", "install", "privacy", "terms"):
        if not os.path.exists(os.path.join(SITE, d, "index.html")):
            fail(f"missing clean page {d}/index.html")
    for extra in ("404.html", "robots.txt", "sitemap.xml",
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
        if _strip_textareas(body).count("<h1") != 1:
            fail(f"{page}: expected exactly one h1, found {_strip_textareas(body).count('<h1')}")
        if 'name="description"' not in body:
            fail(f"{page}: missing meta description")
        if "{{" in body:
            fail(f"{page}: unresolved template placeholder")
        if page != "404.html" and (
                not re.search(r'href="(?:/Ferrule/)?privacy/"', body)
                or not re.search(r'href="(?:/Ferrule/)?terms/"', body)):
            fail(f"{page}: footer must link privacy and terms")
        # inner links resolve: root-absolute clean URLs written by the build
        for href in re.findall(r'href="(/Ferrule/[a-z0-9_-]+/?)"', body):
            rel = href[len("/Ferrule/"):].rstrip("/")
            target = os.path.join(SITE, rel, "index.html") if rel else os.path.join(SITE, "index.html")
            if not os.path.exists(target):
                fail(f"{page}: dead internal link {href}")
        if body.count("<main") != 1:
            fail(f"{page}: expected exactly one main")
        if 'data-theme="dark"' not in body:
            fail(f"{page}: must default to dark theme")
    ok("html contract")


def _strip_textareas(html: str) -> str:
    """Demo markup inside a <textarea> is sample content, not page markup.

    The verify page shows deliberately broken HTML so a reader can run the checks on
    it. Flagging that sample as a violation would be the audit reporting its own
    documentation.
    """
    import re as _re
    html = _re.sub(r"<textarea\b[^>]*>.*?</textarea>", "", html, flags=_re.S | _re.I)
    # A checker's own patterns are not violations. The verify page's lab contains the
    # regexes it tests with, including the strings they look for.
    return _re.sub(r"<script\b[^>]*>.*?</script>", "", html, flags=_re.S | _re.I)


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
        body = _strip_textareas(open(p, encoding="utf-8").read())
        for pattern, label in banned:
            if re.search(pattern, body):
                fail(f"{page}: banned content ({label})")
    ok("banned content")


def check_python():
    for name in ("decide.py", "audit.py", "build_site.py", "make_icons.py", "contrast_audit.py"):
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


def check_stated_counts():
    """Numbers written in prose must match the data they describe."""
    routes = len(json.load(open(os.path.join(DATA, "routes.json")))["routes"])
    fonts = len(json.load(open(os.path.join(DATA, "fonts.json")))["fonts"])
    pairs = len(json.load(open(os.path.join(DATA, "pairings.json")))["pairings"])
    gates = open(os.path.join(SKILL, "references", "gates.md"), encoding="utf-8").read()
    tiers = {t: len(re.findall(r"^\| " + t + r"\d", gates, re.M)) for t in ("f", "r", "s")}
    refs = len([f for f in REQUIRED_SKILL_REFS])
    readme = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    expect = [
        (f"{routes} visual directions", "route count"),
        (f"{fonts} font records", "font count"),
        (f"{pairs} curated pairings", "pairing count"),
        (f"{refs} references", "reference count"),
    ]
    for needle, label in expect:
        if needle not in readme:
            fail(f"README does not state the current {label} ({needle})")
    words = {"f": "floor", "r": "reflex", "s": "finish"}
    for tier, n in tiers.items():
        if str(n) not in readme and words[tier] not in readme:
            warn(f"README does not mention the {words[tier]} tier count ({n})")
    ok("stated counts")


def check_evals():
    t = os.path.join(ROOT, "evals", "trigger.json")
    q = os.path.join(ROOT, "evals", "quality.json")
    for p in (t, q):
        if not os.path.exists(p):
            return fail(f"missing eval file {os.path.basename(p)}")
    trig = json.load(open(t, encoding="utf-8"))
    qs = trig.get("queries", [])
    if len(qs) < 20:
        fail(f"trigger eval needs at least 20 queries, found {len(qs)}")
    pos = sum(1 for x in qs if x.get("should_trigger"))
    neg = len(qs) - pos
    if pos < 8 or neg < 8:
        fail(f"trigger eval split is {pos} positive / {neg} negative; want at least 8 each")
    ids = [x["id"] for x in qs]
    if len(ids) != len(set(ids)):
        fail("duplicate eval query ids")
    qual = json.load(open(q, encoding="utf-8"))
    for case in qual.get("cases", []):
        fx = os.path.join(ROOT, case["fixture"])
        if not os.path.exists(fx):
            fail(f"quality case {case['id']} fixture missing")
    ok("evals")


def check_package():
    pkg = os.path.join(ROOT, "ferrule")
    if not os.path.isdir(pkg):
        return fail("missing ferrule/ package")
    for mod in ("cli.py", "yamlish.py", "engine/intent.py", "engine/rules.py",
                "engine/discovery.py", "engine/contrast.py", "engine/proof.py",
                "engine/route.py", "engine/browser.py", "engine/planner.py",
                "engine/lookup.py", "engine/lint.py", "engine/critique.py",
                "adapters/registry.py", "adapters/install.py",
                "integrations/mcp/server.py"):
        path = os.path.join(pkg, mod)
        if not os.path.exists(path):
            fail(f"missing module {mod}")
            continue
        r = subprocess.run([sys.executable, "-m", "py_compile", path], capture_output=True)
        if r.returncode != 0:
            fail(f"{mod} does not compile")
    schema = os.path.join(pkg, "schemas", "intent.schema.json")
    if os.path.exists(schema):
        try:
            json.load(open(schema, encoding="utf-8"))
        except json.JSONDecodeError:
            fail("intent.schema.json is not valid JSON")
    else:
        fail("missing ferrule/schemas/intent.schema.json")
    ok("package modules")


def check_adapters():
    """An adapter may not claim native skill support without paths and a date."""
    sys.path.insert(0, ROOT)
    try:
        from ferrule.adapters import registry
    except Exception as exc:
        return fail(f"cannot import adapter registry: {exc}")
    for a in registry.all_adapters():
        if a.level not in ("FULL", "PARTIAL", "ADAPTER", "MCP", "MANUAL"):
            fail(f"adapter {a.id} has unknown level {a.level}")
        if a.level == "FULL":
            if not a.skill_paths.get("workspace") and not a.skill_paths.get("global"):
                fail(f"adapter {a.id} claims FULL with no skill paths")
            if a.verified == "pending" or not a.source_urls:
                fail(f"adapter {a.id} claims FULL without verification")
        for scope in ("global", "workspace"):
            for rel in a.instruction_files.get(scope, []):
                if rel.startswith("/") or ".." in rel:
                    fail(f"adapter {a.id} has an unsafe instruction path {rel}")
    ok("adapters")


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
    if "ferrule.izynu.dev" in body:
        fail("canonical URLs still point at the placeholder domain")
    if "https://izynu.github.io/Ferrule/" not in body:
        fail("canonical URLs do not point at the live site")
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
    check_package()
    check_adapters()
    check_evals()
    check_stated_counts()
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
