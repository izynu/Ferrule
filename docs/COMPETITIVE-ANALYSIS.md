# Competitive analysis

What the other design skills actually do, read from their repositories on 2026-12-12, and
where Ferrule is genuinely different. Every claim here cites a file that was opened. No
star counts are quoted because the GitHub API was rate-limited during this pass and a
number that could not be checked twice is not evidence.

## What was read

| Project | Files opened | What it is |
|---|---|---|
| [pbakaus/impeccable](https://github.com/pbakaus/impeccable) | `README.md`, `PRODUCT.md`, `skills/SKILL.src.md`, `crates/`, `scripts/build.js`, `package.json` | A design vocabulary skill **plus a Rust engine**: 63 deterministic rules, a real-browser detector, and a CDP attachment. The most capable project in this field |
| [mocasus/unprompted](https://github.com/mocasus/unprompted) | `README.md`, `unprompted.md`, `mcp/server.mjs`, `action.yml` | A "direction protocol": 67 checks across 6 contracts, a CLI, an MCP server and a GitHub Action |
| [heydamir/unslop](https://github.com/heydamir/unslop) | `README.md`, `.claude-plugin/`, `test/*.test.mjs` | A skill that finds "slop" first, then sets a direction and fixes the screen pass by pass |
| [vercel-labs/web-interface-guidelines](https://github.com/vercel-labs/web-interface-guidelines) | `README.md`, `AGENTS.md`, `command.md` | A living list of 130 guidelines in prose |
| [Leonxlnx/taste-skill](https://github.com/Leonxlnx/taste-skill) | `SKILL.md`, `scripts/gate.mjs` | An anti-slop frontend skill with a Node finish gate |
| [nutlope/hallmark](https://github.com/nutlope/hallmark) | `SKILL.md`, `references/gates.md`, `scripts/sloplint.mjs` | A design skill with a 4,426-line static linter and a theme dealer |
| [nextlevelbuilder/ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) | `cli/assets/data/*.csv`, README | A searchable catalogue of styles, products, colours, type and UX rules |

## What each does well, stated fairly

- **Impeccable** has the widest host support and the best vocabulary. `/impeccable bolder
  the pricing cards` names a move and targets it, which is a better interface than "make
  it pop". It ships a real installer (`npx impeccable install`).
- **unprompted** has the most complete packaging: CLI, MCP server, GitHub Action,
  `action.yml`, archetypes, contracts. It is the closest competitor in scope.
- **unslop** is the clearest about sequence: find the slop, then the direction, then the
  fix. Its naming is precise.
- **web-interface-guidelines** is the best rule list available, and the most thoughtful
  about delivery. It ships the same content in three synchronized formats: 130 prose
  guidelines, a 108-rule agent digest prefixed MUST/SHOULD/NEVER, and a 104-item review
  checklist with an anti-pattern block. `install.sh` writes the right format into whichever
  host it detects. There is no enforcement: correctness depends on the consuming model,
  which the repository is explicit about.
- **taste** enforces "one section per screen" and a moment budget with a real gate script.
- **hallmark** has the deepest static enforcement of any of them.
- **ui-ux-pro-max** has the largest curated catalogue, 1,102 rows across 11 domains.

## Where Ferrule is different, and whether it matters

| Capability | Ferrule | Closest competitor | Why it matters |
|---|---|---|---|
| Design contract as a versioned file | `.ferrule/intent.yaml`, validated, fingerprinted | unprompted has 6 named contracts, enforced as sections | A fingerprint is what lets evidence go **stale** instead of silently current |
| Verification honesty | 32 rules; every one decides from code | unprompted: 25 automated plus 42 evidence checks it describes in its own help text | 42 of unprompted's 67 checks ask the agent to declare a result. That is a legitimate design, but it is a different claim from "67 checks" |
| Five-status verification | PASS, FAIL, UNVERIFIED, NOT_APPLICABLE, SKIPPED | unprompted uses PASS/N/A/WAIVED/FAIL/UNVERIFIED | The most rigorous status model of the seven, and closest to Ferrule's. Both are better than pass/fail |
| Rendered verification | five viewports, keyboard walk, axe, contrast, Lighthouse | impeccable: real Chromium over CDP, five image view modes, `--cdp` into Electron/WebView2 apps | impeccable's rendered engine is **broader and deeper** than Ferrule's. Ferrule adds axe and Lighthouse, which impeccable does not have |
| Deterministic rule count | 32, every one decided by code | impeccable: 63 rules, three engines (regex, static HTML with a real cascade, browser CDP) | impeccable wins on count and on static-HTML fidelity. Ferrule wins on accessibility, which impeccable explicitly does not cover |
| Proof with staleness | `proof create`, fingerprint, `proof compare` | unprompted has an "evidence gate" | Evidence that cannot be invalidated is a screenshot with extra steps |
| Impact graph | changed file to token to page to rule to proof | none | Tells you what to re-check instead of re-checking everything |
| Catalogue search | BM25 over 1,102 rows | ui-ux-pro-max, which Ferrule's data comes from | Same data, deterministic ranking, and it is in the CLI and MCP too |
| Agent-independent | CLI runs with no agent; 14 MCP tools | most are skill-only | A CI job cannot invoke a skill |

## What Ferrule adopted from this research

Ten checks that were missing and are mechanically decidable, taken from categories in the
Vercel list that Ferrule did not cover. Each is implemented in
`ferrule/engine/rules_extra.py` and tested in `tests/test_rules_extra.py`:

| Rule | The guideline it comes from |
|---|---|
| `f16` links are links | "Use `<a>` for navigation so Cmd/Ctrl+Click works" |
| `f17` mobile field size | "`<input>` font size is 16px or more on mobile to prevent iOS zoom" |
| `f18` zoom allowed | "Never disable browser zoom" |
| `f19` page title | "Accurate page titles" |
| `f20` page language | accessibility: `<html lang>` |
| `f21` paste allowed | "Never disable paste" |
| `f22` destructive confirmation | "Confirm destructive actions" |
| `f23` icon buttons named | "Icon-only buttons are named" |
| `r21` typographic quotes | "Typographic quotes" |
| `r22` tabular numerals | "Tabular numbers for comparisons" |

### The unprompted comparison, stated precisely

unprompted advertises "67 checks" and its CLI help reads
`audit [paths...] [--strict]    Run 25 automated + 42 evidence checks across 6 contracts`.
That is an honest split, and the 25 automated checks are real regexes over source files.
Ferrule's difference is not that it has more checks: it has 32, all decided by code. It is
that every Ferrule check can prove it ran, and the ones that cannot run say `UNVERIFIED`
rather than asking a model to assert a result.

## Where Ferrule actually stands: behind

This section was rewritten after reading impeccable's source. My first draft claimed no
competitor did rendered verification. That was wrong.

**impeccable** is, on most axes, further along than Ferrule:

- **63 deterministic rules** against Ferrule's 32, including a 63-rule "AI slop"
  vocabulary with named tells (side-tab stripes, hero eyebrows, aphoristic cadence).
- **Three engines**: regex over source, a static HTML engine using html5ever, cssparser
  and selectors with a real cascade, and a browser engine over CDP. Ferrule has regex and
  a browser probe; it has no static HTML renderer with a cascade.
- **Enforcement at three levels** from one Rust core: CLI, editor hook, and an in-page
  WASM overlay in a Chrome extension. Ferrule has a CLI and MCP.
- **An executable allowlist**: `DESIGN.md` frontmatter turns an off-brand colour, font or
  radius into a finding. That is closer to "design intent as a contract" than Ferrule's
  `intent.yaml`, because it is enforced at render time.
- **Comp-fidelity scoring**: SSIM plus Lab palette distance per region against an approved
  mock. Ferrule has no visual comparison at all.
- **4,066 Rust tests and 1,565 oracle goldens** that pin every verb's output byte for byte.
  Ferrule has 225 Python tests and no output goldens.

**ui-ux-pro-max** also outdoes Ferrule on the catalogue: 288 tests, a provenance file
citing Baymard, GOV.UK and WCAG 2.2 with sha256 snapshots, a BM25 engine that abstains and
suggests near-miss terms, and a `stack/` harness that renders pages and measures them.
Ferrule's catalogue is this project's data with a smaller test suite.

### What Ferrule holds that these do not

1. **Accessibility is the gap in impeccable's own design.** It has no axe, no Lighthouse,
   and by its own documentation no alt text, ARIA validity, focus order, focus traps or
   tab order rules. Ferrule runs axe across five viewports and walks the keyboard.
2. **Evidence staleness.** impeccable persists snapshots and trend lines. Ferrule
   fingerprints the intent, so a proof reports as `STALE` when a decision changes. That is
   a correctness property, not a report feature.
3. **The five-status model is enforced, not documented.** Ferrule's rules cannot return
   PASS without running; a check that could not run is `UNVERIFIED` with a reason.
4. **Zero runtime dependencies.** impeccable ships a signed Rust binary per platform.
   Ferrule is Python standard library plus one optional Node probe.

The honest summary: **impeccable is the more mature detector; Ferrule is the stronger
verifier and the lighter install.** Both claims are testable, and the roadmap's P0 is now
about closing the detector gap rather than adding features.

## What Ferrule deliberately does not copy

- **A 67-check contract grid.** More checks is not more quality; the checks that cannot
  run are the ones that cost trust. Ferrule would rather report 26 passes and 19 honest
  unknowns than 45 passes of which 19 were guessed.
- **An npm installer.** Ferrule installs by linking a folder. A package manager adds a
  supply chain to solve a problem that `cp -R` already solves.
- **A "slop score".** A number invites optimisation against the number. Ferrule names the
  defect and the fix.
- **A theme dealer that picks the direction for you.** Ferrule's `plan` decides the *kind*
  of page, which constrains the direction but does not choose the visual language; that
  remains a judgement the agent has to make and defend in the critique.

## Honest gaps

- **Rule count and static-HTML fidelity.** 32 against 63; no in-process cascade. This is
  the largest technical gap and the first item on the roadmap's P0.
- **Host coverage.** Impeccable distributes to roughly 23 harnesses; Ferrule has 14
  verified adapters with no per-harness build step.
- **Distribution.** `npx impeccable install` is one command. Ferrule needs git, pip, or a
  clone. The `action.yml` helps CI but not local install.
- **Visual comparison.** impeccable scores a build against an approved mock with SSIM and
  Lab distance. Ferrule has none.
- **Output goldens.** impeccable pins every verb's stdout, stderr and exit code. Ferrule
  asserts behaviour but not exact output.

## How this was verified

Repositories were cloned at 2026-12-12 and read directly. Where a claim rests on a file,
the file is named in the table at the top. Star counts and download figures were not
available this pass and are therefore not asserted.
