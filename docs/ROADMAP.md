# Roadmap

What is done, what is next, and what is deliberately not planned. Ordered by user value
divided by risk, not by how impressive the feature sounds.

## Done

| Capability | State |
|---|---|
| Seven-pass skill, portable at `.agents/skills/ferrule` | Shipped |
| 14 host adapters, verified per host | Shipped |
| Installer with dry-run, registry, safe uninstall | Shipped |
| Design contract with validation, diff, fingerprint | Shipped |
| 32 verification rules across five statuses | Shipped |
| Static lint with stated limits | Shipped |
| Rendered verification: 5 viewports, keyboard walk, axe, contrast, Lighthouse | Shipped |
| Proof passports with staleness detection | Shipped |
| Impact graph | Shipped |
| Catalogue search, 1,102 rows, BM25 | Shipped |
| Page planner, six-axis critique | Shipped |
| MCP: 14 tools, stdio and HTTP | Shipped |
| CLI: 23 commands | Shipped |
| 221 tests; CI on 3.9 and 3.12 | Shipped |

## P0, correctness and trust

Nothing in this section is a feature. Each item is a way the tool could mislead, or a gap
that makes the honest comparison unfavourable.

- **Close the detector gap.** impeccable runs 63 deterministic rules across three engines,
  including a static HTML engine with a real CSS cascade. Ferrule runs 32 over regex and a
  browser. The missing capability that matters most is a static scan that understands the
  cascade, because it catches rules a browser probe cannot attribute and works in CI with
  no browser installed. Start with the named slop tells Ferrule lacks: side-tab stripes,
  hero eyebrows, aphoristic cadence, cream-palette defaults, nested cards.

- **Widen verifier coverage against real projects.** The verifier was recently fixed for
  four false positives found on Ferrule's own site. The same class of bug almost
  certainly exists in a Vue, Svelte or Angular project whose markup differs from the
  static HTML Ferrule was tested against. Run `ferrule verify` against ten public
  repositories and record every false positive before the next release.
- **Rule fixtures from other frameworks.** Today the fixtures are hand-written. Pull one
  page from a Next.js, one from Astro, one from a plain server-rendered app, and assert
  the rules behave.
- **MCP tool budget.** `ferrule_performance` now caps at 25s. Confirm every other tool
  finishes inside a host's default timeout on a large project (1,000+ files).

## P1, competitive

- **Visual regression with baseline management.** Screenshot a route at three widths,
  store a baseline, compare with a perceptual diff, and mark a proof stale when the diff
  exceeds a threshold. The hard part is not the diff; it is deciding when a change is
  intentional. A baseline should be promoted by a human command, never automatically.
- **Pull request report.** A GitHub Action that posts the proof as a comment, with only
  the failures and the stale proofs, not the full table. `action.yml` already exists in
  one competitor; Ferrule's CI runs checks but does not comment.
- **Incremental verification.** The impact graph knows which pages a changed token
  reaches. Wire `verify --changed` to only run the affected rules, and record in the proof
  which rules were skipped for that reason.
- **One-command install for every host.** `ferrule install --detect` is close. What is
  missing is publishing to each host's marketplace where one exists.

## P2, expansion

- **Native and mobile adapters.** XCUITest, Espresso, Flutter driver. This is a platform
  per adapter and a rule subset each can answer. Not before P0 is exhausted.
- **Design system diff across branches.** Compare two intents and report what changed in
  human terms: "the accent moved 12 degrees and the body size dropped 1px".
- **Richer chart verification.** The catalogue says which chart answers which question;
  nothing checks that the rendered chart matches its data type.
- **Locale and RTL testing.** Detect a `dir="rtl"` page and check mirroring, text
  expansion and font fallback.

## Not planned

- **A visual style generator.** Deciding the look is the agent's job, judged in the
  critique. A generator would produce the template look Ferrule exists to prevent.
- **A hosted service.** Ferrule is local-first. A server means accounts, storage and a
  reason to send screenshots off the machine.
- **A model provider integration.** Ferrule is infrastructure an agent drives. Calling a
  model from inside it would make the results depend on a second, hidden prompt.
- **More checks for the sake of a number.** The count is not the product. A rule that
  cannot fail, or cannot explain its fix, does not ship.

## How to judge a proposed feature

Five questions, all of which must be answerable before implementation:

1. What user problem does it solve, in one sentence?
2. What does Ferrule already do about that problem?
3. How do the competitors handle it, from their actual code?
4. What is the smallest implementation that solves it?
5. What does "done" look like as a test, not as a claim?
