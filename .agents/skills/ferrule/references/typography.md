# Typography

Load this when choosing fonts, pairing them, building a type scale, or loading webfonts.

## 1. Two decisions, in order

First: what job does the type do? Second: which family satisfies the job under the real
constraints? Fame is not a constraint.

Roles to fill:

- **Display** (headlines, hero): carries the brand voice. Optional; one family can cover
  everything.
- **Text** (body, UI labels): optimized for reading at 14 to 17px. This is the family
  that matters most.
- **Mono** (code, data, numerals in tables): optional, only when the product has
  technical or numeric content.
- **Accent or script** (citations, secondary language, editorial detail): optional.

## 2. Choosing a family

Score candidates on, in this order:

1. **Coverage.** Scripts, weights, and styles you actually need. A font missing the
   script a user reads is disqualified no matter how good it looks.
2. **License.** Web embedding rights, self-hosting, modification, and redistribution.
   Verify at the foundry; aggregators go stale.
3. **Legibility at target size.** The family must hold at 14px on a cheap screen, not
   just in a specimen at 72pt.
4. **Tone fit.** Neutral, editorial, technical, friendly, or institutional.
5. **Range.** A variable weight axis from 300 to 700 replaces two static families.
6. **Numerals and symbols.** Tabular figures, currency, arrows, and punctuation quality
   are decisive in dashboards.

Use `python3 scripts/decide.py fonts --project dashboard --script latin --tone neutral`
for a constraint-filtered, ranked shortlist from the verified data layer. Do not
recommend a family that is not in the data as if you verified it.

## 3. Pairing

Two families maximum. One family with a real weight range usually beats a pairing.

Pair along **one** contrast axis:

| Axis | Example pattern |
|---|---|
| Serif display plus sans text | Editorial or premium; the serif carries voice |
| Sans display plus serif text | Rare, works for long-form essays in tech |
| Wide display plus narrow text | Futuristic or news; use sparingly |
| High-contrast display plus neutral text | Fashion, culture, brand-led marketing |
| Mono accents plus sans body | Technical products; mono only for code and data |

Never pair two families that are similar but not identical: the eye reads it as a
mistake, not contrast. A safe rule: if the two families both look like a neutral
grotesque, use one.

### Compensate for x-height before you ship a pairing

Two faces set at the same font-size do not look the same size. The face with the smaller
x-height reads as optically smaller, and at 14 to 16px it simply looks like a mistake.
Measure both before pairing:

```
x-height ratio = (sxHeight / unitsPerEm) of each face
```

If the ratios differ by more than about 8 percent, compensate the smaller-x-height face
upward: `display_px = target_px * (x_large / x_small)`. Do not correct this with
font-weight; weight changes stroke, not apparent size.

Worked example, measured from the font files:

| Face | x-height | Note |
|---|---|---|
| Instrument Sans | 0.510 | UI and body |
| Newsreader | 0.426 | Display and lead |

Ratio 1.20, so Newsreader must run about 1.2x the sans size: a 15px body pairs with an
18px minimum display size, and a 17px body with 20.4px. Below that, the serif looks
undersized. If the compensation would break the size hierarchy, the pairing has failed;
choose a face with a closer x-height instead of forcing it.

A superfamily (IBM Plex Sans with Plex Serif and Plex Mono) removes the problem because
the faces are drawn on one skeleton, at the cost of sharing one personality.

Curated pairings live in `data/fonts.json`. `scripts/decide.py pair --heading <slug>`
returns only pairings that exist in the data, with their rationale.

## 4. Scale and sizes

Define a small set and keep it. For product UI, small is correct:

| Role | Size | Line height | Weight | Tracking |
|---|---|---|---|---|
| Body | 15 to 16px | 1.5 to 1.6 | 400 | 0 |
| Body small / meta | 13 to 14px | 1.45 | 400 | 0.005em |
| Label | 12 to 13px | 1.3 | 500 to 600 | 0.01em, often uppercase with 0.06em |
| H3 | 18 to 20px | 1.3 | 500 to 600 | -0.01em |
| H2 | 22 to 28px | 1.2 | 500 to 600 | -0.015em |
| H1 | 32 to 44px | 1.1 | 500 to 600 | -0.02em |
| Display | 44 to 72px | 1.02 to 1.08 | 500 to 600 | -0.03em |

Do not inflate body copy to feel premium. Premium type is smaller, better-set, and more
contrast-rich, not larger. A 17 to 19px body on a marketing page is acceptable; 20px body
in a dashboard is wasteful.

## 5. Set the text properly

- **Measure:** 45 to 75 characters for body. `max-width: 68ch` is a safe default
  (Ruder argues for the tighter end, 50 to 60). WCAG 1.4.8 sets the accessible ceiling at
  80 characters for Latin, 40 for CJK, and requires that text is not justified.
  Secondary columns 40 to 55ch. Note that `ch` is the advance width of "0", not the
  average character, so it tracks the typeface but is not a character count: a face with a
  wide zero (Instrument Sans is 0.63em) reaches the limit in fewer characters than a
  narrow one.
- **Line height** falls as size rises: 1.6 at 15px, 1.1 at 44px.
- **Tracking**: tighten display sizes (`-0.02em` to `-0.03em`), leave body at 0, open
  small caps and all-caps labels (`0.04em` to `0.08em`).
- **Widows and orphans:** use `text-wrap: balance` on headings and `text-wrap: pretty`
  on paragraphs where supported; fall back gracefully.
- **Hyphens:** `hyphens: auto` only with `lang` set correctly; otherwise leave off.
- **Optical sizing:** variable families with an `opsz` axis should use
  `font-optical-sizing: auto`.

## 6. Numerals and OpenType

- Tables and prices: `font-variant-numeric: tabular-nums` so columns align.
- Prose: `font-variant-numeric: oldstyle-nums proportional-nums` if the family carries
  oldstyle figures; most sans faces do not, so leave them alone.
- Fractions: `font-variant-numeric: diagonal-fractions` for recipe or spec content.
- Case: `font-variant-caps: all-small-caps` only when the family has true small caps;
  synthesized small caps are unacceptable.
- Stylistic sets: `ss01` through `ss20` and character variants `cv01` through `cv99` are
  per-font. Dump the family's GSUB feature list before using one; never apply a feature
  the family does not carry, because it silently does nothing or falls back to synthesis.
- Use the mapped properties (`font-variant-numeric`, `font-variant-caps`,
  `font-variant-ligatures`) for standard features, and `font-feature-settings` only for
  `ssXX`, `cvXX`, `zero`, and custom tags.

## 7. Loading

The goal is no invisible text and no layout shift.

**Choose the right `font-display` per role:**

| Value | Behavior | Use for |
|---|---|---|
| `optional` | No block, no shift; if the font does not arrive almost immediately, the fallback stays for that visit | Body and UI text where CLS matters more than the face |
| `swap` | Up to about 3s invisible, then swap whenever it loads | The one display face whose look is the brand, and only with a small subset and a preload |
| `block` | Up to about 3s invisible, short swap | Never for body text |

Never use `swap` or `block` for icon fonts. Ship icons as inline SVG.

```css
@font-face {
  font-family: "Body";
  src: url("/fonts/body-var.woff2") format("woff2");
  font-weight: 400 700;
  font-display: optional;
  size-adjust: 96%;          /* match fallback metrics */
  ascent-override: 92%;
  descent-override: 22%;
  line-gap-override: 0%;
}
```

Rules:

- **Self-host** for privacy and reliability where the license allows. Browser caches are
  partitioned per site now, so a third-party CDN no longer shares a cached font across
  sites; it only adds a cross-origin DNS and TLS step to the critical path.
- **Preload** one face, the one used above the fold:
  `<link rel="preload" href="/fonts/body-var.woff2" as="font" type="font/woff2" crossorigin>`.
- **Match fallback metrics** with `size-adjust`, `ascent-override`, and `descent-override`,
  or use `font-size-adjust` where the fallback family is known. Without this, `swap`
  reflows the page when the real face arrives.
- **Subset** to the scripts and ranges you ship. Keep a fallback subset for rare glyphs.
- **Always set a numeric line-height** on any element using a webfont; fallback and webfont
  vertical metrics differ, and the swap moves content if line-height is `normal`.
- **Variable fonts** replace multiple static files; use `font-weight` ranges rather than
  separate imports. Map registered axes to real properties, not
  `font-variation-settings`: `wght` to `font-weight`, `wdth` to `font-stretch`, `opsz` to
  `font-optical-sizing: auto`, `ital` to `font-style`. `font-variation-settings` resets
  every axis you do not name, so reserve it for custom axes.

## 8. Common failures

- Inter, Poppins, or Montserrat used by default because they are famous. Popularity is a
  weak reason.
- A display face used for body copy, then shrunk until it is unreadable.
- Three or more families: usually a sign the design has no type direction.
- Headings set at 700 because the CSS default is bold, with no weight contrast anywhere
  else.
- Body text at 18px with 1.8 line-height to look "airy", which slows reading.
- Fake italic (`font-style: italic` on a family with no italic) and fake bold
  (synthesized weight): always wrong.
- Unlicensed fonts embedded from a random CDN.
