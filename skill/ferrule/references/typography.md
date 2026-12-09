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

- **Measure:** 45 to 75 characters for body. `max-width: 68ch` is a safe default.
  Secondary columns 40 to 55ch.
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
- Prose: proportional or oldstyle figures if the family offers them.
- Fractions: `font-variant-numeric: diagonal-fractions` for recipe or spec content.
- Case: `font-variant-caps: all-small-caps` only when the family has true small caps;
  synthesized small caps are unacceptable.
- Stylistic sets: use only when documented by the foundry; do not guess `ss01` behavior.

## 7. Loading

The goal is no invisible text and no layout shift.

```css
@font-face {
  font-family: "Body";
  src: url("/fonts/body-var.woff2") format("woff2");
  font-weight: 400 700;
  font-display: swap;
  size-adjust: 96%;          /* match fallback metrics */
  ascent-override: 92%;
  descent-override: 22%;
  line-gap-override: 0%;
}
```

Rules:

- **Self-host** for privacy, reliability, and speed where the license allows. Google
  Fonts CDN is a privacy tradeoff; disclose it if used on a public site.
- **Preload** only the one face used in the first viewport:
  `<link rel="preload" href="/fonts/body-var.woff2" as="font" type="font/woff2" crossorigin>`.
- **Subset** to the scripts and ranges you ship. Keep a fallback subset for rare glyphs.
- **Use `font-display: swap`** and match fallback metrics with `size-adjust`,
  `ascent-override`, and `descent-override` so the swap does not reflow. Choose the
  fallback (`Arial`, `Helvetica`, `system-ui`) whose metrics are closest.
- **Variable fonts** replace multiple static files; use `font-weight` ranges rather than
  separate imports.
- **Avoid layout shift** by reserving space; measure CLS before and after.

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
