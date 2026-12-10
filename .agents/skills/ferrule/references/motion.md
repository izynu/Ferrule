# Motion

Load this when adding any animation, transition, scroll behavior, or microinteraction.

## 1. The purpose test

Before writing animation code, answer in one sentence: **what does this motion tell the
user that a static change would not?** The only valid answers:

- **Orientation:** it shows where something came from or went (a sheet rising from an
  edge).
- **Feedback:** it confirms an action landed (a button press, a value changing).
- **Continuity:** it preserves context across a state change (morphing a card into a
  detail view).
- **Causality:** it links cause to effect (a field shaking after invalid input is weak
  causality; a toast sliding from the action that produced it is strong).

If the answer is "it looks nice", the motion is decoration. Cut it.

## 2. The ladder

Choose the lowest rung that meets the need.

| Rung | Tool | Use for | Cost |
|---|---|---|---|
| 1 | CSS transitions and keyframes | State changes, hover, focus, show and hide, simple reveals | None |
| 2 | Web Animations API | Programmatic control, interruption, sequencing, animation of non-CSS values | No dependency |
| 3 | A library (Motion, Anime.js, GSAP) | Complex choreography, springs, gesture-driven work | Bundle weight |

Rung 1 is the default. Climb only when the lower rung genuinely cannot do the job.

Rules for rung 1:

- Animate `transform` and `opacity` only. Animating `width`, `height`, `top`, or `left`
  forces layout every frame.
- Use `transition` for state-to-state, `@keyframes` for multi-step and loops.
- Declare transitions on the base state, not the hover state, so both directions
  animate.

## 3. Durations and easing

| Interaction | Duration | Easing |
|---|---|---|
| Hover, focus, color | 120 to 180ms | `ease-out` |
| Button press | 80 to 120ms | `ease-out` |
| Small reveal (dropdown, tooltip) | 160 to 220ms | `cubic-bezier(0.2, 0.8, 0.2, 1)` |
| Panel or sheet | 220 to 320ms | `cubic-bezier(0.32, 0.72, 0, 1)` |
| Page or route transition | 240 to 360ms | `cubic-bezier(0.4, 0, 0.2, 1)` |
| Exit (any) | 0.7 to 0.85 times the enter duration | `ease-in` |
| Spring-feel | 250 to 400ms | `cubic-bezier(0.34, 1.3, 0.64, 1)` |

Rules:

- Exits are faster than enters. A slow exit feels sticky.
- Distances: an element should not travel more than roughly 20 percent of the viewport
  for a routine transition.
- Scale reveals: from 0.96 to 1.0, not 0.5 to 1.0. Large scale changes look cartoonish
  in product UI.
- Duration scales with distance only weakly; a large sheet does not get 900ms.

## 4. The reduced-motion contract

```css
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
    scroll-behavior: auto !important;
  }
}
```

This global kill switch is the floor, not the whole answer. Where motion carried
information, provide a static equivalent: the state still changes, it just does not
travel. Never remove a hover or focus state under reduced motion; those are feedback, not
movement.

Do not offer a "disable animations" toggle as a substitute for the media query. Users who
need reduced motion have already set it.

## 5. Scroll

- Never hijack scroll. No scroll-jacking, no pinned sections that trap the wheel, no
  horizontal scroll-to-read.
- Parallax on text is banned. Parallax on a large image at under 10 percent travel is
  tolerable on a marketing surface if it does not slow reading.
- `IntersectionObserver` reveals are acceptable for content that enters the viewport, but
  the content must be visible without JavaScript and must not be delayed by more than
  one frame of transition.
- `scroll-behavior: smooth` only for same-page navigation, and disabled under reduced
  motion.
- Scroll-linked animation belongs to `animation-timeline: view()` / `scroll()`, which run
  off the main thread, where supported, with a static fallback.

## 6. Page transitions

The View Transitions API gives cross-document and SPA transitions with a real
shared-element morph:

```js
if (document.startViewTransition) {
  document.startViewTransition(() => updateTheDom());
}
```

Rules:

- Give shared elements a `view-transition-name`; keep the name unique per page.
- Duration 240 to 360ms; motion must not block interaction.
- Fall back to an instant swap when unsupported; never animate the whole page with a
  fade when the API is unavailable.
- Do not animate a transition on every navigation if the app is fast; a 300ms transition
  on a 100ms page load is a net slowdown.

## 7. Cleanup

- Keep the handle (`element.animate()` returns an `Animation`). Cancel on unmount.
- Decide explicitly what an interruption means: commit, reverse, or restart.
- Remove `will-change` when the animation ends; leaving it on pins a composited layer.
- Debounce resize-driven animation and cancel the previous frame.

## 8. Performance budget

- Every animation must run at 60fps on a mid-range Android. If it drops frames, it is too
  expensive.
- No animation may span more than one compositor-friendly property plus opacity at a
  time.
- Blur plus transform animated together is the classic jank pattern; avoid it.
- Measure with the browser's performance panel before shipping a complex timeline.

## 9. Motion review checklist

- Each animation answers the purpose test.
- Reduced motion provides a static equivalent for informational motion.
- No scroll hijack, no custom cursor, no parallax on text.
- Durations within the table, exits faster than enters.
- Only transform and opacity animated.
- Interruption behavior defined, cleanup on unmount.
- No entrance animation delays reading.
