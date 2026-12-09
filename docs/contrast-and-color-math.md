# Contrast and Color Math

Ferrule's color rules are enforced by code so a claim like "passes AA" is a computed fact
rather than an opinion. This file describes the model the tools implement; the tools
validate these claims.

## 1. WCAG 2.x contrast

Relative luminance is computed in sRGB space after linearization. Each channel is scaled
by its coefficient (0.2126 R, 0.7152 G, 0.0722 B), and the contrast ratio between two
luminances is (L1 + 0.05) / (L2 + 0.05), where L1 is the lighter.

Thresholds:

| Use | WCAG 2.2 | Notes |
|---|---|---|
| Normal body text | 4.5:1 | Text under 18.66px bold or 24px regular |
| Large text | 3:1 | At or above 18.66px bold, 24px regular |
| UI boundaries and meaningful icons | 3:1 | WCAG 1.4.11 |
| Focus indicator | 3:1 | Against adjacent colors, WCAG 2.4.11 |

## 2. APCA

APCA weights perceptual lightness by luminance, applies spatial frequency, and returns a
signed Lc value (positive for dark text on light, negative for light on dark). It is a
better predictor of legibility than WCAG 2 ratios for thin or large text. Ferrule computes
it for reference and to guide refinements, but WCAG 2.2 remains the shipping gate until
a standard adopts APCA.

Reference points for calibration: black on white is approximately Lc 106, white on black
approximately Lc -108, and mid-gray on white is substantially lower than the raw
luminance ratio would suggest.

## 3. OKLCH

OKLab is a perceptual color space; OKLCH is its cylindrical form (lightness, chroma,
hue). Ferrule converts sRGB to OKLab and back in JavaScript, evaluates chroma, and
generates ramps by holding hue and shaping chroma while stepping lightness.

Why a ramp is generated, not hand-picked: a hand-picked palette drifts in perceived
lightness. An OKLCH ramp with monotonic lightness produces a scale that reads evenly at
every step, which is the property under test in the verification page.

## 4. Chroma budget

Interface colors keep C in [0.06, 0.16] within L in [0.55, 0.75]. The tools mark any
generated ramp step outside the band and explain the correction (usually: reduce C, then
re-check contrast).

## 5. Gradient banding

Large gradients on 8-bit displays band visibly. Ferrule adds a low-opacity noise overlay
(2 to 4 percent) to large gradient surfaces. The verification page includes a comparison
so the difference is observable rather than asserted.

## 6. Research status

The formulas above are implemented from public methodologies (WCAG 2.2 relative
luminance, APCA-W3, OKLab). Ferrule's implementation is independently written; its
correctness is guarded by tests against published reference values. Where a figure is
cited from a standard, the standard's own version and date should be checked before it is
relied on for compliance claims.
