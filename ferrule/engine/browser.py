"""Browser reality engine.

Optional. Uses Playwright when it is installed; otherwise every function returns
`available: False` with a reason, and callers report UNVERIFIED rather than pretending
the check ran.

The engine inspects a served page at several viewports and reports what the DOM and
computed styles actually say: overflow, contrast of real text, focusability, layout
shift from fonts, and the state of interactive controls. It never mutates the page.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
from dataclasses import dataclass, field, asdict

VIEWPORTS = [
    ("mobile-320", 320, 800),
    ("mobile-390", 390, 844),
    ("tablet-768", 768, 1024),
    ("laptop-1280", 1280, 800),
    ("desktop-1440", 1440, 900),
]

PROBE = r"""
() => {
  const cw = document.documentElement.clientWidth;
  const overflowing = [...document.querySelectorAll('body *')].filter(el => {
    const r = el.getBoundingClientRect();
    if (r.width === 0 || getComputedStyle(el).position === 'fixed') return false;
    return r.right > cw + 1 || r.left < -1;
  }).slice(0, 20).map(el => ({
    tag: el.tagName.toLowerCase(),
    cls: String(el.className || '').slice(0, 60),
    right: Math.round(el.getBoundingClientRect().right)
  }));

  const textNodes = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const seen = new Set();
  let node;
  while ((node = walker.nextNode()) && textNodes.length < 120) {
    const t = (node.textContent || '').trim();
    if (t.length < 2) continue;
    let el = node.parentElement;
    if (!el || seen.has(el)) continue;
    seen.add(el);
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none' || parseFloat(cs.opacity) < 0.05) continue;
    textNodes.push({
      text: t.slice(0, 40),
      color: cs.color,
      background: cs.backgroundColor,
      size: parseFloat(cs.fontSize),
      weight: cs.fontWeight,
      tag: el.tagName.toLowerCase()
    });
  }

  const focusables = [...document.querySelectorAll('a[href], button, input, select, textarea, [tabindex]')]
    .filter(el => el.tabIndex >= 0 && !el.disabled)
    .map(el => ({
      tag: el.tagName.toLowerCase(),
      name: (el.getAttribute('aria-label') || el.textContent || el.id || '').trim().slice(0, 40),
      hasVisibleFocus: (() => {
        el.focus();
        const s = getComputedStyle(el);
        return s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0;
      })(),
      tabindex: el.tabIndex
    }));

  const fonts = performance.getEntriesByType('resource')
    .filter(e => e.initiatorType === 'css' || /woff|ttf|otf/.test(e.name))
    .map(e => e.name.split('/').pop());

  return {
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: cw,
    overflowing,
    textNodes,
    focusables,
    fontResources: fonts,
    headings: [...document.querySelectorAll('h1,h2,h3,h4,h5,h6')].map(h => h.tagName.toLowerCase()),
    landmarks: {
      main: document.querySelectorAll('main').length,
      nav: document.querySelectorAll('nav').length,
      header: document.querySelectorAll('header').length,
      footer: document.querySelectorAll('footer').length
    },
    lang: document.documentElement.lang || '',
    title: document.title || ''
  };
}
"""


@dataclass
class BrowserReport:
    available: bool
    reason: str = ""
    url: str = ""
    viewports: dict = field(default_factory=dict)
    console_errors: list = field(default_factory=list)
    failed_requests: list = field(default_factory=list)

    def as_dict(self):
        return asdict(self)


_PROBE_STATE: dict = {}


def available() -> tuple[bool, str]:
    """Import alone is not enough: a broken driver must be reported, not assumed.

    The result is cached after a real launch attempt so repeated calls do not pay for
    a browser start.
    """
    if "ok" in _PROBE_STATE:
        return _PROBE_STATE["ok"], _PROBE_STATE["reason"]
    try:
        import playwright  # noqa: F401
    except ImportError:
        _PROBE_STATE.update(ok=False, reason="playwright is not installed; `pip install ferrule-skill[browser]`")
        return False, _PROBE_STATE["reason"]
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            b = _launch(pw)
            b.close()
        _PROBE_STATE.update(ok=True, reason="")
    except Exception as exc:
        _PROBE_STATE.update(ok=False,
                            reason=f"playwright is installed but its browser driver failed: {type(exc).__name__}")
    return _PROBE_STATE["ok"], _PROBE_STATE["reason"]


def serve(directory: str, port: int = 0):
    """Start a static server on an ephemeral port. Returns (process, base_url)."""
    import http.server
    import threading

    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=directory, **kw)

        def log_message(self, *a):
            pass

    sock = socket.socket()
    sock.bind(("127.0.0.1", port))
    actual = sock.getsockname()[1]
    sock.close()
    httpd = http.server.HTTPServer(("127.0.0.1", actual), Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, f"http://127.0.0.1:{actual}/"


def inspect(url: str, headings_only: bool = False, timeout_ms: int = 20000) -> BrowserReport:
    ok, reason = available()
    if not ok:
        return BrowserReport(available=False, reason=reason, url=url)
    from playwright.sync_api import sync_playwright

    report = BrowserReport(available=True, url=url)
    try:
        with sync_playwright() as pw:
            browser = _launch(pw)
            try:
                for name, w, h in VIEWPORTS:
                    ctx = browser.new_context(viewport={"width": w, "height": h},
                                              reduced_motion="reduce")
                    page = ctx.new_page()
                    errors = []
                    page.on("console", lambda m, e=errors: e.append(m.text) if m.type == "error" else None)
                    page.on("pageerror", lambda exc, e=errors: e.append(str(exc)))
                    failed = []
                    page.on("requestfailed",
                            lambda r, f=failed: f.append({"url": r.url, "error": r.failure}))
                    try:
                        page.goto(url, wait_until="networkidle", timeout=timeout_ms)
                        data = page.evaluate(PROBE)
                    except Exception as exc:  # a timeout on one viewport must not lose the rest
                        data = {"error": f"{type(exc).__name__}: {exc}"}
                        report.console_errors.extend(errors)
                    report.viewports[name] = data
                    report.console_errors.extend(e for e in errors if e not in report.console_errors)
                    report.failed_requests.extend(failed)
                    ctx.close()
            finally:
                browser.close()
    except Exception as exc:
        return BrowserReport(available=False, reason=f"browser failed: {exc}", url=url)
    return report


def _launch(pw):
    """Prefer a system Chromium; fall back to Playwright's own download."""
    for path in ("/usr/bin/chromium", "/usr/bin/chromium-browser", "/usr/bin/google-chrome"):
        if os.path.exists(path):
            return pw.chromium.launch(executable_path=path, args=["--no-sandbox"])
    return pw.chromium.launch()


def check_viewport(report: BrowserReport) -> dict:
    """Worst-case overflow across viewports."""
    worst = None
    for name, data in report.viewports.items():
        if not isinstance(data, dict) or "scrollWidth" not in data:
            continue
        over = data["scrollWidth"] - data["clientWidth"]
        if over > 1 and (worst is None or over > worst[1]):
            worst = (name, over, data.get("overflowing", []))
    return {"overflow": worst is not None, "detail": worst}


def check_focus(report: BrowserReport) -> dict:
    """Focus is measured from a real Tab walk, because :focus-visible is pointer-aware.

    A programmatic .focus() never matches :focus-visible, so measuring that way would
    report a false failure on every link. Only the keyboard walk is trustworthy.
    """
    missing = []
    total = 0
    for name, data in report.viewports.items():
        if not isinstance(data, dict):
            continue
        for f in data.get("focusWalk", []):
            total += 1
            if not f.get("outlineVisible"):
                missing.append(f"{f['tag']}:{f['name']}")
    return {"total": total, "without_focus": missing[:10], "count": len(missing),
            "method": "tab walk", "measured": total > 0}


def _first_good(report: BrowserReport) -> dict:
    for name in ("laptop-1280", "desktop-1440", "tablet-768", "mobile-390", "mobile-320"):
        d = report.viewports.get(name)
        if isinstance(d, dict) and "landmarks" in d:
            return d
    for d in report.viewports.values():
        if isinstance(d, dict) and "landmarks" in d:
            return d
    return {}


def check_landmarks(report: BrowserReport) -> dict:
    data = _first_good(report)
    lm = data.get("landmarks") or {}
    return {"landmarks": lm,
            "ok": lm.get("main") == 1 and lm.get("nav", 0) >= 1 and bool(data.get("lang"))}


def check_console(report: BrowserReport) -> dict:
    return {"errors": report.console_errors, "failed_requests": report.failed_requests,
            "clean": not report.console_errors and not report.failed_requests}


def check_contrast_rendered(report: BrowserReport) -> dict:
    """Contrast of the text the browser actually painted, against its own background."""
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))))
    from ferrule.engine import contrast as C

    failures = []
    checked = 0
    seen_text = set()
    for name, data in report.viewports.items():
        if not isinstance(data, dict):
            continue
        for tn in data.get("textNodes", []):
            key = (tn.get("text"), tuple(sorted([str(tn.get("color")), str(tn.get("background"))])))
            if key in seen_text:
                continue
            seen_text.add(key)
            fg = _parse(tn.get("color"))
            bg = _parse(tn.get("background"))
            if not fg or not bg or bg[3] < 0.9:
                continue  # a transparent background inherits; not measurable from computed style alone
            checked += 1
            ratio = C.wcag_ratio(fg[:3], bg[:3])
            large = tn.get("size", 16) >= 24
            need = 3.0 if large else 4.5
            if ratio < need:
                failures.append({"viewport": name, "text": tn.get("text"),
                                 "ratio": round(ratio, 2), "need": need})
    return {"checked": checked, "failures": failures[:12], "count": len(failures)}


def _parse(css: str):
    """Parse rgb(), rgba() or oklab() into linear-light RGB plus alpha.

    Chromium reports computed colours in the author's colour space, so an OKLCH
    palette comes back as oklab(). Both forms must be understood or contrast reads
    as unmeasurable on exactly the palettes this engine recommends.
    """
    import re
    if not css:
        return None
    m = re.match(r"oklab\(\s*([\d.]+)\s+([-\d.e]+)\s+([-\d.e]+)(?:\s*/\s*([\d.]+))?\s*\)", css)
    if m:
        from . import contrast as C
        L, a, b2 = float(m.group(1)), float(m.group(2)), float(m.group(3))
        alpha = float(m.group(4)) if m.group(4) else 1.0
        rgb = C.oklab_to_linear((L, a, b2))
        return (max(0.0, rgb[0]), max(0.0, rgb[1]), max(0.0, rgb[2]), alpha)
    m = re.match(r"rgba?\(\s*([\d.]+)[ ,]+([\d.]+)[ ,]+([\d.]+)(?:[ ,/]+([\d.]+))?", css)
    if not m:
        return None
    r, g, b = (float(m.group(i)) for i in (1, 2, 3))
    a = float(m.group(4)) if m.group(4) else 1.0

    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return (lin(r), lin(g), lin(b), a)


def node_probe_path() -> str | None:
    """Path to the bundled Node probe, if it is present next to the package."""
    here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    for candidate in (
        os.path.join(here, "integrations", "playwright", "probe.js"),
        os.path.join(os.path.dirname(here), "integrations", "playwright", "probe.js"),
    ):
        if os.path.exists(candidate):
            return candidate
    return None


def node_available() -> tuple[bool, str]:
    import shutil
    if not shutil.which("node"):
        return False, "node is not installed"
    probe = node_probe_path()
    if not probe:
        return False, "probe.js not found; install from the repository rather than a wheel"
    if not os.path.isdir(os.path.join(os.path.dirname(probe), "node_modules", "playwright-core")):
        return False, "playwright-core is not installed; run npm install in integrations/playwright"
    return True, ""


def inspect_via_node(url: str, timeout_ms: int = 20000) -> BrowserReport:
    """Drive the bundled Node probe. Used when the Python backend is unavailable."""
    ok, reason = node_available()
    if not ok:
        return BrowserReport(available=False, reason=reason, url=url)
    job = {"url": url, "timeout_ms": timeout_ms,
           "viewports": [[n, w, h] for n, w, h in VIEWPORTS]}
    try:
        proc = subprocess.run(
            ["node", node_probe_path()],
            input=json.dumps(job), capture_output=True, text=True, timeout=timeout_ms / 1000 + 30)
    except subprocess.TimeoutExpired:
        return BrowserReport(available=False, reason="node probe timed out", url=url)
    line = next((l for l in proc.stdout.splitlines() if l.strip().startswith("{")), "")
    if not line:
        return BrowserReport(available=False, reason=(proc.stderr or "no output")[:200] + " || stdout:" + proc.stdout[:120], url=url)
    try:
        data = json.loads(line)
    except json.JSONDecodeError:
        return BrowserReport(available=False, reason="probe returned invalid JSON", url=url)
    if not data.get("ok"):
        return BrowserReport(available=False, reason=data.get("reason", "probe failed"), url=url)
    report = BrowserReport(available=True, url=url, viewports=data.get("viewports", {}))
    report.console_errors = data.get("console", [])
    report.failed_requests = data.get("failed", [])
    return report


def full_report(directory: str) -> dict:
    """Serve a directory, inspect it, and summarise every browser check.

    Tries the Python binding first, then the Node probe. The backend used is reported
    so a reader knows which path produced the numbers.
    """
    httpd, base = serve(directory)
    try:
        entry = "index.html" if os.path.exists(os.path.join(directory, "index.html")) else ""
        py_ok, py_reason = available()
        if py_ok:
            backend = "python"
            report = inspect(base + entry)
        else:
            backend = "node"
            report = BrowserReport(available=False, reason=py_reason, url=base + entry)
        if not report.available:
            report = inspect_via_node(base + entry)
            backend = "node"
    finally:
        httpd.shutdown()
    if not report.available:
        return {"available": False, "reason": report.reason}
    return {
        "available": True,
        "backend": backend,
        "url": report.url,
        "viewports": list(report.viewports),
        "overflow": check_viewport(report),
        "focus": check_focus(report),
        "landmarks": check_landmarks(report),
        "console": check_console(report),
        "contrast": check_contrast_rendered(report),
        "report": report.as_dict(),
    }
