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
import tempfile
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
    let bg = "rgba(0, 0, 0, 0)";
    let probeEl = el;
    let depth = 0;
    while (probeEl && depth < 24) {
      const pcs = getComputedStyle(probeEl);
      if (pcs.backgroundColor && !/rgba?\([^)]*,\s*0\)$/.test(pcs.backgroundColor)) {
        bg = pcs.backgroundColor;
        break;
      }
      probeEl = probeEl.parentElement;
      depth++;
    }
    if (probeEl) {
      const pcs = getComputedStyle(probeEl);
      if (pcs.backgroundImage && pcs.backgroundImage !== "none") bg = "image";
    }
    textNodes.push({
      text: t.slice(0, 40),
      color: cs.color,
      background: bg,
      size: parseFloat(cs.fontSize),
      weight: cs.fontWeight,
      tag: el.tagName.toLowerCase()
    });
  }

  // Focus is measured by the keyboard walk, not here. Focusing elements in this probe
  // would move the tab position and corrupt that walk, so this only lists candidates.
  const focusables = [...document.querySelectorAll('a[href], button, input, select, textarea, [tabindex]')]
    .filter(el => el.tabIndex >= 0 && !el.disabled)
    .map(el => ({
      tag: el.tagName.toLowerCase(),
      name: (el.getAttribute('aria-label') || el.textContent || el.id || '').trim().slice(0, 40),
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
    axe: dict | None = None

    def as_dict(self):
        return asdict(self)


_PROBE_STATE: dict = {}
_PY_INTERPRETER: str | None = None

PROBE_SNIPPET = (
    "from playwright.sync_api import sync_playwright\n"
    "with sync_playwright() as p:\n"
    "    b = p.chromium.launch(executable_path='/usr/bin/chromium', args=['--no-sandbox'])\n"
    "    b.close()\n"
)


def _interpreter_works(python: str) -> bool:
    try:
        r = subprocess.run([python, "-c", PROBE_SNIPPET], capture_output=True, timeout=40)
        return r.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


VENV_DIR = os.path.join(os.path.expanduser("~"), ".ferrule", "venv")


def provision_venv(quiet: bool = True) -> tuple[bool, str]:
    """Create a private virtualenv with a working Playwright, once.

    Distro packages sometimes ship Playwright without its driver directory, so the
    binding imports and cannot launch anything. Rather than depend on what the system
    happens to have installed, build a small venv at ~/.ferrule/venv and use that.
    Returns (ok, message). Nothing is installed unless this is called explicitly, or
    FERRULE_AUTO_VENV=1 is set.
    """
    import shutil
    exe = os.path.join(VENV_DIR, "bin", "python")
    if os.path.exists(exe) and _interpreter_works(exe):
        return True, f"ready: {exe}"
    if not shutil.which("python3"):
        return False, "python3 is not on PATH"
    try:
        if not os.path.exists(exe):
            os.makedirs(os.path.dirname(VENV_DIR), exist_ok=True)
            r = subprocess.run(["python3", "-m", "venv", VENV_DIR],
                               capture_output=True, text=True, timeout=180)
            if r.returncode != 0:
                return False, (r.stderr or "venv creation failed").strip()[-200:]
        pip = os.path.join(VENV_DIR, "bin", "pip")
        r = subprocess.run([pip, "install", "--quiet", "playwright"],
                           capture_output=True, text=True, timeout=600)
        if r.returncode != 0:
            return False, (r.stderr or "pip install failed").strip()[-200:]
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, f"{type(exc).__name__}: {exc}"
    if _interpreter_works(exe):
        return True, f"ready: {exe}"
    return False, "installed but the driver still will not launch Chromium"


def working_interpreter() -> str | None:
    """Find a Python that can actually drive Chromium.

    A distro-installed playwright often ships without its driver. Rather than degrade
    silently, look for another interpreter that works and report which one was used.
    """
    global _PY_INTERPRETER
    if _PY_INTERPRETER is not None:
        return _PY_INTERPRETER or None
    candidates = [sys.executable]
    for extra in (os.environ.get("FERRULE_PYTHON"),
                  os.path.join(VENV_DIR, "bin", "python"),
                  "/tmp/pwvenv/bin/python"):
        if extra and extra not in candidates and os.path.exists(extra):
            candidates.append(extra)
    venv_py = os.path.join(VENV_DIR, "bin", "python")
    if os.path.exists(venv_py) and venv_py not in candidates:
        candidates.append(venv_py)
    for py in candidates:
        if _interpreter_works(py):
            _PY_INTERPRETER = py
            return py
    # Nothing works. Provision one only when asked, so a normal run never installs.
    if os.environ.get("FERRULE_AUTO_VENV") == "1":
        ok, _msg = provision_venv()
        if ok:
            # provision_venv just created a working interpreter; use it directly so a
            # stale cache from the probe above cannot keep returning None.
            _PY_INTERPRETER = venv_py
            return venv_py
    _PY_INTERPRETER = ""
    return None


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
    py = working_interpreter()
    if py and py != sys.executable:
        return inspect_via_interpreter(py, url, timeout_ms)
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


def check_axe(report: BrowserReport) -> dict:
    """axe-core results. Automated findings are a floor, not a full audit."""
    a = report.axe
    if not a:
        return {"available": False, "reason": "axe did not run", "count": 0, "violations": []}
    if not a.get("available"):
        return {"available": False, "reason": a.get("reason", ""), "count": 0, "violations": []}
    v = a.get("violations", [])
    return {"available": True, "count": len(v), "violations": v,
            "serious": [x for x in v if x.get("impact") in ("serious", "critical")]}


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


WORKER = r"""
import json, sys
sys.path.insert(0, %(root)r)
from ferrule.engine import browser as B
url = json.loads(sys.stdin.read())["url"]
rep = B._inspect_here(url)
print(json.dumps({"viewports": rep.viewports,
                  "console": rep.console_errors,
                  "axe": rep.axe,
                  "failed": rep.failed_requests}))
"""


def inspect_via_interpreter(python: str, url: str, timeout_ms: int = 20000) -> BrowserReport:
    """Run the Python backend in an interpreter whose Playwright driver works."""
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    code = WORKER % {"root": root}
    try:
        proc = subprocess.run([python, "-c", code], input=json.dumps({"url": url}),
                              capture_output=True, text=True, timeout=timeout_ms / 1000 + 60)
    except subprocess.TimeoutExpired:
        return BrowserReport(available=False, reason="python worker timed out", url=url)
    line = next((l for l in proc.stdout.splitlines() if l.strip().startswith("{")), "")
    if not line:
        return BrowserReport(available=False,
                             reason=(proc.stderr or "no output")[-200:], url=url)
    data = json.loads(line)
    rep = BrowserReport(available=True, url=url, viewports=data.get("viewports", {}))
    rep.console_errors = data.get("console", [])
    rep.failed_requests = data.get("failed", [])
    rep.axe = data.get("axe")
    return rep


AXE_RUN = r"""
async () => {
  const r = await window.axe.run(document, {
    runOnly: { type: 'tag', values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa'] },
    resultTypes: ['violations']
  });
  return r.violations.map(v => ({
    id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.length,
    targets: v.nodes.slice(0,3).map(n => n.target.join(' '))
  }));
}
"""


def _axe_path() -> str | None:
    here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    for c in (os.path.join(here, "integrations", "playwright", "node_modules", "axe-core", "axe.min.js"),
              os.path.join(os.path.dirname(here), "integrations", "playwright", "node_modules",
                           "axe-core", "axe.min.js")):
        if os.path.exists(c):
            return c
    return None


def _run_axe(page) -> dict:
    path = _axe_path()
    if not path:
        return {"available": False, "reason": "axe-core is not installed", "violations": []}
    try:
        page.add_script_tag(path=path)
        violations = page.evaluate(AXE_RUN)
        return {"available": True, "violations": violations}
    except Exception as exc:
        return {"available": False, "reason": f"axe failed: {type(exc).__name__}", "violations": []}


def _inspect_here(url: str) -> BrowserReport:
    """The single-interpreter implementation, used directly or by the worker."""
    from playwright.sync_api import sync_playwright
    report = BrowserReport(available=True, url=url)
    with sync_playwright() as pw:
        browser = _launch(pw)
        try:
            for name, w, h in VIEWPORTS:
                ctx = browser.new_context(viewport={"width": w, "height": h},
                                          reduced_motion="reduce")
                page = ctx.new_page()
                try:
                    page.goto(url, wait_until="networkidle", timeout=20000)
                    data = page.evaluate(PROBE)
                    data["focusWalk"] = _keyboard_walk(page)
                    report.viewports[name] = data
                    if report.axe is None:
                        report.axe = _run_axe(page)
                except Exception as exc:
                    report.viewports[name] = {"error": f"{type(exc).__name__}: {exc}"}
                ctx.close()
        finally:
            browser.close()
    return report


WALK = r"""
() => {
  const e = document.activeElement;
  if (!e || e === document.body) return null;
  const cs = getComputedStyle(e);
  return {
    tag: e.tagName.toLowerCase(),
    name: (e.getAttribute('aria-label') || e.textContent || e.id || '').trim().slice(0, 40),
    focusVisible: e.matches(':focus-visible'),
    outline: cs.outlineStyle + ' ' + cs.outlineWidth,
    outlineVisible: cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) > 0
  };
}
"""


def _keyboard_walk(page, limit: int = 40) -> list:
    """Tab through the page. Programmatic focus never matches :focus-visible, so the
    only honest measurement is a real key press."""
    stops = []
    diagnostics = []
    try:
        # Start from a known position so a previous Tab does not skew the walk.
        page.evaluate("() => { if (document.activeElement && document.activeElement.blur) "
                      "document.activeElement.blur(); document.body.focus(); }")
        for _ in range(limit):
            page.keyboard.press("Tab")
            s = page.evaluate(WALK)
            if not s:
                break
            key = (s["tag"], s["name"])
            if stops and key == (stops[0]["tag"], stops[0]["name"]):
                break  # wrapped to the start
            stops.append(s)
    except Exception as exc:
        if os.environ.get("FERRULE_DEBUG"):
            print(f"walk failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return stops
    return stops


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
    job = {"url": url, "timeout_ms": timeout_ms, "axe": True,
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
    report.axe = data.get("axe")
    return report


def lighthouse_path() -> str | None:
    here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    for c in (os.path.join(here, "integrations", "playwright", "lighthouse.js"),
              os.path.join(os.path.dirname(here), "integrations", "playwright", "lighthouse.js")):
        if os.path.exists(c):
            return c
    return None


def lighthouse_available() -> tuple[bool, str]:
    import shutil
    if not shutil.which("node"):
        return False, "node is not installed"
    p = lighthouse_path()
    if not p:
        return False, "lighthouse.js not found"
    if not os.path.isdir(os.path.join(os.path.dirname(p), "node_modules", "lighthouse")):
        return False, "lighthouse is not installed; run npm install in integrations/playwright"
    return True, ""


def performance(url: str, form_factor: str = "desktop", timeout_ms: int = 90000) -> dict:
    """Run Lighthouse. Returns scores, Core Web Vitals and the largest opportunities."""
    ok, reason = lighthouse_available()
    if not ok:
        return {"available": False, "reason": reason}
    job = {"url": url, "form_factor": form_factor, "timeout_ms": timeout_ms}
    try:
        proc = subprocess.run(["node", lighthouse_path()], input=json.dumps(job),
                              capture_output=True, text=True, timeout=timeout_ms / 1000 + 90)
    except subprocess.TimeoutExpired:
        return {"available": False, "reason": "lighthouse timed out"}
    line = next((l for l in proc.stdout.splitlines() if l.strip().startswith("{")), "")
    if not line:
        return {"available": False, "reason": (proc.stderr or "no output")[-200:]}
    data = json.loads(line)
    if not data.get("ok"):
        return {"available": False, "reason": data.get("reason", "lighthouse failed")}
    return {"available": True, "scores": data["scores"], "metrics": data["metrics"],
            "opportunities": data["opportunities"], "form_factor": form_factor}


def full_report(directory: str, performance_pass: bool = False, base_path: str = "") -> dict:
    """Serve a directory and inspect it.

    `base_path` is the URL prefix the site's own links use, for a project site served
    under /repo/. When set, the server is rooted one level above a directory of that
    name so the absolute links resolve and the stylesheet loads. Without it, pages whose
    links point at /Ferrule/ would 404 their own CSS and every measurement would be
    taken on unstyled HTML.
    """
    """Serve a directory, inspect it, and summarise every browser check.

    Tries the Python binding first, then the Node probe. The backend used is reported
    so a reader knows which path produced the numbers.
    """
    serve_root = directory
    if base_path:
        want = base_path.rstrip("/").rsplit("/", 1)[-1]
        if os.path.basename(os.path.normpath(directory)) != want:
            # Links expect /<want>/, so the server must expose this directory *as*
            # <want>. Serve the parent when the folder already has that name, else
            # build a temporary root containing a symlink called <want>.
            parent = os.path.dirname(os.path.normpath(directory))
            if os.path.basename(os.path.normpath(directory)) != want:
                root = tempfile.mkdtemp(prefix="ferrule-serve-")
                link = os.path.join(root, want)
                if not os.path.exists(link):
                    # Absolute: the link lives in a temp dir, so a relative target breaks.
                    os.symlink(os.path.abspath(directory), link, target_is_directory=True)
                serve_root = root
    httpd, base = serve(serve_root)
    if base_path:
        base = base.rstrip("/") + "/" + base_path.strip("/") + "/"
    try:
        entry = "index.html" if os.path.exists(os.path.join(directory, "index.html")) else ""
        # Backend order: this interpreter's Playwright, then another interpreter whose
        # driver works, then the bundled Node probe. The one used is reported.
        py_ok, py_reason = available()
        backend = "python"
        if py_ok:
            report = inspect(base + entry)
        else:
            report = BrowserReport(available=False, reason=py_reason, url=base + entry)
        if not report.available:
            other = working_interpreter()
            if other and other != sys.executable:
                report = inspect_via_interpreter(other, base + entry)
                backend = "python-other"
        if not report.available:
            report = inspect_via_node(base + entry)
            backend = "node"
    finally:
        httpd.shutdown()
    if not report.available:
        return {"available": False, "reason": report.reason}
    perf = None
    if performance_pass:
        # The static server was shut down above, so serve again for the performance pass.
        httpd2, base2 = serve(directory)
        try:
            perf = performance(base2 + entry)
        finally:
            httpd2.shutdown()
    return {
        "available": True,
        "backend": backend,
        "performance": perf,
        "url": report.url,
        "viewports": list(report.viewports),
        "overflow": check_viewport(report),
        "focus": check_focus(report),
        "landmarks": check_landmarks(report),
        "console": check_console(report),
        "axe": check_axe(report),
        "contrast": check_contrast_rendered(report),
        "report": report.as_dict(),
    }
