# Architecture

How Ferrule is put together, what each layer is allowed to know, and why the boundaries
sit where they do.

## The four layers

```
skill/ferrule/SKILL.md        the method an agent reads (prose, progressive)
        |
        v
ferrule/engine/               deterministic analysis, no network, no vendor SDK
        |
        v
ferrule/adapters/             host detection, install, instruction files
ferrule/integrations/         MCP server, browser probe
        |
        v
ferrule/cli.py                one command surface over all of it
```

The dependency arrow only points down. The engine never imports the CLI, the adapters or
the MCP server. That is what makes the same code usable from a terminal, an MCP host and a
Python session without a second implementation.

## Engine modules

| Module | Owns | Depends on |
|---|---|---|
| `contrast.py` | OKLab, OKLCH, WCAG 2.2 ratio, APCA Lc, ramps, gamut clamping | nothing |
| `intent.py` | the `.ferrule/intent.yaml` contract: parse, validate, diff, fingerprint | `yamlish` |
| `discovery.py` | reading an existing project: framework, tokens, colours, type, breakpoints | nothing |
| `rules.py` | verification rules keyed to gate ids; PASS/FAIL/UNVERIFIED | `contrast` |
| `lint.py` | static checks over CSS and markup, with stated limits | nothing |
| `browser.py` | rendered verification: overflow, focus, axe, contrast, Lighthouse | subprocess |
| `proof.py` | the evidence package and its status arithmetic | nothing |
| `impact.py` | the graph from decision to token to page to rule to proof | `rules` |
| `planner.py` | brief to page kind, screen order, visual budget | nothing |
| `lookup.py` | BM25 search over the catalogue | `data/*.csv` |
| `critique.py` | six-axis pre-build scoring and its log | nothing |
| `route.py` | ranking visual directions for a brief | `data/routes.json` |
| `yamlish.py` | strict YAML subset, so PyYAML is optional | nothing |

Two modules deliberately know nothing: `contrast` and `yamlish` are pure functions over
values. Everything testable about colour and configuration can be checked without touching
a filesystem, which is why their tests are the strictest.

## Verification model

A rule returns one of five statuses and nothing else:

| Status | Meaning | Can it ship? |
|---|---|---|
| `PASS` | ran, evidence satisfies the rule | yes |
| `FAIL` | ran, found a defect, measured value attached | no if floor |
| `UNVERIFIED` | could not run here, with the reason | yes, if the report says so |
| `NOT_APPLICABLE` | does not apply to this surface, with the reason | yes |
| `SKIPPED` | deliberately not run by configuration | yes, if stated |

The critical property: **a rule that did not run is never reported as PASS**. `f09`
(horizontal scroll) without a browser is `UNVERIFIED`, not `PASS`. This was tested: the
proof of Ferrule's own site reports 16 passes and 19 unverified, not 35 passes.

Rules are cheap and pure. They take a `Context` (pages, stylesheets, intent, discovery,
optional rendered data) and return results. A rule that throws is caught and becomes
`UNVERIFIED` with the exception name, so one broken rule cannot take the run down.

## Rendered evidence

`browser.py` has three backends, tried in order:

1. **this interpreter's Playwright** when it genuinely launches a browser
2. **another interpreter** whose Playwright works (`FERRULE_PYTHON`, `~/.ferrule/venv`)
3. **the bundled Node probe** (`integrations/playwright/probe.js`)

Availability is a real launch attempt, not an import check, because a distro package can
import while shipping no driver. Whichever backend produced the numbers is printed with
them. All three measure the same things: five viewports, a real keyboard walk, contrast
against the backdrop each element sits on, axe violations, console errors.

The keyboard walk exists because `:focus-visible` never matches programmatic `.focus()`.
Measuring focus that way reports every link as missing its ring.

## The design contract

`.ferrule/intent.yaml` is the only place a project's decisions live. It has a version, and
a fingerprint derived from its canonical JSON. A proof records that fingerprint; if the
intent changes, the proof reports as stale rather than looking current.

Validation is in pure Python with specific messages, and every error names a path
(`identity.direction`, `exceptions[0].reason`).

## Where the CLI and MCP meet

`cli.py` and `integrations/mcp/server.py` are both thin. Neither contains analysis. The
MCP server exposes 14 tools; each one calls the same function the CLI calls. Parity is a
test, not a claim: `tests/test_integrations.py` asserts every documented tool exists.

MCP tools are read-only except `ferrule_create_proof`, which refuses unless the caller
passes `confirm: true`.

## What is deliberately not here

- **No network.** Nothing phones home. Browser verification loads `127.0.0.1` only.
- **No model provider.** Ferrule does not call an LLM; it is infrastructure an LLM drives.
- **No plugin execution.** Adapters are declarative. A repository cannot execute code by
  looking like a Ferrule plugin.
- **No second source of truth.** The catalogue is one set of CSVs read by one index; the
  gate list is one markdown file the linter and the audit both cite.

## Limits of the current design

- Rules read text with regexes. They do not build a DOM, resolve the cascade or evaluate
  media queries. `lint.py` states this in its own output; `rules.py` strips `<script>`
  bodies because markup inside a template string is not markup.
- Native and mobile verification does not exist. There is a platform field in the intent
  and no adapter behind it.
- The impact graph is static: it reads files, it does not watch them.
