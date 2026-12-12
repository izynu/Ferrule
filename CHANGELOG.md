# Changelog

All notable changes to Ferrule are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and this project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added in 1.1.0

- A Python package, `ferrule`, with a CLI, so Ferrule works without an AI agent.
- A portable copy of the skill at `.agents/skills/ferrule`, the convention Codex, Gemini,
  Goose, OpenCode, Windsurf and Zed read.
- Fourteen host adapters with an honest support level, generated from one registry, plus a
  compatibility matrix with a source URL and limitation for each.
- An installer that links or copies into detected hosts, records what it wrote, refuses to
  overwrite anything that is not Ferrule, and supports dry-run and uninstall.
- The executable design intent contract: `.ferrule/intent.yaml`, with validation, diff,
  export and a JSON schema.
- Design-system discovery: framework, UI library, token files, colours, type and
  breakpoints, with duplicate-token and font-sprawl findings.
- A verification engine where every rule carries a gate id and a tier, degrades to
  UNVERIFIED without evidence, and never reports PASS on a check it could not run.
- Browser verification through Playwright plus a bundled Node probe, with a real keyboard
  walk for focus, inherited-background resolution for contrast, and five viewports.
- Design proof passports with staleness detection against the intent fingerprint.
- A design impact graph that maps a changed file to affected tokens, pages, rules and
  proofs, with a reason for each.
- An MCP server over stdio with nine tools, supporting both the stateless 2026-07-28
  revision and the legacy initialize handshake.
- 65 tests, run in CI on Python 3.9 and 3.12, plus a release workflow that builds a wheel
  and smoke-tests it in a clean environment.

### Verifier accuracy and ten new rules

Running the verifier against Ferrule's own site found four false positives. All four were
bugs in the verifier, not the site, and all four are fixed:

- rules parsed markup inside `<script>` bodies, so a template string containing an
  `<input>` was reported as an unlabelled field
- `r06` counted CSS variable names as font families instead of resolving them, and counted
  a monospace utility face against the two-family budget
- `r08` read `clamp()` bounds as scale steps and treated 1 to 3px hairlines as off-scale
- the page scanner walked `_partials/` and `_pages/`, so a build fragment with no `h1` was
  reported as a heading defect

Ten rules added from the web interface guidelines, in `engine/rules_extra.py`: links are
links, mobile field size, zoom allowed, page title, page language, paste allowed,
destructive confirmation, icon buttons named, typographic quotes, tabular numerals. Each
has a test that plants the defect and a test that proves it stays quiet.

Ferrule's own site now: 26 passes, 5 unverified, 1 not applicable, 0 failures.

### Fixed after the catalogue work

- Catalogue ranking let a generic noun win: "coffee shop" returned Florist/Plant Shop
  because "shop" appears in its name while "coffee" appears in no row at all. Generic
  container nouns are now weighted down, and a synonym falls back to its own idf when the
  typed word is absent from the catalogue, so "coffee roastery" reaches Bakery/Cafe.

- The header's gold underline never rendered: the link is `inline-flex`, so the
  `::after` rule collapsed to a zero-width flex item. It is absolutely positioned and
  drawn with a transform now, so it also animates in and out.
- Switching pages showed no header animation. The header's transition was set to
  `animation: none` and nothing else was named, so only a plain crossfade ran. The
  active nav item now carries `view-transition-name: nav-active`, so the indicator
  morphs from the old page's item to the new one.
- `ferrule browser` could not measure a site served under a URL prefix: it rooted the
  static server at the directory, so `/Ferrule/css` 404d and every check ran on
  unstyled HTML. `full_report` takes `base_path` and exposes the directory under it.

### Adopted from three reference skills

Studied Hallmark, ui-ux-pro-max and the taste skill, and took the mechanisms that
Ferrule lacked, rewritten in Ferrule's own style rather than copied:

- `ferrule plan`: a brief becomes a kind (place, product, service, software, hardware,
  gaming, editorial) with what leads, a visual budget, a screen order and the gates that
  matter. Credit to the taste skill's kind-first structure.
- `ferrule critique`: six axes from 1 to 5 before any CSS exists, a log so consecutive
  builds do not converge, and a warning when a build repeats the last one. Credit to
  Hallmark's pre-emit critique.
- `ferrule lookup`: BM25 over a 1,000-row catalogue (89 styles, 194 products, 194 colour
  systems, 74 type pairings, 141 UX rules, 25 charts). Credit to ui-ux-pro-max, whose
  data this is; its licence governs the subset in `ferrule/data`.
- `ferrule lint`: the static half of the gate list, as a regex linter that states what it
  cannot see. Run against Ferrule's own site it found two real defects, both fixed.
- Three more MCP tools: plan, lookup, lint.

### Added after the 1.1.0 package work

- axe-core inside the browser probe, and a `browser` MCP tool. Ten pages scan clean.
- Lighthouse behind `ferrule perf` and `--perf`, reporting Core Web Vitals and the largest
  opportunities, plus a `performance` MCP tool.
- An HTTP MCP transport: loopback by default, refuses a remote bind without
  `--allow-remote` and a bearer token, no CORS, rate limited.
- Clean directory URLs on the site: `/method/` instead of `/method.html`.
- Scroll reveals and cross-document View Transitions, both disabled under reduced motion.
- A verification page and a limitations page.

### Fixed after the 1.1.0 package work

- The chrome wordmark had `color: transparent`, which is unmeasurable and fails in forced
  colours. It now has a solid colour, a clip fallback, and a forced-colors path, and the
  darkest gradient stop clears 4.5:1 in both themes.
- Every wide table and code block was a scroll region no keyboard user could scroll.
  The build now emits `tabindex="0"` and a labelled role region.
- A disabled demo button used `opacity: 0.45`, dropping its text to about 2:1.
- Scroll reveals used `will-change` permanently, pinning composited layers.

### Fixed in 1.1.0

- The README claimed 15/20/10 gate rules; the file has 18/25/10. A repository check now
  compares stated counts against the data.
- Canonical URLs pointed at a placeholder domain that does not resolve.
- Heading levels skipped from h2 to h4 on nine pages.

### Added after 1.0.0

- `evals/trigger.json` and `evals/run.py`: 24 labelled trigger queries with a recall and
  precision floor, run in CI. The description was rewritten around user vocabulary and
  moved from recall 0.08 to 0.92 at precision 1.00.
- `evals/quality.json` and `evals/scores.py`: a defective fixture the gates must flag and a
  clean fixture where they must stay silent.
- `scripts/contrast_audit.py` and `decide.py contrast-file`: per-element contrast resolution
  for an HTML page, including simple inheritance, class selectors, and alpha compositing.
- `references/gates.md` wired into the audit: every finding now carries a gate id and a
  floor, reflex, or finish tier, and only floor and reflex findings exit non-zero.
- Audit and eval checks in `scripts/audit.py` and the CI workflow.

### Fixed in 1.0.0 before release

- The UI chroma band was documented as 0.06 to 0.16 flat, which is not displayable at every
  hue. Gold tops out near 0.113 and teal near 0.094 at mid lightness. The engine now clamps
  per hue and reports the cap.
- APCA guidance used a single Lc 75 target. It now uses a role table (body 75, content 60,
  large 45, UI 30, hairline 15).
- The type reference now requires x-height compensation when pairing; Instrument Sans and
  Newsreader differ by 1.20, so the serif runs at 1.2x.
- The liquid glass reference now covers backdrop roots, which silently disable the effect.
- The evidence reference now records fetch failures and uses volatility classes for recency.
- SKILL.md frontmatter is validated against the Agent Skills spec: six keys, exact
  directory-name match, description length.

## [1.0.0] - 2026-12-10

First release.

### Added

- One Agent Skill, `ferrule`, with a seven-pass method: direction, composition,
  color, type, surface, motion, evidence. Five scale tiers from patch to system.
- Eight references loaded on demand: routing, composition, color, typography,
  interface, liquid glass, motion, evidence.
- 31 visual directions with choose and avoid conditions, and a combination rule
  set with a two-material budget.
- Standard-library CLI with seven commands: `palette`, `contrast`, `theme`,
  `route`, `fonts`, `pair`, `audit`.
- Data layer: 165 font records with license and source, 66 curated pairings,
  31 routes.
- Plugin and marketplace manifests, plus two commands: `ferrule:audit` and
  `ferrule:palette`.
- Project site, eleven static pages, dark by default with a persisted light
  theme, and a working color and glass lab.
- Repository audit and rendered contrast checks.

### Notes

- Color math is independently implemented from the WCAG 2.2 relative luminance
  formula, APCA-W3, and OKLab. Round trips and reference values are covered by
  `scripts/audit.py`.
- Font records and pairings derive from Fontlore (MIT). Verify licenses at the
  source URL before shipping a typeface.

### Known limits

- No controlled study measures whether the method improves outcomes. The tools
  compute what they claim; the qualitative effect is unverified.
- The web glass material is an approximation. It blurs and highlights; it does
  not refract.
