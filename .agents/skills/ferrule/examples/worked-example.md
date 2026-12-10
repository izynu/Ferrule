# Worked example: a billing settings page

A complete run at Component-to-Page tier, compressed. This shows the sequence in
practice, not a template to copy.

## Request

"Add a billing settings page. It should show the current plan, let the user change plan,
and update the payment method. Use our existing tokens."

## Pass 1: Direction

Existing product, so no routing: inherit the product's direction. The only decision is
density. Settings is an operational surface, so compact: 32 to 40px rows, 13px secondary
text, one primary action per section. Unverified premise: does the product already have a
payments provider? Check the code before designing a form that duplicates it.

## Pass 2: Composition

Hierarchy: current plan first, change plan second, payment method third, invoice history
last. Single column, max 68ch for prose, 720px container. At 360px, the plan comparison
table becomes a stacked list of two options, not a horizontal scroll.

Semantic markup first: `<section>` per concern with an `<h2>`, a `<form>` for the payment
method, `<button>` for actions.

## Pass 3: Color

Use existing tokens. One new value is needed: a success state for "payment method
updated". It uses the product's existing success token, not a new green. Contrast checked:

```
success text on surface: 6.1:1  (AA text)
primary button text:     14.2:1 (AA text)
muted label on surface:  5.8:1  (AA text)
```

## Pass 4: Type

Existing families. The price uses tabular figures so the three plan columns align. Section
headings at 21px, body at 15px, labels at 13px uppercase with 0.06em tracking.

## Pass 5: Surface and interaction

Flat surfaces; glass is not appropriate for a settings form. State matrix built for the
save button, the plan cards, and the card input. The confirmation dialog uses `<dialog>`
with `showModal()`, restores focus to the triggering button on close, and Escape cancels.

Error state on an expired card is an inline message linked by `aria-describedby`, with an
icon and text, not a red border alone.

## Pass 6: Motion

One animation: the dialog opening, 240ms, transform and opacity. Reduced motion removes
the transition and the dialog appears instantly. No entrance animations on the sections.

## Pass 7: Evidence

Verified:

- Rendered at 360px and 1280px; no horizontal scroll.
- Keyboard path: plan card, change plan, payment form, save, dialog, escape. Focus visible
  at every step.
- Contrast computed for the three new pairs, ratios above.
- Tabular figures align in all three plan columns.

Unverified:

- Real payment provider integration; the UI was built against a mock response.
- Screen reader announcement of the success toast; tested with one reader only.

Blocked:

- Invoice history needs an API endpoint that does not exist in this branch.

The report is the deliverable. The page is not "done" until the blocked item is named.
