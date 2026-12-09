# Design Routing

Load this when the task needs a visual direction chosen or combined. It exists so the
agent commits to one coherent direction with stated reasons instead of assembling a
collage of trends.

## 1. Classify before you choose

The most common design failure is confusing five different kinds of decision. Classify
first, then pick within the category.

| Category | The question it answers | Members |
|---|---|---|
| Visual style | What does it look and feel like? | minimalism, editorial, brutalism, neo-brutalism, glassmorphism, claymorphism, neumorphism, material, flat, maximalism, terminal, hand-drawn, art deco, japandi, retro, memphis, corporate memphis, frutiger aero, cyberpunk, y2k, vaporwave, futuristic HUD, pixel |
| Layout pattern | How is content organized? | bento grid, single column, split hero, master-detail, dashboard grid, editorial spread |
| Interaction paradigm | How does the user move through it? | spatial UI, progressive disclosure wizard, command palette, inline editing |
| Platform material | Which named system material? | Liquid Glass (Apple), Material elevation (Android) |
| Period or genre | Which era or world is staged? | art deco (1920s), retro (mid-century), y2k, cyberpunk, vaporwave |

A bento dashboard wearing minimalism is one layout plus one style, which is legitimate.
Calling bento a style is not.

## 2. The routing table

Each row is a direction, the context it genuinely fits, and the context where it
actively harms the product. When two rows compete, pick by audience and task, not by
which looks better in isolation.

| Direction | Choose when | Avoid when |
|---|---|---|
| Minimalism | Content is the product, reading dominates, brand confidence is quiet | The product's job is to feel playful or expressive; empty space reads as unfinished to the audience |
| Editorial | Long-form publishing, documentation, news, thought leadership, cultural brands | High-density operational tools where scanning beats reading |
| Brutalism | A statement, an art project, a developer tool that wants to signal honesty about its mechanics | Anywhere trust and safety matter: finance, health, government, checkout |
| Neo-brutalism | Consumer tools that want energy and personality with clearer legibility than brutalism | Enterprise, regulated, or accessibility-critical surfaces; thick borders eat space |
| Glassmorphism | Layered chrome over media or a map; the background is content worth seeing | Dense text, forms, tables, low-power devices, and anywhere contrast is already tight |
| Liquid Glass | Native-feeling floating controls over dynamic content on Apple platforms | Content layers, reading surfaces, and any web claim that it refracts (it does not) |
| Neumorphism | A single-material soft control cluster, well-lit and decorative | Forms and controls that must be unmistakable; contrast is inherently low |
| Claymorphism | Friendly consumer onboarding, learning apps, playful brand systems | Dense dashboards, professional tools, data-heavy screens |
| Material | Android apps, cross-platform products that need a familiar, tested system | Brand-differentiated marketing where Material reads as generic |
| Flat | Information-dense tools, icon systems, fast-loading sites with strong type | Products that need to convey physical depth or premium material |
| Maximalism | Culture, music, fashion, a brand whose identity is abundance | Productivity, finance, health, anything with a cognitive load budget |
| Terminal | Developer tools, observability, anything where monospace and status are native | Consumer products where the aesthetic reads as hostile |
| Editorial + minimal | Documentation, magazines, premium SaaS marketing | Playful consumer apps |
| Art deco | Luxury, hospitality, a launch with ceremony | Utility software, everyday workflows |
| Japandi | Calm, wellness, premium lifestyle, quiet luxury | Urgent, dense, or high-contrast operational surfaces |
| Retro, Y2K, Vaporwave, Frutiger Aero, Cyberpunk, Futuristic HUD, Memphis, Corporate Memphis, Hand-drawn, Pixel | A named aesthetic is the point and the audience shares the reference | Trust-critical surfaces (banking, health, government) and any product where the reference will date |
| Spatial UI | Immersive content, 3D, media experiences, visionOS-style presentation | Text-heavy work; depth adds cost without helping the task |
| Bento grid | A feature overview, a marketing overview, a dashboard where the grid is the information architecture | Long reading; the grid fights the narrative |
| Command palette | Expert tools with many actions and a keyboard-fluent audience | First-time users with no vocabulary for the actions |
| Progressive disclosure | Complex forms and settings where most users need few fields | Simple flows; hiding things creates work |

## 3. Combining directions without a collage

Rules that keep a hybrid coherent:

1. One **primary** direction owns palette, surfaces, radii, shadows, type, and motion
   feel. Every surface inherits it.
2. At most two **secondary** techniques, each borrowed only where it adds function. If
   removing it loses no function or clarity, it does not ship.
3. **Material budget:** at most two expressive materials per surface region. Glass blur,
   embossing, clay inflation, heavy skeuomorphic texture, and hard brutalist shadows each
   count as one. Flat fills, plain borders, and standard elevation are free.
4. One **hierarchy mechanism.** Minimalism uses scale and space; editorial uses type
   contrast; brutalism uses weight and position. Secondary directions must not introduce
   a rival mechanism.
5. One **focus ring**, one **pressed-state logic**, one **motion language** across the
   whole product.

Legitimate combinations:

- Minimal + bento: quiet surfaces, strict module grid.
- Editorial + glass: magazine type, a glass side rail over media, content stays opaque.
- Terminal + command palette: monospace density with a keyboard-driven action layer.
- Japandi + editorial: muted natural palette with a strong typographic scale.
- Liquid Glass + audit trail: glass floating actions, opaque content with visible
  provenance.

Illegitimate combinations, and why:

- Glass over every card: no hierarchy, contrast fails, negative performance.
- Neo-brutalism inside an enterprise admin: the borders and candy fills fight density.
- Purple gradient hero with a pill-shaped CTA and a "trusted by" logo row: the default
  template, not a direction.
- Two materials on one z-plane (clay card with a glass header on top): the depth story
  becomes incoherent.

Record which direction owns the material and which owns the hierarchy. A combination note
that says "minimal with bento and a little glass" is not a decision; a note that says
"minimal owns type and surface, bento owns layout, glass only on the floating toolbar"
is.

## 4. Deciding under disagreement

When a stakeholder says "make it pop" or "make it premium", translate before choosing:

- "Premium" almost always means: smaller type, fewer colors, more space, one restrained
  material, tighter tracking on display sizes, and real detail in states.
- "Modern" usually means: current type, generous spacing, one accent, and no drop
  shadows that read as 2014.
- "Fun" means: a real palette, not a random one; expressive type; one playful element
  used precisely.

Record the interpretation you are using. If it is wrong, it is at least auditable.

## 5. Using the decision tool

`python3 scripts/decide.py route --brief "<what you are building>" --audience "<who>"` returns a
ranked shortlist with the reason attached to each direction and the material budget
already applied. Use it as a starting point, then apply this file to confirm or reject.

The tool reads `data/routes.json`, so its reasoning is inspectable and editable. If you
disagree with a route, fix the data, not the output.
