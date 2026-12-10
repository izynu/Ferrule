# Changelog

All notable changes to Ferrule are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and this project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

- _Nothing yet._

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
