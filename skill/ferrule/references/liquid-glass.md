# Liquid Glass

Load this when a surface calls for translucent, adaptive material, and when the work must
be honest about what a browser can actually do.

## 1. What Liquid Glass is

Liquid Glass is the material introduced across Apple's 2025 platforms. It combines
optical properties of glass (it lenses and refracts the content behind it) with a sense
of fluidity (it morphs as controls move), and it adapts automatically to light and dark,
increased contrast, and reduced transparency settings.

It ships in two forms:

- **Regular:** the default for controls and navigation, balancing legibility with
  content visibility.
- **Clear:** more transparent, for immersive media-over-content experiences, never for
  text-heavy surfaces.

The defining rule is the layer contract: **glass is for controls, never for content.**
If a translucent panel contains a paragraph of body copy, that is decorative
glassmorphism, not Liquid Glass.

## 2. What the web can and cannot do

| Property | Native | Web approximation |
|---|---|---|
| Blur of content behind | Composited by the OS | `backdrop-filter: blur()` |
| Refraction and lensing | Real optical effect | Not reproducible by CSS alone; SVG displacement is an approximation |
| Saturation lift | Automatic | Manual `saturate()` in the filter chain |
| Adaptation to appearance | Automatic | Manual `prefers-color-scheme`, `prefers-contrast`, `prefers-reduced-transparency` |
| Specular edge | Provided by the system | A 1px inset highlight plus a hairline ring |
| Morphing between states | System-driven | CSS transitions on transform, scaled down |

Call it an approximation in code comments and docs. It blurs and highlights; it does not
refract, unless you implement the SVG technique in section 6 and label it as a
simulation.

## 3. The base approximation

```css
.glass {
  background: color-mix(in oklab, var(--glass-tint) 62%, transparent);
  backdrop-filter: blur(var(--glass-blur)) saturate(var(--glass-saturate));
  -webkit-backdrop-filter: blur(var(--glass-blur)) saturate(var(--glass-saturate));
  border: 1px solid color-mix(in oklab, white 18%, transparent);
  border-radius: var(--radius-lg, 18px);
  box-shadow:
    inset 0 1px 0 color-mix(in oklab, white 55%, transparent),
    inset 0 -1px 0 color-mix(in oklab, black 8%, transparent),
    0 10px 30px color-mix(in oklab, black 30%, transparent);
}
```

Tuned values:

| Token | Light | Dark | Notes |
|---|---|---|---|
| `--glass-tint` | warm near-white | cool near-black | Tint with the brand hue at C under 0.01 |
| `--glass-blur` | 14 to 20px | 16 to 24px | Small controls 8 to 12px; large panels 20 to 28px |
| `--glass-saturate` | 1.4 to 1.6 | 1.6 to 1.9 | Below 1.3 looks milky; above 2.0 looks neon |
| Fill alpha | 0.55 to 0.70 | 0.45 to 0.62 | Under 0.45 contrast usually fails |

Details that sell the material: a 1px inset light on the top edge, a hairline darker on
the bottom edge, and a single soft ambient shadow. No glowing borders, no rainbow
borders, no inner glow saturation above 2.0.

## 4. Layers and z-index contract

```css
--z-content: 0;      /* opaque */
--z-glass: 10;       /* floating chrome only */
--z-scrim: 20;       /* modal backdrop */
--z-modal: 30;
--z-toast: 40;
```

Glass never sits over content that must be read, and content never sits on glass without
its own opaque layer. Stacked glass on glass multiplies blur cost and destroys contrast;
if two glass panels overlap, one of them should be opaque.

## 5. Fallbacks (not optional)

```css
@supports not ((backdrop-filter: blur(1px)) or (-webkit-backdrop-filter: blur(1px))) {
  .glass { background: var(--surface-raised); }
}

@media (prefers-reduced-transparency: reduce) {
  .glass {
    background: var(--surface-raised);
    backdrop-filter: none;
    -webkit-backdrop-filter: none;
  }
}

@media (prefers-contrast: more) {
  .glass {
    background: var(--surface-raised);
    backdrop-filter: none;
    border-color: var(--text);
  }
}

@media (forced-colors: active) {
  .glass { background: Canvas; border: 1px solid CanvasText; }
}
```

If a fallback is missing, the control becomes unreadable for exactly the users who asked
for readability. That is a bug, not a degraded state.

## 6. Refraction, simulated

A true refraction needs to displace the backdrop by a lens-shaped normal map. CSS cannot
sample the backdrop into a filter chain, but two viable simulations exist.

**A. Displacement on a duplicated layer.** Duplicate the background element inside the
glass container, apply an SVG `feDisplacementMap` with a radial bump map, and clip it to
the rounded shape:

```html
<svg width="0" height="0" aria-hidden="true" focusable="false">
  <filter id="lens" x="-20%" y="-20%" width="140%" height="140%">
    <feTurbulence type="fractalNoise" baseFrequency="0.008 0.012"
                  numOctaves="2" seed="4" result="noise"/>
    <feGaussianBlur in="noise" stdDeviation="6" result="soft"/>
    <feDisplacementMap in="SourceGraphic" in2="soft"
                       scale="14" xChannelSelector="R" yChannelSelector="G"/>
  </filter>
</svg>
```

Cost: one extra composited layer and a displacement filter per glass surface. Reserve it
for a single hero control, not a whole navigation bar. It is scale-dependent and should
be re-tuned per size; `scale="14"` is a starting point for a 200 to 400px control.

**B. Edge-refraction illusion.** A conic or radial gradient border with a darker inner
edge and a brighter outer rim, cheap and stable:

```css
.glass-edge {
  background:
    radial-gradient(120% 120% at 50% 0%, transparent 60%, color-mix(in oklab, white 10%, transparent) 100%),
    var(--glass-fill);
  box-shadow: inset 0 0 0 1px color-mix(in oklab, white 22%, transparent);
}
```

Prefer B for everything except a deliberately featured surface. A is a demonstration, not
a default.

## 7. Performance

`backdrop-filter` forces the browser to composite the region behind the element on every
frame it changes. Rules:

- One blurred region per viewport region, not per card.
- Never animate `backdrop-filter` itself; animate `opacity` or `transform` on the layer.
- Avoid blur on scrolling containers with many children; it janks on mid-range phones.
- Cap the blur at 24px; larger radii cost more and rarely look better.
- Add `will-change: transform` only while a transform is animating, and remove it after.
- Disable the blur entirely under `prefers-reduced-motion` tablets on low-power devices
  via a `(update: slow)` media query where supported.

## 8. When not to use it

- Dense reading surfaces, forms, and tables. Content is opaque; the material is chrome.
- Any surface that must pass a strict audit without a tested opaque fallback.
- Static marketing where the glass adds no function; a flat surface would be calmer.
- Print and email, where backdrop filters do not exist.
- Any place where you would have to say "trust me, it looks good" without measuring
  contrast.

## 9. Acceptance checklist

- Material appears only on controls and floating chrome.
- Contrast measured on the worst-case backdrop, with the glass fill included in the
  calculation.
- Fallbacks for no-support, reduced transparency, high contrast, and forced colors.
- One blurred region per view; no blur animation.
- Reduced motion path that keeps the material static.
- The docs call it an approximation and name which parts are simulated.
