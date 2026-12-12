# Competitive analysis

What the other design skills actually do, read from their repositories on 2026-12-12, and
where Ferrule is genuinely different. Every claim here cites a file that was opened. No
star counts are quoted because the GitHub API was rate-limited during this pass and a
number that could not be checked twice is not evidence.

## What was read

| Project | Files opened | What it is |
|---|---|---|
| [pbakaus/impeccable](https://github.com/pbakaus/impeccable) | `README.md`, `PRODUCT.md`, `skills-lock.json` | An npm installer that adds design skills to many hosts, with `critique` and `audit` commands |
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
| Rendered verification | five viewports, keyboard walk, axe, contrast, Lighthouse | none of the seven does rendered measurement | Source lint cannot see overflow, focus order, or the colour a user actually sees |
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

- **Host coverage.** Impeccable lists more hosts than Ferrule's 14 adapters. Ferrule's
  adapter list is verified per host; Impeccable's installer does the same job with more
  reach and a real distribution channel.
- **Distribution.** `npx impeccable install` is easier than cloning a repository. Ferrule
  has a wheel and a marketplace manifest but no single-command install for every host.
- **Visual regression.** Neither Ferrule nor most competitors ship baseline screenshot
  comparison. This is on the roadmap.

## How this was verified

Repositories were cloned at 2026-12-12 and read directly. Where a claim rests on a file,
the file is named in the table at the top. Star counts and download figures were not
available this pass and are therefore not asserted.
