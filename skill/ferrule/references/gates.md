# Gates

Every rule Ferrule enforces has a severity. Without one, a reviewer cannot tell a
non-negotiable from a preference, and every disagreement becomes a matter of taste. There
are exactly three tiers and no fourth.

## The three tiers

| Tier | Meaning | Behaviour |
|---|---|---|
| **floor** | Never waivable. A violation means the work does not ship. | Blocking. No waiver accepted. |
| **reflex** | A default that must be followed unless the product's own system overrides it, with a stated reason. | Blocking unless waived in writing. |
| **finish** | Polish. Worth fixing, never worth blocking a ship over. | Reported, not blocking. |

A waiver is a single comment block at the top of the output stylesheet or the design note:

```css
/* ferrule | waive r12 | guard: brand system specifies capsule controls | reason: documented in the client style guide, section 4 */
```

A waiver is accepted only when both fields are present, the reason is at least 24
characters, and it does not merely restate the guard. A waiver that says "looks better"
is a floor violation in disguise.

## Floor

These are the rules where the alternative is a lie, an accessibility failure, or an
incoherent surface.

| id | Rule |
|---|---|
| f01 | No fabricated metrics, reviews, testimonials, or "trusted by" claims. |
| f02 | No claim presented as verified without a source that was actually read. |
| f03 | Body text meets WCAG 2.2 AA contrast (4.5:1, or 3:1 large), computed, not eyeballed. |
| f04 | Every interactive element is keyboard operable and has a visible focus indicator. |
| f05 | No control whose only affordance is hover. |
| f06 | Semantic HTML first; no clickable `div` or `span` where a button or link belongs. |
| f07 | Every form input has a visible, associated label. |
| f08 | One `h1` per page, headings in document order. |
| f09 | No horizontal scrolling of the page at 320px. |
| f10 | Motion respects `prefers-reduced-motion` with a functional alternative. |
| f11 | No placeholder copy (lorem ipsum, "coming soon" body text) in a deliverable. |
| f12 | No emoji used as an interface icon. |
| f13 | Images that convey meaning have alt text; decorative images have `alt=""`. |
| f14 | No state communicated by colour alone; add an icon, label, or lightness step. |
| f15 | A glass or translucent control has an opaque fallback that passes contrast. |

## Reflex

Defaults that hold unless overridden deliberately.

| id | Rule |
|---|---|
| r01 | One visual direction owns the surface; no collage of styles. |
| r02 | One material per surface region, at most two expressive materials per page. |
| r03 | Purple or violet gradients are not used as a design decision. |
| r04 | Controls do not default to pill geometry; the radius is a measured value. |
| r05 | Body text is 15 to 17px, not inflated to feel premium. |
| r06 | Two families maximum. |
| r07 | Every interactive element has the full state matrix, including disabled, loading, error. |
| r08 | One spacing scale on a 4px or 8px base; no off-scale literals. |
| r09 | Reading measure is 45 to 75 characters for body text. |
| r10 | Dark mode is derived, not inverted; every pair is re-checked. |
| r11 | Every animation passes the purpose test; no scroll hijacking, no custom cursor. |
| r12 | No entrance animation that delays reading content. |
| r13 | Fonts are verified for license and script coverage before shipping. |
| r14 | Text is not justified; text spacing overrides do not clip (WCAG 1.4.12). |
| r15 | Existing project tokens and conventions are used before new ones are introduced. |
| r16 | Icons come from a real icon set, sized on the type scale. |
| r17 | Empty, loading, and error states are designed, not left blank. |
| r18 | UI chroma stays inside `min(0.16, 0.9 x sRGB gamut at that hue)`. |
| r19 | The four legal fallbacks exist for any translucent surface: no support, reduced transparency, high contrast, forced colours. |
| r20 | Em dashes are not used in interface copy; use a comma, colon, or period. |

## Finish

Worth doing, never worth blocking.

| id | Rule |
|---|---|
| s01 | Optical size compensation applied when pairing faces with different x-heights. |
| s02 | `font-variant-numeric: tabular-nums` in tables and aligning numeric columns. |
| s03 | Real small caps or figures; no synthesis. |
| s04 | Specular edge present on glass surfaces. |
| s05 | Scroll padding set so sticky headers do not hide focus targets. |
| s06 | Toast and status messages dismissible; `role="status"` used for polite updates. |
| s07 | Reduced-motion alternative keeps state feedback, not only removes movement. |
| s08 | Chrome accents confined to small elements, never body text. |
| s09 | Gradient text has a solid colour fallback. |
| s10 | Print stylesheet degrades to readable black on white. |

## Using the tiers

- In a review, report findings with their id and tier. `f` findings stop the ship, `r`
  findings stop it unless waived, `s` findings are notes.
- In `scripts/decide.py audit`, mechanical checks map to an id; the tier decides whether
  the command exits non-zero.
- Never invent a tier for a rule that is not listed. If a new rule matters, add it here
  first, with its id, so it can be cited and waived consistently.

## Mechanical coverage

`scripts/decide.py audit` enforces these ids directly and exits non-zero only for `f` and
`r` findings:

| id | Check |
|---|---|
| f01 | Social-proof and usage-counter patterns |
| f11 | Placeholder copy |
| f12 | Emoji in markup |
| r01 | Vague hero text |
| r03 | Purple or violet gradient |
| r04 | `border-radius`/`width`/`height: 999px` |
| r11 | Custom cursor, unguarded smooth scroll |
| r20 | Em dash in copy |

Everything else in the floor and reflex tiers requires a reviewer, because it depends on
context the tool cannot see. Say which findings were machine-checked and which were
reviewed; "the audit passed" is not the same as "the page is accessible".
