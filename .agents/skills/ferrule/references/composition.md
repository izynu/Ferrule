# Composition

Load this when deciding layout, spacing, scale, hierarchy, or responsive behavior.

## 1. Hierarchy before geometry

The layout exists to express an order of importance. Write the order down before you
draw boxes:

1. What is the single most important thing on the screen?
2. What supports it?
3. What is available on demand?

If two things are co-equal, the screen has no direction. Hierarchy comes from, in order of
strength: position, scale, weight, color contrast, isolation (space around it), and
motion (last resort).

Semantic first: an `<h1>` is the page's title because the document says so, not because
the CSS makes it big. Never skip heading levels to get a size.

## 2. Spacing

Use one base unit and multiples of it. A 4px base with an 8px rhythm covers nearly every
product; adopt the host project's unit if it has one.

| Token | Value | Use |
|---|---|---|
| space-1 | 4px | Icon to label, hairline gaps |
| space-2 | 8px | Inside compact controls |
| space-3 | 12px | Control padding |
| space-4 | 16px | Paragraph gaps, card padding (compact) |
| space-5 | 24px | Card padding (comfortable), group gaps |
| space-6 | 32px | Section internal |
| space-7 | 48px | Section separation |
| space-8 | 64px | Major section breaks |
| space-9 | 96px | Page-scale breathing room |

Proximity is a signal. Elements closer together are read as related. If two unrelated
blocks sit 8px apart and two related items sit 24px apart, the layout is lying to the
user.

Make inner spacing strictly smaller than outer spacing, at least 1.5 to 1 (2 to 1 is
safer): label to its input 8px, input to the next field 16px, field group to the next
group 32px. If two unrelated blocks share the same gap used inside a block, fix the gap,
not the border.

Apply vertical rhythm from the parent so components stay context-free:

```css
.stack > * + * { margin-block-start: var(--flow); }
.stack-lg > * + * { margin-block-start: calc(var(--flow) * 2); }
```

where `--flow` is the body line-height (1.5rem for 16px at 1.5). Do not put `margin-bottom`
on paragraphs, headings, or cards; a trailing margin doubles space inside a padded parent.

Spacing should scale with viewport gently, not aggressively. A fluid gap:
`clamp(16px, 2.5vw, 28px)`. Avoid scaling text and space with the same curve; text has a
readability floor.

## 3. Grid

- **8px layout grid:** snap block dimensions, padding, margins, and gaps to multiples of
  8. **4px baseline grid:** snap line-heights and text offsets to multiples of 4. With a
  16px body at 1.5, the line box is 24px, six 4px units, so the two grids agree.
- **Column grid:** 4 columns at narrow widths, 8 at tablet, 12 at desktop. Gutter at
  16 to 24px. The maximum content width for reading is 60 to 75 characters, not a
  pixel number guessed at a font size.
- **Baseline rhythm:** for editorial layouts, set line-height to a baseline unit (for
  example 4px multiples of the body line-height) so blocks land on a common rhythm. Skip
  it for app UIs where vertical rhythm is less visible.
- **Optical alignment:** text has side bearing; a heading flush to a container edge will
  look inset. Nudge display type by a small negative margin (`-0.02em` to `-0.04em`) when
  it looks wrong, not by default.
- **Grid is a scaffold, not a rule.** Asymmetry and full-bleed elements are legitimate
  when they serve the hierarchy. Breaking the grid deliberately is different from
  drifting off it.
- **Never reorder with the grid.** `order` and explicit `grid-*` placement change visual
  position only; the DOM order still governs tab order and screen reader order. A layout
  that needs a different visual order needs a different DOM order.

### Overflow

The most common grid bug: a grid or flex item with `1fr` refuses to shrink below its
content, so one long word, table, or `pre` pushes the page wide. Fix the item, not the
grid:

```css
.split > *, .grid > * { min-width: 0; }
```

For a long token, add `overflow-wrap: anywhere` on the text. Use `overflow-x: clip` on
`body` only after the real cause is fixed; `hidden` on body masks the bug and creates a
scroll container.

### Intrinsic card grids

Let the browser decide the column count instead of writing breakpoints:

```css
.cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 240px), 1fr));
  gap: var(--s4);
}
```

`auto-fill` keeps empty tracks so items stay aligned; `auto-fit` collapses them so items
stretch. Use `auto-fit` for a centered gallery, `auto-fill` for a dashboard where
alignment matters.

## 4. Modular scale

Pick a ratio and derive sizes from one base. Do not scatter arbitrary values.

| Ratio | Feel | Fits |
|---|---|---|
| 1.125 (major second) | Tight, functional | Dense app UI, tables |
| 1.2 (minor third) | Controlled | Product UI, dashboards |
| 1.25 (major third) | Balanced | Most web products |
| 1.333 (perfect fourth) | Editorial | Marketing, publishing |
| 1.5 (perfect fifth) | Dramatic | Hero-led landing pages |
| 1.618 (golden) | Theatrical | Rarely; needs restraint elsewhere |

Round to whole pixels for UI sizes. Use fluid type only between two sizes you actually
want, and compute the interpolation rather than guessing:

```
slope      = (maxSize - minSize) / (maxViewport - minViewport)
intercept  = minSize - minViewport * slope
font-size  = clamp(minSize, intercept + slope * 100vw, maxSize)
```

Example, 16px at 320px viewport rising to 20px at 1440px: slope 0.003571, intercept
0.9286rem, so `clamp(1rem, 0.9286rem + 0.3571vw, 1.25rem)`. Keep one ratio across the
steps so the scale stays in tune; changing the ratio per step produces a scale that looks
correct in isolation and wrong together.

```css
--step-0: clamp(0.9375rem, 0.9rem + 0.2vw, 1rem);      /* body */
--step-1: clamp(1.0625rem, 1rem + 0.3vw, 1.1875rem);   /* large body */
--step-2: clamp(1.25rem, 1.15rem + 0.5vw, 1.5rem);     /* h3 */
--step-3: clamp(1.5rem, 1.3rem + 1vw, 2rem);           /* h2 */
--step-4: clamp(1.875rem, 1.5rem + 1.8vw, 2.75rem);    /* h1 */
```

Cap the growth. A hero headline that fills a 4K screen is a billboard, not an interface.

## 5. Gestalt, applied

- **Proximity:** group by closeness before you draw a border.
- **Similarity:** the same function gets the same shape and color everywhere.
- **Common region:** a container implies relationship; use it when spacing alone is not
  enough, not as the default.
- **Continuity:** aligned edges and consistent leading guide the eye; misalignment reads
  as error.
- **Figure and ground:** every raised surface needs a named reason to be raised. If
  nothing recedes, nothing is prominent.

## 6. Responsive strategy

Design at 360px first, then enhance. Name the breakpoints and the change at each:

| Width | What changes |
|---|---|
| 360 to 599 | Single column, stacked actions, nav collapses to disclosure, tables scroll or become cards |
| 600 to 899 | Two columns for card grids, sidebar may appear as an overlay sheet |
| 900 to 1199 | Persistent sidebar, 12-column content grid |
| 1200+ | Cap reading width, add whitespace, do not add more content width than the eye can track |

Rules:

- Use `min-width` queries and mobile-first CSS.
- Use container queries for components so a card adapts to its container, not the
  viewport: `@container card (min-width: 28rem) { ... }`.
- Use intrinsic sizing (`minmax`, `auto-fit`, `clamp`) before magic breakpoints.
- Never cause horizontal scroll. Test with real content, not placeholder widths.
- Hover is an enhancement. Every hover-only affordance needs a touch and keyboard path.

## 7. Density

Marketing and editorial: generous whitespace, larger leading, fewer visible actions.
Operational tools: compact rows (32 to 40px), tighter leading, more actions visible,
stronger dividers. Choose one density and keep it consistent within a surface. Mixing a
spacious hero with a cramped data table is fine when they are separate surfaces; mixing
both in one surface is not.

## 8. Common composition failures

- Every section is a centered card with a shadow: no rhythm, no hierarchy.
- The full-width banner with a dark overlay and centered white text: generic by default.
- Three cards in a row regardless of content: the grid decides the content instead of the
  content choosing the grid.
- Icons in a colored circle above every feature title: decoration masquerading as
  structure.
- Vertical rhythm broken by one paragraph with a different line-height.

Replace each with the content-driven version: a real screenshot, a specific number with
a source, or a two-column asymmetry that shows the product doing its job.
