# Color

Load this when choosing colors, building tokens, theming light and dark, or checking
contrast. Color is where most interfaces fail accessibility first.

## 1. Work in OKLCH

OKLCH is perceptually uniform: equal lightness steps look equally different across hues.
HSL does not; `hsl(240 80% 50%)` and `hsl(60 80% 50%)` have very different perceived
brightness, which is why HSL ramps look muddy in some hues and washed out in others.

Syntax:

```css
--rose-500: oklch(0.64 0.107 9);     /* L 0 to 1, C chroma, H hue degrees */
```

Convert existing hex values with `scripts/decide.py palette --seed "#C4707F"` rather
than guessing the hue.

Rules that follow from the model:

- Move **lightness first**, then chroma, then hue, when fixing a failed contrast pair.
- A ramp shares one hue with chroma shaped as a bell: low at the extremes, peak in the
  middle. A flat chroma ramp looks synthetic.
- Keep the hue constant across a ramp. Shifting hue inside a ramp creates an accidental
  second brand color.

## 2. UI chroma budget

Vivid colors vibrate next to text and fatigue the eye. For interface colors in the mid
lightness band (L 0.55 to 0.75), keep chroma between **0.06 and 0.16**. Above that the
color reads as a warning or a toy; below 0.06 it reads as gray.

Exception: display-only surfaces (a hero wash, a data visualization series, a large
illustration) may exceed the band because text does not sit on them at small sizes.

## 3. Harmony

Pick one harmony and state the reason in the design note:

| Harmony | Use when | Hues |
|---|---|---|
| Monochrome plus one accent | The default for product UI. Calm, professional, scannable. | Brand hue, accent at H plus 25 to 40 degrees |
| Analogic | Warm, cohesive, lifestyle, editorial brands | Brand hue plus or minus 25 degrees |
| Complementary | One strong call to action against a quiet field | Brand hue and H plus 180 |
| Split complementary | More range than complement, less tension | Brand hue, H plus 150, H plus 210 |
| Triad | Playful, cultural, multi-category where each category needs color | H, H plus 120, H plus 240 |

For product interfaces, monochrome plus one accent wins most of the time. Multiple
saturated hues mean the user must decode color to understand structure.

## 4. Neutrals

Tint neutrals with the brand hue at very low chroma (C 0.006 to 0.03). A slightly warm
gray reads as more considered than pure `#000` to `#fff`, which look digital and harsh.

```css
--gray-950: oklch(0.15 0.009 274);
--gray-900: oklch(0.19 0.012 274);
--gray-100: oklch(0.95 0.004 274);
```

Never use pure black or pure white for large surfaces. Use L 0.98 to 0.99 for light
backgrounds and L 0.13 to 0.17 for dark.

## 5. Token architecture

Three layers. Components reference semantics only.

```css
/* primitive: raw values, no opinion */
--rose-500: oklch(0.64 0.107 9);
--gray-950: oklch(0.15 0.009 274);

/* semantic: what it means */
--bg: var(--gray-950);
--surface: oklch(0.19 0.012 274);
--surface-raised: oklch(0.23 0.014 274);
--text: oklch(0.93 0.006 90);
--text-muted: oklch(0.70 0.012 274);
--accent: var(--rose-500);
--on-accent: oklch(0.16 0.01 9);
--border: oklch(0.30 0.012 274);
--ring: oklch(0.72 0.08 9);

/* component: binding */
--button-primary-bg: var(--accent);
--button-primary-bg-hover: oklch(0.68 0.115 9);
```

Every surface that hosts text has a paired `on-` foreground token. Name the pair in the
same place so it cannot drift.

## 6. Contrast gates

WCAG 2.2 minimums, checked with computed values, never by eye:

| Content | Minimum | Standard |
|---|---|---|
| Body text under 18.66px (14pt) bold or 24px (18pt) regular | 4.5:1 | WCAG 1.4.3 AA |
| Large text (at or above 18.66px bold, 24px regular) | 3:1 | WCAG 1.4.3 AA |
| UI component boundaries, icons that convey meaning, focus indicators | 3:1 | WCAG 1.4.11 |
| Disabled controls | Exempt, but still target 3:1 for legibility | Best practice |

Compute with `python3 scripts/decide.py contrast "#E8E6E1" "#0A0B0F"` and attach the
ratio to the design note. Do not estimate by looking.

APCA (WCAG 3 draft) is a better perceptual model for text. Where available, target Lc 75
or higher for body text and Lc 60 for large text. `scripts/decide.py contrast --apca`
computes both. Treat APCA as a refinement; WCAG 2.2 ratios remain the shipping gate
until a standard requires APCA.

## 7. Dark mode

Dark mode is a re-derivation, not an inversion.

- Keep the hue; raise chroma by 10 to 20 percent, because saturated colors look duller
  against dark.
- Background at L 0.13 to 0.17. Not pure black: it smears on OLED and kills depth.
- Elevation goes **lighter** as it rises (`surface` 0.19, `raised` 0.23, `overlay` 0.27)
  instead of adding a heavy shadow.
- Lower the contrast of body text slightly (L 0.90 to 0.94) to avoid halation at night.
- Re-check every pair. A token that passes in light can fail in dark.
- Never animate the theme switch with a full-page crossfade longer than 150ms; it is
  disorienting and can trigger motion sensitivity.

## 8. Color vision deficiency

Roughly 8 percent of men and 0.5 percent of women have some form of color vision
deficiency. Rules:

- Never encode meaning by hue alone. Add a shape, an icon, a label, or a lightness
  difference.
- Status colors need a second channel: error red gets a different icon and text label,
  not just a different color.
- Check charts by converting to a deuteranopia simulation, or at minimum verify adjacent
  series differ in lightness as well as hue.
- Success green and error red are the most commonly confused pair; differentiate them by
  lightness and icon.

## 9. Gradients

A gradient is allowed when it encodes something: depth (a surface catching light),
brand continuity (a documented brand element), or state (a progress fill). It is not
allowed as a substitute for hierarchy.

When used:

- Keep the hue travel small. A rose to gold sweep reads as a material; a purple to blue
  sweep reads as a template.
- Add grain or noise at 2 to 4 percent opacity over large gradients to avoid banding on
  8-bit displays.
- Never put small text directly on a gradient without a solid scrim behind it.

## 10. Metallic and chrome surfaces

Chrome is a gradient with a specular highlight, not a gray fill. A convincing CSS chrome:

```css
background: linear-gradient(
  180deg,
  oklch(0.96 0.004 270) 0%,
  oklch(0.80 0.012 270) 28%,
  oklch(0.62 0.016 270) 50%,
  oklch(0.42 0.014 270) 52%,
  oklch(0.66 0.012 270) 70%,
  oklch(0.88 0.008 270) 100%
);
```

The dark band just below the midpoint is the horizon line; without it, metal reads as
plastic. Apply chrome to small accents (a rule, a numeral, a key), never to body text.

## 11. Forced colors and high contrast

Under `forced-colors: active`, the OS replaces colors. Do not fight it:

- Use real borders (`border: 1px solid`) rather than box-shadows so outlines survive.
- Use `system-color` keywords or rely on the UA; do not hard-code hex values in
  forced-colors mode.
- Test that focus indicators remain visible; use `outline` rather than `box-shadow` for
  focus rings.
