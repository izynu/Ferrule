"""Colour math used across the engine.

Independently implemented from WCAG 2.2 relative luminance, APCA-W3 and OKLab. The
values are asserted against published references in tests/test_colour.py:
black on white is 21:1 by WCAG and about Lc 111 by APCA, and OKLab round-trips.
"""

from __future__ import annotations

import math

def _srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _linear_to_srgb(c: float) -> float:
    c = max(0.0, min(1.0, c))
    return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1 / 2.4)) - 0.055


def parse_hex(value: str) -> tuple[float, float, float]:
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
    # Input is already linear-light sRGB from parse_hex().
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



def hex_to_oklch(value: str):
    return linear_to_oklch(parse_hex(value))


def oklch_to_hex(L, C, H):
    return linear_to_hex(oklch_to_linear(L, C, H))



ANCHORS = [
    (0.975, 0.14), (0.950, 0.28), (0.900, 0.46), (0.820, 0.62),
    (0.710, 0.86), (0.630, 1.00), (0.550, 0.95), (0.470, 0.82),
    (0.380, 0.66), (0.300, 0.50), (0.210, 0.36),
]
STEP_NAMES = ["50", "100", "200", "300", "400", "500", "600", "700", "800", "900", "950"]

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


