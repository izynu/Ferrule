#!/usr/bin/env python3
"""Ferrule decision engine: deterministic color, type, routing, and audit checks.

Stdlib only. No network. Identical output for identical input.

Commands:
  palette   Seed a color, build an OKLCH ramp, emit tokens and contrast pairs.
  contrast  Compute WCAG 2.2 and APCA ratings for one or more pairs.
  theme     Build semantic light and dark tokens from a seed.
  route     Rank visual directions for a brief and audience.
  fonts     Filter and rank font families from the verified data layer.
  pair      Return curated pairings for a heading or context.
  audit     Scan markup and copy for mechanical anti-slop violations.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")


# ---------------------------------------------------------------- color math


def _srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _linear_to_srgb(c: float) -> float:
    c = max(0.0, min(1.0, c))
    return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1 / 2.4)) - 0.055


def parse_color(value: str) -> tuple[float, float, float]:
    """Return linear-light sRGB in 0..1. Accepts #rgb, #rrggbb, rgb(), oklch()."""
    v = value.strip().lower()
    if v.startswith("oklch("):
        body = v[6:-1].replace("%", "")
        parts = [p for p in re.split(r"[\s,]+", body) if p]
        L, C, H = float(parts[0]), float(parts[1]), float(parts[2])
        if L > 1.0:
            L /= 100.0
        return oklch_to_linear(L, C, H)
    if v.startswith("rgb("):
        nums = [float(p) for p in re.split(r"[\s,]+", v[4:-1].strip()) if p]
        return tuple(_srgb_to_linear(n / 255.0) for n in nums[:3])  # type: ignore
    if v.startswith("#"):
        v = v[1:]
        if len(v) == 3:
            v = "".join(ch * 2 for ch in v)
        if len(v) != 6:
            raise ValueError(f"unsupported hex color: {value}")
        return tuple(_srgb_to_linear(int(v[i : i + 2], 16) / 255.0) for i in (0, 2, 4))  # type: ignore
    raise ValueError(f"unsupported color: {value}")


def linear_to_hex(rgb: tuple[float, float, float]) -> str:
    out = []
    for c in rgb:
        n = round(_linear_to_srgb(c) * 255)
        out.append(f"{max(0, min(255, n)):02x}")
    return "#" + "".join(out)


M1 = (
    (0.4122214708, 0.5363325363, 0.0514459929),
    (0.2119034982, 0.6806995451, 0.1073969566),
    (0.0883024619, 0.2817188376, 0.6299787005),
)
M2 = (
    (0.2104542553, 0.7936177850, -0.0040720468),
    (1.9779984951, -2.4285922050, 0.4505937099),
    (0.0259040371, 0.7827717662, -0.8086757660),
)
M1_INV = (
    (4.0767416621, -3.3077115913, 0.2309699292),
    (-1.2684380046, 2.6097574011, -0.3413193965),
    (-0.0041960863, -0.7034186147, 1.7076147010),
)
M2_INV = (
    (1.0, 0.3963377774, 0.2158037573),
    (1.0, -0.1055613458, -0.0638541728),
    (1.0, -0.0894841775, -1.2914855480),
)


def _mat(m, v):
    return tuple(sum(m[i][j] * v[j] for j in range(3)) for i in range(3))


def linear_to_oklab(rgb):
    lms = _mat(M1, rgb)
    lms = tuple(math.copysign(abs(x) ** (1 / 3), x) for x in lms)
    return _mat(M2, lms)


def oklab_to_linear(lab):
    lms = _mat(M2_INV, lab)
    lms = tuple(x ** 3 for x in lms)
    return _mat(M1_INV, lms)


def oklch_to_linear(L, C, H):
    h = math.radians(H)
    return oklab_to_linear((L, C * math.cos(h), C * math.sin(h)))


def linear_to_oklch(rgb):
    L, a, b = linear_to_oklab(rgb)
    C = math.hypot(a, b)
    H = math.degrees(math.atan2(b, a)) % 360
    return L, C, H


def relative_luminance(rgb) -> float:
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]


def wcag_ratio(fg, bg) -> float:
    a = relative_luminance(fg)
    b = relative_luminance(bg)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


# APCA-W3 constants (public methodology, independently implemented).
APCA_BLACK = 0.022
APCA_WHITE = 1.414
APCA_NORM_BG = 0.56
APCA_NORM_TXT = 0.57
APCA_REV_TXT = 0.62
APCA_REV_BG = 0.65
APCA_LOW_CLIP = 0.1
APCA_DELTA_Y_MIN = 0.0005


def apca_luminance(rgb) -> float:
    # Input is already linear-light sRGB from parse_color().
    r, g, b = rgb
    return 0.2126729 * r + 0.7151522 * g + 0.0721750 * b


def apca(txt, bg) -> float:
    """Return signed APCA Lc. Positive for dark text on light bg."""
    y_txt = apca_luminance(txt)
    y_bg = apca_luminance(bg)
    if abs(y_bg - y_txt) < APCA_DELTA_Y_MIN:
        return 0.0
    if y_bg > y_txt:
        sapc = (y_bg ** APCA_NORM_BG - y_txt ** APCA_NORM_TXT) * 1.14
        out = 0.0 if sapc < APCA_LOW_CLIP else sapc - 0.027
    else:
        sapc = (y_bg ** APCA_REV_BG - y_txt ** APCA_REV_TXT) * 1.14
        out = 0.0 if sapc > -APCA_LOW_CLIP else sapc + 0.027
    return out * 100


# ---------------------------------------------------------------- ramps


def build_ramp(hue: float, peak_chroma: float, steps=11):
    """11-step 50..950 ramp. Lightness monotonic, chroma shaped as a bell."""
    anchors = [
        (0.975, 0.14), (0.950, 0.28), (0.900, 0.46), (0.820, 0.62),
        (0.710, 0.86), (0.630, 1.00), (0.550, 0.95), (0.470, 0.82),
        (0.380, 0.66), (0.300, 0.50), (0.210, 0.36),
    ]
    names = ["50", "100", "200", "300", "400", "500", "600", "700", "800", "900", "950"]
    out = {}
    for name, (L, c_factor) in zip(names, anchors):
        C = peak_chroma * c_factor
        out[name] = (L, C, hue)
    return out


def in_ui_band(L, C, hue) -> bool:
    """True when C is inside the UI band AND inside the sRGB-safe budget.

    A flat 0.06 to 0.16 band is not legal for every hue: at L 0.55, gold (h 85)
    tops out near 0.113 and teal (h 195) near 0.094. The band is therefore an
    upper bound, and the per-hue gamut budget is the binding constraint.
    """
    if not (0.55 <= L <= 0.75 and 0.06 <= C):
        return False
    return C <= min(0.16, 0.9 * max_chroma(L, hue)) + 1e-6


def max_chroma(L, hue) -> float:
    """Largest displayable sRGB chroma at this lightness and hue."""
    return clamp_chroma(L, 0.4, hue)


def clamp_chroma(L, C, hue):
    """Reduce chroma until the hue is displayable in sRGB at that lightness."""
    lo, hi = 0.0, C
    for _ in range(24):
        mid = (lo + hi) / 2
        rgb = oklch_to_linear(L, mid, hue)
        ok = all(-0.0005 <= c <= 1.0005 for c in rgb)
        if ok:
            lo = mid
        else:
            hi = mid
    return lo


def fmt_oklch(L, C, H) -> str:
    return f"oklch({L:.3f} {C:.3f} {H:.0f})"


# ---------------------------------------------------------------- data


def load(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as fh:
        return json.load(fh)


ROUTES = load("routes.json")["routes"]
FONT_DB = load("fonts.json")
PAIRINGS = load("pairings.json")
FONT_INDEX = {f["slug"]: f for f in FONT_DB["fonts"]}


# ---------------------------------------------------------------- commands


def cmd_palette(args):
    seed = parse_color(args.seed)
    L, C, H = linear_to_oklch(seed)
    peak = args.chroma if args.chroma is not None else max(0.08, min(0.16, C * 1.25))
    ramp = build_ramp(H, peak)
    rows = []
    for name, (lL, cC, hH) in ramp.items():
        budget = min(0.16, max_chroma(lL, hH))
        cC = clamp_chroma(lL, cC, hH)
        if 0.55 <= lL <= 0.75:
            verdict = "mid-band" if cC >= 0.06 else "low chroma"
        elif lL < 0.55:
            verdict = "text-safe step"
        else:
            verdict = "tint step"
        capped = cC >= budget - 1e-4
        rows.append({"step": name, "oklch": fmt_oklch(lL, cC, hH),
                     "hex": linear_to_hex(oklch_to_linear(lL, cC, hH)),
                     "chroma_budget": round(budget, 3),
                     "mid_band": 0.55 <= lL <= 0.75 and 0.06 <= cC <= budget,
                     "gamut_capped": capped,
                     "verdict": verdict})

    checks = []
    bg = oklch_to_linear(*ramp["950"])
    fg = oklch_to_linear(*ramp["100"])
    checks.append({"pair": "100 on 950", "wcag": round(wcag_ratio(fg, bg), 2),
                   "apca": round(apca(fg, bg), 1)})
    accent = oklch_to_linear(*ramp["500"])
    checks.append({"pair": "950 on 500", "wcag": round(wcag_ratio(bg, accent), 2),
                   "apca": round(apca(bg, accent), 1)})

    if args.json:
        print(json.dumps({"seed": {"oklch": fmt_oklch(L, C, H), "hex": linear_to_hex(seed)},
                          "peak_chroma": peak, "ramp": rows, "checks": checks}, indent=2))
        return 0

    print(f"seed      {fmt_oklch(L, C, H)}  {linear_to_hex(seed)}")
    print(f"peak C    {peak:.3f}  (band 0.06 to min(0.16, sRGB gamut at hue {H:.0f}))")
    print()
    for r in rows:
        note = r["verdict"]
        if r["gamut_capped"]:
            note += f", capped at gamut {r['chroma_budget']:.3f}"
        print(f"  {r['step']:>3}  {r['oklch']:<32} {r['hex']}  {note}")
    print()
    print("contrast checks (WCAG AA needs 4.5 text, 3.0 large/UI)")
    for c in checks:
        print(f"  {c['pair']:<16} WCAG {c['wcag']:>5}:1   APCA Lc {c['apca']:>6.1f}")
    return 0


def cmd_contrast(args):
    pairs = []
    if args.pairs:
        for spec in args.pairs:
            if spec.count(",") != 1:
                print(f'Error: --pairs expects "foreground,background", got "{spec}". '
                      'Example: --pairs "#E9E7E2,#08090D"')
                return 2
            fg, bg = spec.split(",")
            pairs.append((fg.strip(), bg.strip()))
    else:
        pairs.append((args.fg, args.bg))
    rc = 0
    out = []
    for fg, bg in pairs:
        frgb, brgb = parse_color(fg), parse_color(bg)
        ratio = wcag_ratio(frgb, brgb)
        lc = apca(frgb, brgb)
        verdict = "AA-text" if ratio >= 4.5 else ("AA-large/UI" if ratio >= 3.0 else "FAIL")
        out.append({"fg": fg, "bg": bg, "wcag": round(ratio, 2), "apca": round(lc, 1),
                    "verdict": verdict})
        if ratio < 4.5:
            rc = 1
    if args.json:
        print(json.dumps(out, indent=2))
    else:
        for o in out:
            print(f"{o['fg']} on {o['bg']}: {o['wcag']}:1 (APCA {o['apca']}) -> {o['verdict']}")
    return rc


def cmd_theme(args):
    seed = parse_color(args.seed)
    L, C, H = linear_to_oklch(seed)
    peak = max(0.08, min(0.16, C * 1.3))
    ramp = {k: (v[0], clamp_chroma(v[0], v[1], H), H) for k, v in build_ramp(H, peak).items()}
    dark, light = args.mode in ("dark", "both"), args.mode in ("light", "both")

    def emit(indent, pairs):
        for name, (lL, lC, lH) in pairs:
            print(f"{indent}--{name}: {fmt_oklch(lL, lC, lH)};")

    if light:
        print(":root {")
        emit("  ", [
            ("bg", (0.985, 0.006, H)), ("surface", (0.965, 0.009, H)),
            ("surface-raised", (0.995, 0.008, H)),
            ("text", (0.22, 0.02, H)), ("text-muted", (0.48, 0.02, H)),
            ("border", (0.88, 0.012, H)), ("accent", ramp["600"]),
            ("on-accent", (0.15, 0.02, H)), ("ring", ramp["600"]),
        ])
        print("}")
    if dark:
        print(".dark {")
        emit("  ", [
            ("bg", (0.155, 0.008, H)), ("surface", (0.195, 0.012, H)),
            ("surface-raised", (0.235, 0.014, H)),
            ("text", (0.925, 0.008, H)), ("text-muted", (0.70, 0.014, H)),
            ("border", (0.30, 0.014, H)), ("accent", ramp["400"]),
            ("on-accent", (0.16, 0.02, H)), ("ring", ramp["300"]),
        ])
        print("}")
    print()
    print("/* gate check: text on bg, accent-on and on-accent pairs */")
    for mode, bg_s, fg_s, acc_s in [
        ("light", (0.985, 0.006, H), (0.22, 0.02, H), ramp["600"]),
        ("dark", (0.155, 0.008, H), (0.925, 0.008, H), ramp["400"]),
    ]:
        bgc = oklch_to_linear(*bg_s)
        fgc = oklch_to_linear(*fg_s)
        acc = oklch_to_linear(*acc_s)
        print(f"/* {mode}: text {wcag_ratio(fgc,bgc):.2f}:1, accent {wcag_ratio(acc,bgc):.2f}:1 */")
    return 0


def cmd_route(args):
    brief = (args.brief or "").lower()
    audience = (args.audience or "").lower()
    words = set(re.findall(r"[a-z-]+", brief + " " + audience))
    scored = []
    for r in ROUTES:
        score = 0.0
        reasons = []
        for kw in r.get("keywords", []):
            if kw in words:
                score += 2.0
                reasons.append(f'brief mentions "{kw}"')
        for a in r.get("audiences", []):
            if a in audience or a in words:
                score += 1.5
                reasons.append(f"audience fit: {a}")
        if r["family"] in ("layout-pattern", "interaction-paradigm"):
            score -= 0.5  # styles lead; patterns compose with them
        if args.max_materials is not None and r.get("materials", 0) > args.max_materials:
            continue
        scored.append((score, r, reasons))
    scored.sort(key=lambda x: (-x[0], x[1]["id"]))
    top = scored[: args.top]
    if args.json:
        print(json.dumps([
            {"id": r["id"], "label": r["label"], "family": r["family"], "score": round(s, 2),
             "reasons": reasons, "use_when": r["use_when"], "avoid_when": r["avoid_when"]}
            for s, r, reasons in top], indent=2))
        return 0
    for s, r, reasons in top:
        print(f"{s:>5.1f}  {r['label']}  ({r['family']})")
        if reasons:
            print(f"        because: {', '.join(reasons[:3])}")
        print(f"        avoid if: {r['avoid_when'][0]}")
    return 0


def _font_score(f, project, tone):
    score = 0.0
    reasons = []
    if project == "dashboard" and "ui" in f.get("tags", []):
        score += 2
        reasons.append("labeled for UI")
    if project == "editorial" and f["category"] in ("serif", "sans-serif"):
        score += 1.5
        reasons.append("editorial-capable category")
    if tone == "technical" and f["category"] == "monospace":
        score += 2
        reasons.append("monospace suits technical tone")
    if tone == "neutral" and f["classification"] in ("grotesque", "humanist"):
        score += 1.5
        reasons.append("neutral classification")
    if tone == "editorial" and f["category"] == "serif":
        score += 1.5
        reasons.append("serif suits editorial tone")
    if f.get("variable"):
        score += 1
        reasons.append("variable axis")
    if "opsz" in f.get("axes", []):
        score += 0.5
        reasons.append("optical sizing")
    score += min(len(f.get("scripts", [])), 6) * 0.1
    return score, reasons


def cmd_fonts(args):
    need = [s.strip() for s in args.script.split(",")]
    rows = []
    for f in FONT_DB["fonts"]:
        if not all(s in f.get("scripts", []) for s in need):
            continue
        if args.open_only and not f["license"].startswith(("OFL", "Apache", "MIT")):
            continue
        if args.category and args.category != "any" and f["category"] != args.category:
            continue
        score, reasons = _font_score(f, args.project, args.tone)
        rows.append((score, f, reasons))
    rows.sort(key=lambda x: (-x[0], x[1]["family"]))
    top = rows[: args.top]
    if args.json:
        print(json.dumps([
            {"slug": f["slug"], "family": f["family"], "license": f["license"],
             "category": f["category"], "score": round(s, 2), "reasons": reasons,
             "source": f["source"]} for s, f, reasons in top], indent=2))
        return 0
    if not top:
        print("no font matched: loosen the script or license constraint")
        return 1
    for s, f, reasons in top:
        print(f"{s:>4.1f}  {f['family']} ({f['slug']})  {f['license']}  {f['category']}")
        print(f"      {'; '.join(reasons[:3])}")
        print(f"      source: {f['source']}")
    return 0


def cmd_pair(args):
    rows = []
    for p in PAIRINGS["pairings"]:
        if args.heading and p["heading"] != args.heading:
            continue
        if args.body and p["body"] != args.body:
            continue
        if args.context and args.context not in p["context"]:
            continue
        rows.append(p)
    if args.json:
        print(json.dumps(rows, indent=2))
        return 0
    if not rows:
        print("no curated pairing matched; fall back to the contrast rules in typography.md")
        return 1
    for p in rows:
        print(f"{p['heading']} + {p['body']}  [{p['context']}]  {p['kind']}")
        print(f"    {p['rationale']}")
    return 0


AUDIT_RULES = [
    ("purple-gradient", "r03", r"linear-gradient\([^)]*(?:#(?:7c3aed|8b5cf6|a855f7|9333ea|6d28d9|7e22ce)|violet|purple|indigo)",
     "purple or violet gradient used as a design default"),
    ("pill-button", "r04", r"(?:width|height):\s*9999?px|border-radius:\s*999*px",
     "pill geometry on a button; use a measured radius unless the brand specifies a capsule"),
    ("emoji-icon", "f12", "[\U0001F300-\U0001FAFF☀-➿]",
     "emoji in markup; use a real icon set"),
    ("fake-review", "f01", r"(?i)(trusted by|as seen in|loved by)[^.\n]{0,24}(?:\d|thousands|millions)\s*(?:\+)?",
     "social proof claim; remove unless you can link the source"),
    ("fake-counter", "f01", r"(?i)\b\d{1,3}(?:,\d{3})*\+?\s+(?:customers|users|downloads|stars|teams|companies)\b",
     "usage counter claim; must be measured and dated"),
    ("placeholder-copy", "f11", r"(?i)lorem ipsum",
     "placeholder copy in a deliverable"),
    ("em-dash", "r20", "—",
     "em dash in copy; use a comma, colon, or period"),
    ("vague-hero", "r01", r"(?i)>\s*(?:Welcome to|The future of|Reimagine|Unlock the power|Empower your|Elevate your)",
     "vague hero copy; state what the product does"),
    ("cursor-custom", "r11", r"cursor:\s*url\(",
     "custom cursor"),
]

TIER = {"f": "floor", "r": "reflex", "s": "finish"}


def tier_of(rule_id: str) -> str:
    return TIER.get(rule_id[:1], "finish")

# Smooth scroll is only a violation when it is global and unguarded: a file that
# sets scroll-behavior: smooth without an accompanying prefers-reduced-motion
# reset hijacks anchor movement for motion-sensitive users.
SMOOTH = re.compile(r"scroll-behavior:\s*smooth")
REDUCED_GUARD = re.compile(r"prefers-reduced-motion[^{]*\{[^}]*scroll-behavior:\s*auto", re.S)

# Policy mentions are documentation, not violations: a rule name in backticks or
# a line in a reference/example discussing the rule.
POLICY_HINT = re.compile(r"`[a-z-]+`|anti-pattern|refuses|banned|do not|never produce", re.I)


def cmd_audit(args):
    findings = []
    path = args.path
    files = []
    if os.path.isdir(path):
        for base, dirs, names in os.walk(path):
            dirs[:] = [d for d in dirs if not d.startswith((".", "_", "node_modules", "__pycache__"))
                       and d not in ("research", "vendor", "dist")]
            for n in names:
                if n.endswith((".html", ".css", ".md", ".js", ".jsx", ".tsx", ".astro")):
                    files.append(os.path.join(base, n))
    else:
        files = [path]
    for fp in sorted(files):
        if not os.path.exists(fp):
            print(f"Error: cannot read {fp}")
            return 2
        if "/references/" in fp or "/examples/" in fp or "/fixtures/" in fp or fp.endswith(("README.md", "CHANGELOG.md", "CONTRIBUTING.md")):
            continue  # documentation names the rules it teaches
        with open(fp, encoding="utf-8", errors="replace") as fh:
            body = fh.read()
            if SMOOTH.search(body) and not REDUCED_GUARD.search(body):
                line = body[: SMOOTH.search(body).start()].count("\n") + 1
                findings.append((fp, line, "scroll-jack", "r11", "reflex",
                                 "smooth scroll without a reduced-motion reset"))
            # A checker's own patterns are not violations: the verify lab carries the
            # regexes it tests with, including the strings they look for.
            body = re.sub(r"<script\b[^>]*>.*?</script>", "", body, flags=re.S | re.I)
            body = re.sub(r"<textarea\b[^>]*>.*?</textarea>", "", body, flags=re.S | re.I)
            for i, line in enumerate(body.splitlines(), 1):
                if POLICY_HINT.search(line):
                    continue
                for name, rule_id, pattern, msg in AUDIT_RULES:
                    if re.search(pattern, line):
                        findings.append((fp, i, name, rule_id, tier_of(rule_id), msg))
    blocking = sum(1 for f in findings if f[4] in ("floor", "reflex"))
    if args.json:
        print(json.dumps([{"file": f, "line": l, "rule": n, "id": rid, "tier": t, "message": m}
                          for f, l, n, rid, t, m in findings], indent=2))
    else:
        if not findings:
            print("audit clean: no mechanical anti-slop violations found")
        for f, l, n, rid, t, m in findings:
            rel = os.path.relpath(f, ROOT)
            print(f"{rel}:{l}  [{rid} {t}]  {n}: {m}")
        if findings:
            print(f"\n{len(findings)} finding(s), {blocking} blocking")
    return 1 if blocking else 0


def cmd_contrast_file(args):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import contrast_audit

    if not os.path.exists(args.path):
        print(f"Error: cannot read {args.path}")
        return 2
    pairs, skipped = contrast_audit.audit(args.path)
    seen = set()
    unique = []
    for p in pairs:
        key = (p["label"], p["fg"], p["bg"])
        if key not in seen:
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
        for s in skipped:
            print(f"note  {s}")
        print()
        print(f"{len(unique)} pairs checked, "
              + (f"{len(failing)} fail" if failing else "all pass"))
    return 1 if failing else 0


def build_parser():
    p = argparse.ArgumentParser(prog="ferrule", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)

    pal = sub.add_parser("palette", help="build an OKLCH ramp and tokens from a seed")
    pal.add_argument("--seed", required=True)
    pal.add_argument("--chroma", type=float, default=None)
    pal.add_argument("--json", action="store_true")
    pal.set_defaults(func=cmd_palette)

    con = sub.add_parser("contrast", help="WCAG 2.2 and APCA for color pairs")
    con.add_argument("--fg")
    con.add_argument("--bg")
    con.add_argument("--pairs", nargs="*", help="fg,bg fg,bg ...")
    con.add_argument("--json", action="store_true")
    con.set_defaults(func=cmd_contrast)

    th = sub.add_parser("theme", help="semantic tokens for light or dark")
    th.add_argument("--seed", required=True)
    th.add_argument("--mode", choices=["light", "dark", "both"], default="both")
    th.set_defaults(func=cmd_theme)

    rt = sub.add_parser("route", help="rank visual directions for a brief")
    rt.add_argument("--brief", default="")
    rt.add_argument("--audience", default="")
    rt.add_argument("--top", type=int, default=3)
    rt.add_argument("--max-materials", type=int, default=None)
    rt.add_argument("--json", action="store_true")
    rt.set_defaults(func=cmd_route)

    fo = sub.add_parser("fonts", help="constraint-filtered font shortlist")
    fo.add_argument("--project", choices=["webapp", "dashboard", "marketing", "editorial",
                                         "ecommerce", "brand", "docs"], default="webapp")
    fo.add_argument("--script", default="latin")
    fo.add_argument("--tone", choices=["neutral", "friendly", "editorial", "technical",
                                       "playful"], default="neutral")
    fo.add_argument("--category", default="any")
    fo.add_argument("--open-only", action="store_true", default=True)
    fo.add_argument("--no-open-only", dest="open_only", action="store_false")
    fo.add_argument("--top", type=int, default=5)
    fo.add_argument("--json", action="store_true")
    fo.set_defaults(func=cmd_fonts)

    pr = sub.add_parser("pair", help="curated pairings")
    pr.add_argument("--heading")
    pr.add_argument("--body")
    pr.add_argument("--context")
    pr.add_argument("--json", action="store_true")
    pr.set_defaults(func=cmd_pair)

    au = sub.add_parser("audit", help="scan for mechanical anti-slop violations")
    au.add_argument("path")
    au.add_argument("--json", action="store_true")
    au.set_defaults(func=cmd_audit)

    ca = sub.add_parser("contrast-file", help="contrast audit for an HTML page or CSS file")
    ca.add_argument("path")
    ca.add_argument("--json", action="store_true")
    ca.set_defaults(func=cmd_contrast_file)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, KeyError) as exc:
        print(f"Error: {exc}")
        return 2
    except FileNotFoundError as exc:
        print(f"Error: {exc.strerror}: {exc.filename}")
        return 2
    except BrokenPipeError:
        return 0


if __name__ == "__main__":
    sys.exit(main())
