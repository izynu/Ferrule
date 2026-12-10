"""Design-system discovery.

Walk a project and report what design decisions already exist: tokens, colours,
type, spacing, breakpoints, component library, CSS architecture. Ferrule uses this to
respect an existing system rather than replace it with a fashionable default.

The scan is conservative. It reads files and parses text; it never executes project
code and never writes. Every finding carries the file it came from so a human can
check it.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field, asdict

SKIP_DIRS = {
    "node_modules", ".git", "dist", "build", ".next", ".nuxt", ".svelte-kit",
    "vendor", "__pycache__", ".venv", "venv", "coverage", ".cache", ".turbo",
    ".parcel-cache", "target", ".ferrule",
}
STYLE_EXT = {".css", ".scss", ".sass", ".less", ".pcss", ".postcss"}
CONFIG_HINTS = {
    "tailwind": ("tailwind.config.js", "tailwind.config.ts", "tailwind.config.mjs", "tailwind.config.cjs"),
    "postcss": ("postcss.config.js", "postcss.config.mjs", "postcss.config.cjs"),
    "vite": ("vite.config.js", "vite.config.ts", "vite.config.mjs"),
    "next": ("next.config.js", "next.config.ts", "next.config.mjs"),
    "nuxt": ("nuxt.config.js", "nuxt.config.ts"),
    "svelte": ("svelte.config.js", "svelte.config.ts"),
    "angular": ("angular.json",),
    "storybook": (".storybook/main.js", ".storybook/main.ts"),
    "style-dictionary": ("style-dictionary.config.js", "style-dictionary.config.json"),
}
FRAMEWORKS = {
    "react": "react", "next": "next", "vue": "vue", "nuxt": "nuxt", "svelte": "svelte",
    "angular": "@angular/core", "@remix-run/react": "remix", "astro": "astro",
    "solid-js": "solid", "preact": "preact", "qwik": "@builder.io/qwik",
    "react-native": "react-native", "expo": "expo", "electron": "electron", "tauri": "@tauri-apps/api",
}
UI_LIBS = {
    "shadcn": ("components.json",),
    "chakra": ("@chakra-ui/react",), "mantine": ("@mantine/core",), "mui": ("@mui/material",),
    "radix": ("@radix-ui/react-dialog",), "headlessui": ("@headlessui/react",),
    "bootstrap": ("bootstrap",), "bulma": ("bulma",),
    "ant": ("antd",), "carbon": ("@carbon/react",), "spectrum": ("@spectrum-css/page",),
}

VAR_RE = re.compile(r"(--[a-zA-Z][\w-]*)\s*:\s*([^;{}]+)[;}]")
HEX_RE = re.compile(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})\b")
FONT_FAMILY_RE = re.compile(r"font-family\s*:\s*([^;}{]+)")
MEDIA_RE = re.compile(r"@media[^{]*\(\s*(?:min|max)-width\s*:\s*([\d.]+)(px|em|rem)")
TOKEN_FILE_RE = re.compile(r"(tokens?|theme|variables|design-tokens)\.(json|css|scss|js|ts)$", re.I)


@dataclass
class Finding:
    kind: str
    value: str
    source: str
    detail: str = ""


@dataclass
class DesignSystem:
    root: str
    frameworks: list[str] = field(default_factory=list)
    ui_libraries: list[str] = field(default_factory=list)
    tokens: dict[str, str] = field(default_factory=dict)
    token_files: list[str] = field(default_factory=list)
    colours: list[str] = field(default_factory=list)
    font_families: list[str] = field(default_factory=list)
    breakpoints: list[str] = field(default_factory=list)
    style_files: int = 0
    files_scanned: int = 0
    findings: list[Finding] = field(default_factory=list)
    theme_modes: list[str] = field(default_factory=list)

    def as_dict(self):
        d = asdict(self)
        d["findings"] = [asdict(f) for f in self.findings]
        return d

    def summary(self) -> list[str]:
        out = []
        out.append(f"framework: {', '.join(self.frameworks) or 'none detected'}")
        out.append(f"ui library: {', '.join(self.ui_libraries) or 'none detected'}")
        out.append(f"tokens: {len(self.tokens)} across {len(self.token_files)} file(s)")
        out.append(f"colours: {len(self.colours)} distinct")
        out.append(f"font families: {len(self.font_families)}")
        out.append(f"breakpoints: {', '.join(self.breakpoints) or 'none declared'}")
        out.append(f"scope: {self.files_scanned} files scanned, {self.style_files} stylesheets")
        if self.theme_modes:
            out.append(f"theme modes: {', '.join(self.theme_modes)}")
        return out


def _walk(root: str, limit: int = 4000):
    seen = 0
    for base, dirs, names in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
        for n in sorted(names):
            seen += 1
            if seen > limit:
                return
            yield os.path.join(base, n)


def _read(path: str, cap: int = 400_000) -> str:
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read(cap)
    except OSError:
        return ""


def _package_json(root: str):
    p = os.path.join(root, "package.json")
    if not os.path.exists(p):
        return {}
    try:
        return json.loads(_read(p))
    except json.JSONDecodeError:
        return {}


def discover(root: str) -> DesignSystem:
    root = os.path.abspath(root)
    ds = DesignSystem(root=root)
    pkg = _package_json(root)
    deps = {}
    for key in ("dependencies", "devDependencies", "peerDependencies"):
        deps.update(pkg.get(key) or {})

    for name, probe in FRAMEWORKS.items():
        if probe in deps or any(k.startswith(probe + "/") for k in deps):
            ds.frameworks.append(name)
    # a bare react app is react, not "react plus next" unless next is installed
    if "next" in ds.frameworks and "react" in ds.frameworks:
        ds.frameworks.remove("react")

    for name, probes in UI_LIBS.items():
        if any(os.path.exists(os.path.join(root, p)) for p in probes if p.startswith(("components.json",))):
            ds.ui_libraries.append(name)
            continue
        if any(p in deps for p in probes if not p.endswith(".json")):
            ds.ui_libraries.append(name)

    for tool, names in CONFIG_HINTS.items():
        for n in names:
            if os.path.exists(os.path.join(root, n)):
                ds.findings.append(Finding("config", tool, n))
                break

    colours: set[str] = set()
    families: set[str] = set()
    breakpoints: set[str] = set()

    for path in _walk(root):
        ext = os.path.splitext(path)[1].lower()
        name = os.path.basename(path)
        if not ext:
            continue
        if ext in STYLE_EXT:
            ds.style_files += 1
            text = _read(path)
            ds.files_scanned += 1
            rel = os.path.relpath(path, root)
            for m in VAR_RE.finditer(text):
                k, v = m.group(1), m.group(2).strip()
                if len(v) <= 120:
                    ds.tokens.setdefault(k, v)
            if TOKEN_FILE_RE.search(name):
                ds.token_files.append(rel)
            for m in HEX_RE.finditer(text):
                colours.add(m.group(0).lower())
            for m in FONT_FAMILY_RE.finditer(text):
                families.add(m.group(1).strip().strip("'\""))
            for m in MEDIA_RE.finditer(text):
                breakpoints.add(f"{m.group(1)}{m.group(2)}")
            if "prefers-color-scheme: dark" in text or '[data-theme="dark"]' in text or ".dark" in text:
                if "dark" not in ds.theme_modes:
                    ds.theme_modes.append("dark")
            if "prefers-color-scheme: light" in text or '[data-theme="light"]' in text:
                if "light" not in ds.theme_modes:
                    ds.theme_modes.append("light")
        elif ext == ".json" and TOKEN_FILE_RE.search(name):
            text = _read(path)
            ds.files_scanned += 1
            try:
                data = json.loads(text)
            except json.JSONDecodeError:
                continue
            for k, v in _flatten_tokens(data):
                ds.tokens.setdefault(k, v)
                if isinstance(v, str) and v.startswith("#"):
                    colours.add(v.lower())
            ds.token_files.append(os.path.relpath(path, root))

    ds.colours = sorted(colours)[:400]
    ds.font_families = sorted(f for f in families if f and not f.startswith("var(") and len(f) < 120)
    ds.breakpoints = sorted(breakpoints, key=_bp_key)
    ds.token_files = sorted(set(ds.token_files))

    # integrity notes the caller surfaces rather than silently fixing
    dupes = {}
    for k, v in ds.tokens.items():
        dupes.setdefault(v, []).append(k)
    for value, keys in dupes.items():
        if len(keys) > 1 and value.startswith("#"):
            ds.findings.append(Finding("duplicate-token-value", value, ", ".join(sorted(keys)[:6]),
                                       f"{len(keys)} tokens share this value"))
    if len(ds.font_families) > 3:
        ds.findings.append(Finding("font-sprawl", str(len(ds.font_families)),
                                   "stylesheets", "more than three families; check for drift"))
    return ds


def _flatten_tokens(data, prefix=""):
    if isinstance(data, dict):
        if "$value" in data:
            yield prefix, data["$value"]
            return
        for k, v in data.items():
            key = f"{prefix}.{k}" if prefix else k
            if isinstance(v, (dict, list)):
                yield from _flatten_tokens(v, key)
            else:
                yield key, v
    elif isinstance(data, list):
        for i, v in enumerate(data):
            yield from _flatten_tokens(v, f"{prefix}[{i}]")


def _bp_key(bp: str):
    num = re.match(r"[\d.]+", bp)
    unit = bp[len(num.group(0)):] if num else ""
    scale = {"px": 1, "em": 16, "rem": 16, "": 1}.get(unit, 1)
    return float(num.group(0)) * scale if num else 0
