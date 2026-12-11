---
name: ferrule
description: Use when a task involves what a user sees or touches in a browser, even if they never say design. That includes building or changing a page, layout, component, form, dashboard, or design system; making something look less like a template or less cheap; choosing fonts, colors, hex values, css variables, spacing, or tokens; fixing text that is hard to read or a layout that overflows on small screens; adjusting contrast or accessibility; adding or removing a transition, animation, or drawer; reviewing a landing page before shipping; picking a visual direction; or checking whether a design claim is true.
license: MIT
compatibility: Reads repository files and optional Python 3.11+ scripts. No network access or third-party packages are required for the core guidance.
metadata:
  author: zynu
  version: "1.0.0"
  spec: "https://agentskills.io"
---

# Ferrule

A ferrule is the metal band that binds a tool's parts into one handle so that
nothing slips when the tool is used. This skill does the same for interface
work: it binds art direction, composition, color, type, interaction, motion,
and evidence into one method, so a coding agent produces a coherent result
instead of seven good decisions that fight each other.

Ferrule is a single skill. It is not a style plugin you invoke; it is the
working method that loads for interface work and stays on. When the task is not
visual, it stays out of the way.

## How to use this skill

1. Read this file. It is short on purpose.
2. Classify the task (see Scale).
3. Follow the passes in order. Load a reference only when the pass tells you to.
4. Run the verification pass before claiming the work is done.

References live in `references/` and are loaded on demand, one at a time. Do not
preload them all; that defeats the point of a progressive skill.

## Scale

Pick the smallest tier that fits. Depth changes, order never does.

| Tier | Examples | What you do |
|---|---|---|
| Patch | Copy fix, one spacing or contrast bug, a single icon swap | The affected rules from passes 3 to 6, then verify |
| Component | A card, form, dialog, nav item, table | Passes 2 to 6 with a short plan |
| Page | A landing page, dashboard view, settings screen | All passes, lightweight plan |
| System | New design system, multi-page feature, rebrand | All passes with explicit tokens, state matrix, and motion plan |
| Research | "Which font", "what palette", "is this claim true", evidence for a brief | Evidence pass first, then the design passes that use its findings |

When between two tiers, choose the larger only if the change is hard to
reverse or touches shared code.

## Pass 1: Direction (what is this, and what should it be)

Answer before writing any code:

- Who uses this, in what context (device, light, urgency, expertise)?
- What must the user see first, second, third?
- What single visual direction owns the surface? Commit to one.

**Decide the kind first.** Before style, decide what kind of page this is: a place, a
product, a service, software, hardware, a game, editorial. The kind decides what leads,
how many sections the page needs, and whether an effect belongs at all. `ferrule plan`
returns this from a brief; `references/design-routing.md` explains kind against style.

**Route the style.** Read `references/design-routing.md`. It contains the
category distinctions (visual style, layout pattern, interaction paradigm,
platform material, period aesthetic, thematic genre), a choose/avoid table per
style, the legal combination rules, and the material budget. Use the
`decide.py route` command when you want a ranked shortlist with reasons.

If the task is a small patch inside an existing product, skip routing and use
the product's existing direction. Never restyle shared code to satisfy a
local request.

**Route the research.** If the brief rests on an unverified claim (a typeface
license, a color's contrast, a competitor's interface, a performance number),
send it through the evidence pass before it shapes the design.

## Pass 2: Composition (structure before surface)

Decide, in this order:

1. Content hierarchy: what is a heading, a label, a number, a caveat? Mark it
   up semantically before styling it.
2. Layout: flow-first with flex and grid; container queries for components;
   named breakpoints with a stated change at each. Design at 360px first.
3. Spacing: one scale, one base unit. If the project has tokens, use them.
4. Density: how much whitespace the audience tolerates. Marketing breathes;
   operations tools compact.
5. Measure: body text 45 to 75 characters per line.

Read `references/composition.md` for the grid formulas, modular scales,
Gestalt grouping, and the responsive decision table.

Do not pick fonts, colors, radii, or shadows yet. Composition decisions that
depend on type metrics come after Pass 3.

## Pass 3: Color (a system, not a mood)

1. Define primitives, then semantic tokens, then component tokens. Components
   consume semantics only.
2. Build ramps in OKLCH, not HSL. Keep UI chroma inside the working band.
3. Choose one harmony and state why. One accent competes at a time.
4. Check every text pair before building: WCAG 2.2 contrast is a gate, not a
   preference. Large text and UI borders have their own thresholds.
5. Plan dark mode as re-derived lightness, never as inversion.
6. Provide the reduced-transparency, high-contrast, and forced-colors paths if
   any surface is translucent.

Read `references/color.md`. Run `scripts/decide.py palette`, `contrast`, or
`theme` for computed output rather than manual guessing.

Hard rules: no hue as the only carrier of meaning; no pure black or pure
white as a surface; no decorative gradient standing in for hierarchy. A
gradient is allowed only when you can state what it encodes.

## Pass 4: Type (legible at the size it ships)

1. Choose families by role and constraint, not by fame. Two families maximum;
   one family with a real weight range usually wins.
2. Define the scale, then the sizes you will actually use for UI (small, do
   not inflate body copy to feel premium).
3. Set measure, line-height, and tracking per size. Tighten display sizes,
   loosen body slightly.
4. Load fonts honestly: `font-display`, preload the critical face, fallback
   metrics that prevent layout shift, subsets for the scripts you actually
   support. Verify the license before shipping.
5. Use OpenType features where they carry meaning: `tabular-nums` in tables,
   real small caps or figures where the family offers them, no fake italics.

Read `references/typography.md`. Use `scripts/decide.py fonts` for a ranked,
constraint-filtered shortlist with reasons, and `scripts/decide.py pair` for
pairings that exist in the verified data.

## Pass 5: Surface and interaction (make it feel like one object)

1. Build the state matrix for every interactive element: default, hover,
   focus-visible, active, disabled, loading, empty, error, selected.
2. Pick one surface material and commit: flat, raised, glass, or embossed. Do
   not mix two expressive materials on one surface. Liquid Glass is a controls
   material, never a content material; on the web it is an approximation and
   must be labeled as one.
3. One radius system, one shadow logic, one border color family.
4. Icons: real vector icons sized on the type scale. No emoji as interface
   icons.
5. Keyboard: tab order follows reading order, focus visible on every
   interactive element, dialogs trap and restore focus, escape closes.

Read `references/interface.md` and, for translucent surfaces,
`references/liquid-glass.md`. It includes an SVG refraction technique, its
fallbacks, and its performance limits.

## Pass 6: Motion (purpose or nothing)

Every animation must pass the purpose test before it ships: it orients,
confirms, or connects cause to effect. If you cannot name which, cut it.
Animate `transform` and `opacity`. Respect `prefers-reduced-motion` with a real
alternative, not a disabled button. Never hijack scroll, never animate a
custom cursor, never delay content behind an entrance animation.

Read `references/motion.md` for the ladder (CSS to WAAPI to a library), the
durations and easings that read as professional, and the cleanup contract.

## Pass 7: Evidence (verify, never claim)

Before reporting done:

- Rendered the result at 360px and a wide width, in the real browser.
- Keyboard-only walkthrough of the primary flow.
- Contrast values computed, not eyeballed; attach the ratios.
- Fonts load without layout shift; license checked at source.
- Copy states what the product does. No invented numbers, no fabricated
  reviews, no placeholder testimonials, no "trusted by" logos you cannot
  source.
- Every external claim in the deliverable has a source, or is labeled as an
  assumption.

Read `references/evidence.md` when the task involves research, sourcing,
benchmarks, competitor claims, or any deliverable someone will act on.
Run `scripts/decide.py audit <path>` for mechanical violations and
`scripts/decide.py contrast-file <page.html>` for the contrast of every
text pair it can resolve.

Report results in three buckets: verified (you saw it work), unverified
(implemented, not tested here), blocked (could not do it, with the reason).
This is the definition of done. A task without this report is not finished.

## Universal rules

These hold in every pass and override conflicting local convenience: honesty
beats polish (no invented metrics, testimonials, logos, or test results);
purpose beats decoration; contrast is a gate (failing WCAG 2.2 AA does not
ship); restraint is the default (one direction, one accent, one material, one
motion language); respect the host (existing tokens and conventions win unless
changed with agreement); and small type with real hierarchy beats inflated
body copy.

## Banned by default

Unless the product's own brand system explicitly calls for it, do not produce:

- Purple or violet gradients used as a stand-in for a design decision.
- Pill-shaped buttons as the default geometry.
- Emoji used as interface icons.
- Fake reviews, fake customer counters, fake "trusted by" rows, or logo walls
  built from other companies' marks.
- Vague hero copy that does not say what the product does.
- Scroll-hijacking, parallax on text, custom cursors, or entrance animations
  that delay reading.
- AI-generated stock imagery presented as product screenshots.
- Placeholder body copy in a deliverable.
- Em dashes in interface copy (use a comma, a colon, or a period).

## Gotchas

Facts that contradict the reasonable default. Check these before concluding the code is
correct.

- `overflow: hidden` on `body` hides a horizontal overflow bug rather than fixing it. Find
  the item that refuses to shrink; a grid or flex child with `1fr` needs `min-width: 0`.
- A token declared on a child selector wins on that subtree, so a theme swap on `:root`
  never reaches it. Declare colour and font tokens on `:root` or a theme block.
- Any ancestor with `opacity < 1`, `filter`, or `clip-path` creates a backdrop root and
  silently kills `backdrop-filter` below it. Use `background-color` alpha, never `opacity`.
- A glass surface's real background is the blurred composite behind it. Contrast measured
  against the token alone is not the contrast the user sees.
- `font-display: swap` reflows if fallback metrics do not match. Use `optional` for body
  text, or set `size-adjust` and the metric overrides.
- Two faces at the same `font-size` are not the same optical size. A face with a smaller
  x-height needs about that ratio more size, and no amount of weight fixes it.
- `!important` inside a `prefers-reduced-motion` block is intentional and correct; do not
  remove it as a code smell.
- A chroma value near 0.16 is not displayable at every hue. Gold tops out near 0.113 and
  teal near 0.094 at mid lightness; the browser silently remaps the hue.
- Emoji in prose are content; emoji as icons are a violation. Review decides which, not a
  regex.

## Files in this skill

| Path | Load it when |
|---|---|
| `references/design-routing.md` | Choosing or combining a visual direction |
| `references/composition.md` | Grid, spacing, scale, hierarchy, responsiveness |
| `references/color.md` | Palette, tokens, contrast, dark mode, color vision |
| `references/typography.md` | Family choice, pairing, loading, type scale |
| `references/interface.md` | Components, states, forms, keyboard, dialogs |
| `references/liquid-glass.md` | Translucent surfaces, refraction, fallbacks |
| `references/motion.md` | Any animation or transition |
| `references/evidence.md` | Research, sourcing, claims, report structure |
| `references/gates.md` | Deciding whether a finding blocks a ship |
| `examples/` | Worked examples and anti-patterns |
| `scripts/` (repository root) | Deterministic color, type, routing, and audit tools |
