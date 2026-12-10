# Interface

Load this when building or reviewing components, forms, navigation, dialogs, tables, or
any interactive surface.

## 1. The state matrix

Every interactive element has states. Build all of them; a component with only a default
and a hover is unfinished.

State must be **perceivable**, not just programmatic: users act on visible signifiers, and
a state announced only to assistive technology but not visible is not a state for most
users.

| State | What it must show | Notes |
|---|---|---|
| Default | Resting appearance | The only one designers usually build |
| Hover | Subtle change, pointer devices only | Never the only affordance |
| Focus-visible | Ring at 3:1 against both control and background | Keyboard only, via `:focus-visible` |
| Active / pressed | Immediate feedback, usually 1px translate or a darker fill | Must feel instant |
| Disabled | Reduced contrast, `cursor: not-allowed`, no hover | Still legible; 3:1 where possible |
| Loading | Spinner or skeleton in place, control locked | Announce with `aria-busy` |
| Empty | What the absence means, and the way out | A blank region is a bug |
| Error | Message next to the field, icon plus text, color plus wording | Not color alone |
| Success / selected | Persistent, unambiguous | Escape hatch always available |

Focus ring pattern that survives forced colors and dark backgrounds:

```css
:where(a, button, input, select, textarea, [tabindex]):focus-visible {
  outline: 2px solid var(--ring);
  outline-offset: 2px;
  border-radius: inherit;
}
```

Do not remove focus styles without replacing them. `outline: none` on its own is a bug.

## 2. Targets and spacing

- Target 44 by 44 CSS pixels for touch (24 by 24 minimum under WCAG 2.2 SC 2.5.8, but 44
  is the practical bar).
- Separate adjacent targets by at least 8px.
- Inline actions inside text need padding that does not disturb the line box; use
  `padding-block` on the inline element rather than a nested box.

## 3. Keyboard

- Tab order follows the visual reading order. Fix it with DOM order, not `tabindex="0"`
  scattered through the markup.
- One `tabindex="0"` per interactive element. Positive `tabindex` values are banned.
- Tab moves between components; arrow keys move within a composite (tabs, radio group,
  menu, listbox). A composite exposes exactly one tabbable child through a roving
  `tabindex`, so Tab does not walk through every option.
- Every action reachable by pointer is reachable by keyboard, including drag-only ones.
  WCAG 2.2 SC 2.5.7 requires a single-pointer, non-drag alternative unless dragging is
  essential; provide buttons, a menu, or arrow-key movement.
- A component receiving focus must not be entirely hidden by author content (SC 2.4.11).
  Sticky headers, cookie bars, and chat widgets are the usual culprits; set both
  `scroll-padding-top` and `scroll-margin-top` to the sticky height.
- Repeated help mechanisms keep the same relative position on every page (SC 3.2.6), and
  do not ask for the same information twice in one process (SC 3.3.7).
- Shortcuts are documented in a help surface and are not single-key.

## 4. Dialogs, popovers, menus

Use native elements first:

- `<dialog>` with `showModal()` gives focus trapping, escape handling, a `::backdrop`, and
  inertness of the rest of the page for free. Style `::backdrop`. A hand-built modal must
  reproduce all four, or it will leak focus and fail screen reader users.
- Restore focus to the trigger when the dialog closes.
- Set an accessible name with `aria-labelledby` pointing at the visible title.
- Escape closes. Outside click closes unless the dialog holds unsaved data.
- Menus built as `<details>` plus positioned content work well for disclosure. Add role
  semantics and arrow-key movement only when you are implementing a real menu; otherwise
  a list of links styled as a menu is a lie to screen readers.

Choose the mechanism by what it does, not by how it looks:

| Need | Element |
|---|---|
| Push inline content open beneath the control | Disclosure (`<details>`, or a button with `aria-expanded`) |
| Float lightweight content above the page, light dismiss | Popover API (`popover`, `popovertarget`) |
| Block the page until the user decides | `<dialog>` with `showModal()` |
| Move focus to a new screen | Navigation, with focus managed on arrival |

## 5. Forms

- Every input has a visible `<label>` associated by `for` and `id`. Placeholder is not a
  label.
- Group related fields with `<fieldset>` and `<legend>`.
- Validate on blur and on submit, not on every keystroke. Never clear a field on error.
- Error text is in the DOM, linked with `aria-describedby`, and announced. Color alone is
  not an error.
- Disable submit only when submitting; otherwise let the user submit and see the errors.
- Ask for the minimum. Every field is a cost. Do not ask twice (WCAG 2.2 SC 3.3.7,
  redundant entry).
- Autocomplete tokens (`autocomplete="email"`, `"cc-number"`, `"one-time-code"`) are
  mandatory for common fields; they save time and reduce errors on mobile.

## 6. Navigation

- One `<nav>` per landmark area, each with an accessible name
  (`aria-label="Primary"`).
- The current page is marked with `aria-current="page"`.
- Skip link is the first focusable element, visible on focus.
- Mobile navigation uses a disclosure button with `aria-expanded` and `aria-controls`,
  not a hover menu. Lock body scroll when a full-screen sheet is open, and restore it on
  close.
- Breadcrumbs use an ordered list and `aria-label="Breadcrumb"`.

## 7. Tables and data

- `<caption>` or an accessible name on every table that carries information.
- `<th scope="col">` and `<th scope="row">`; sortable headers are buttons inside the
  header cell.
- Wrap wide tables in a scroll region with `role="region"`, `tabindex="0"`, and a label
  so keyboard users can scroll horizontally.
- Numerals align right and use tabular figures; text aligns left.
- Do not reduce row height below 32px on touch surfaces.

## 8. Loading and empty

- **Skeleton** for content with known shape, no animation beyond a slow shimmer, and
  never for more than roughly 1.5 seconds without also showing a label.
- **Spinner** only for actions, next to the trigger, replacing the button label with
  `aria-busy="true"`.
- **Progress** only when you can report real progress. A fake progress bar is a lie.
- **Empty** state explains what will appear, why it is empty, and the primary action.
  Never a blank pane.

## 9. Notifications

- Inline messages for validation, close to the cause.
- A toast for background results; it must not be the only source of important
  information, and it must be dismissible.
- `role="status"` for polite announcements, `role="alert"` for errors that need
  immediate attention. Misuse of `alert` is the most common screen reader bug: it
  interrupts.

## 10. Review checklist

- Every interactive element has focus, hover, active, disabled drawn.
- Keyboard-only path through the primary flow works, with visible focus at every step.
- No `div` or `span` with a click handler; real `button` or `a`.
- All images have alt text, decorative ones have `alt=""`.
- Zoom to 200 percent without loss of content or horizontal scroll.
- Text spacing overrides (`line-height 1.5`, `letter-spacing 0.12em`, `word-spacing
  0.16em`) do not clip content (WCAG 1.4.12).
- Motion honors `prefers-reduced-motion`.
- Forced-colors mode leaves borders and focus rings visible.
