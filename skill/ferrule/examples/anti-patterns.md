# Anti-patterns

Each entry is a failure Ferrule exists to prevent, with the corrected approach. These are
review rules, not style opinions.

## Template defaults

**Purple gradient hero with a pill CTA and three feature cards.** The palette has no
relationship to the product, the geometry is the default of every generator, and the
cards say nothing specific. Corrected: derive one direction from the audience, choose an
accent with a stated job, use a measured radius, and replace the feature cards with a
real screenshot or a specific capability.

**Glass card on every element.** Translucency used everywhere eliminates hierarchy and
fails contrast on the worst backdrop. Corrected: glass on floating chrome only, content
opaque, one blurred region per view.

**Emoji as icons.** Platform-dependent rendering, no consistent optical size, unreadable
to some screen readers. Corrected: a real icon set sized on the type scale.

## Color

**Checking contrast by eye.** A muted gray that "looks fine" on a dark card is often 2.9:1.
Corrected: compute the ratio and attach it.

**Inverted dark mode.** Taking the light palette and flipping lightness produces muddy
mid-grays. Corrected: re-derive lightness, raise accent chroma, re-run the gates.

**Hue as the only signal.** A red dot for error and a green dot for success, with no label.
Corrected: add an icon and text; hue is a second channel, not the first.

## Type

**Body copy inflated to 19px to feel premium.** Slower to read, less content per screen,
hierarchy collapsed. Corrected: 15 to 16px body, hierarchy from weight and space.

**Three families.** Almost always a sign there is no type direction. Corrected: one family
with a real weight range, or two paired on one contrast axis.

**A display face used for body text.** Corrected: choose by role; the body face is the
important one.

## Layout

**Every section is a centered card.** No rhythm, no hierarchy. Corrected: vary the
composition by content, use asymmetry where it helps scanning.

**A three-column row regardless of content.** The grid decides the content. Corrected:
choose the grid from the content.

## Motion

**Entrance animations on every section.** Content is delayed for decoration, and reduced
motion users get a worse experience. Corrected: content is visible; motion confirms
actions, not arrival.

**Keyframes on width, height, or blur.** Layout and paint on every frame. Corrected:
transform and opacity; blur is never animated.

## Copy and claims

**"Trusted by thousands."** Unverifiable, and the kind of sentence that makes the rest of
the page suspect. Corrected: a named, sourceable fact, or nothing.

**A metric with no date.** "40% faster" measured when, against what. Corrected: number,
date, method, or labeled as unverified.

**Vague hero copy.** "The future of work, reimagined." Corrected: one sentence that states
what the product does and for whom.
