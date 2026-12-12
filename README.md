<div align="center">

<img src="https://raw.githubusercontent.com/izynu/Ferrule/main/.github/assets/header.svg" alt="Ferrule. One agent skill, seven passes." width="100%"/>

<br/>

**Design decisions that hold under use.**
Seven passes, deterministic tools, evidence for every claim.

<br/>

[![License: MIT](https://img.shields.io/badge/license-MIT-c6a15b?style=flat-square&labelColor=08090d)](LICENSE)
[![Version](https://img.shields.io/badge/version-1.0.0-e9e7e2?style=flat-square&labelColor=08090d)](CHANGELOG.md)
[![Checks](https://img.shields.io/badge/repo_checks-34_passing-c4707f?style=flat-square&labelColor=08090d)](scripts/audit.py)
[![Trigger eval](https://img.shields.io/badge/trigger_recall-0.92-8fa9c9?style=flat-square&labelColor=08090d)](evals/trigger.json)
[![Format](https://img.shields.io/badge/format-Agent_Skills-a99bc4?style=flat-square&labelColor=08090d)](https://agentskills.io/specification)
[![Site](https://img.shields.io/badge/site-live-c6a15b?style=flat-square&labelColor=08090d)](https://izynu.github.io/Ferrule/)

[Site](https://izynu.github.io/Ferrule/) ·
[Install](#install) ·
[Method](#the-seven-passes) ·
[Tools](#the-tools) ·
[Rules](#what-it-refuses) ·
[Privacy](https://izynu.github.io/Ferrule/privacy.html)

</div>

---


## Why

Ask an agent to "make it look good" and you get the same page back: Inter, a soft
gradient, a 12px radius, a shadow between Tailwind's `md` and `lg`. It is technically
correct and aesthetically generic, because three things are missing.

<table>
<tr>
<td width="33%" valign="top">

**A single direction**

Glass here, brutalist borders there, a gradient because a section looked empty. The
surface has no owner, so every element negotiates for prominence.

</td>
<td width="33%" valign="top">

**Computed colour**

Muted grey on a dark card reads as "premium" until it measures 2.9:1. Contrast is a gate,
not a preference, and a ratio that was eyeballed is a guess.

</td>
<td width="33%" valign="top">

**Labelled claims**

Invented metrics, an unverified font licence, a "trusted by" row assembled from logos.
The report is polished and none of it can be audited.

</td>
</tr>
</table>

Ferrule is the method between the request and the pixels: what the direction is, what the
tokens compute to, which states exist, what motion is allowed, and what was actually
verified.

---

## What it is

One **Agent Skill**: a folder an agent reads. It loads on interface work without being
called by name, and a two-line spacing fix gets a two-minute pass rather than a design
document.

<table>
<tr>
<td width="50%" valign="top">

**A skill, not a plugin.** A plugin packages several skills, agents and hooks. Ferrule is
one method, so it ships as one skill. The plugin manifest exists only to add two optional
commands.

**Deterministic where it matters.** Ramps, contrast, tokens, shortlists and routing scores
come from a standard-library Python CLI, not from prose. Same input, same output.

</td>
<td width="50%" valign="top">

**Progressive references.** A short `SKILL.md`; 9 references that load only when a pass
needs them.

**Verification, not assertion.** Every rule has an id and a severity. The audit exits
non-zero only for floor and reflex violations, so polish never blocks a ship.

</td>
</tr>
</table>

---

## The seven passes

<table>
<tr>
<td align="center" width="14%"><sub><b>01</b></sub><br/><b>Direction</b><br/><sub>one committed<br/>visual language</sub></td>
<td align="center" width="14%"><sub><b>02</b></sub><br/><b>Composition</b><br/><sub>hierarchy, grid,<br/>scale, density</sub></td>
<td align="center" width="14%"><sub><b>03</b></sub><br/><b>Colour</b><br/><sub>OKLCH tokens,<br/>gated contrast</sub></td>
<td align="center" width="14%"><sub><b>04</b></sub><br/><b>Type</b><br/><sub>constrained shortlist,<br/>no layout shift</sub></td>
<td align="center" width="14%"><sub><b>05</b></sub><br/><b>Surface</b><br/><sub>one material,<br/>full state matrix</sub></td>
<td align="center" width="14%"><sub><b>06</b></sub><br/><b>Motion</b><br/><sub>purpose test,<br/>reduced-motion path</sub></td>
<td align="center" width="14%"><sub><b>07</b></sub><br/><b>Proof</b><br/><sub>verified, unverified,<br/>blocked</sub></td>
</tr>
</table>

Depth scales with the task; the order does not, because each pass closes a mistake the next
one cannot repair. Five tiers: **patch**, **component**, **page**, **system**, **research**.

---

## Install

<table>
<tr>
<td width="33%" valign="top">

**User level**

Every project on this machine.

```bash
git clone https://github.com/izynu/Ferrule.git
mkdir -p ~/.claude/skills
cp -R Ferrule/skill/ferrule ~/.claude/skills/ferrule
```

</td>
<td width="33%" valign="top">

**Project level**

Shared with a repository.

```bash
mkdir -p .claude/skills
cp -R path/to/Ferrule/skill/ferrule \
     .claude/skills/ferrule
```

</td>
<td width="33%" valign="top">

**Plugin**

Adds two commands: `audit` and `palette`.

```text
/plugin marketplace add izynu/Ferrule
/plugin install ferrule@ferrule
```

</td>
</tr>
</table>

Requirements: an agent that can read repository files. Python 3.11 or newer is optional,
for the tools. No network, no third-party packages.

---

## The tools

```bash
python3 scripts/decide.py palette      --seed "#C4707F"     # 11-step OKLCH ramp + gates
python3 scripts/decide.py contrast     --pairs "#E9E7E2,#08090D"
python3 scripts/decide.py theme        --seed "#C4707F" --mode both
python3 scripts/decide.py route        --brief "premium finance dashboard" --top 3
python3 scripts/decide.py fonts        --project dashboard --script latin --tone neutral
python3 scripts/decide.py pair         --heading newsreader
python3 scripts/decide.py audit        site                  # gate ids + severity tiers
python3 scripts/decide.py contrast-file page.html            # per-element contrast
```

<table>
<tr>
<td width="50%" valign="top">

**Colour math is implemented, not quoted.** OKLab round-trips exactly, WCAG 2.2 relative
luminance matches the published 21:1 for black on white, and APCA returns 111.3. Each is
asserted in the audit.

**Chroma is hue-aware.** A flat 0.06 to 0.16 band is not displayable at every hue: gold
tops out near 0.113, teal near 0.094. The engine clamps against the sRGB boundary and says
where it capped.

</td>
<td width="50%" valign="top">

**Contrast resolves per element.** `contrast-file` walks the DOM for inline styles, class
selectors, CSS variables and simple inheritance, composites translucent layers, and
reports every pair with its ratio. It lists what it skipped rather than implying full
coverage.

**Tiered findings.** `floor` never ships with a violation, `reflex` ships only with a
written waiver, `finish` is a note. Eighteen floor, twenty-five reflex and ten finish rules.

</td>
</tr>
</table>

---

## What it refuses

<table>
<tr>
<td width="50%" valign="top">

- Purple or violet gradients standing in for a decision
- Pill-shaped buttons as the default geometry
- Emoji used as interface icons
- Fake reviews, counters, or "trusted by" rows
- Vague hero copy that never says what the product does

</td>
<td width="50%" valign="top">

- Scroll hijacking, parallax on text, custom cursors
- Entrance animations that delay reading
- AI stock imagery presented as product screenshots
- Placeholder copy in a deliverable
- Em dashes in interface copy

</td>
</tr>
</table>

The audit flags the mechanical ones. The rest are review rules, and the skill says which is
which rather than implying a clean run means a good page.

---

## Proving it works

Everything below was run on this checkout before it was written down. The numbers are
output, not targets.

<table>
<tr>
<td width="50%" valign="top">

**Tests** · `tests/`

**89 tests** across four files: the colour math against published reference values,
intent parsing and validation, the rule engine, the rules that consume browser evidence,
the impact graph, the MCP server, the installer, and the CLI's exit codes.

**Trigger evals** · `evals/run.py`

24 prompts: 12 that should load the skill, 12 near-miss negatives such as renaming a CSS
class or fixing a TypeScript error. Recall **0.92**, precision **1.00**, zero false fires.
CI fails below 0.75 / 0.80.

The runner is a lexical proxy, not a model, and says so in its own header. Real activation
is decided by the model; run the full eval in a session before a release.

</td>
<td width="50%" valign="top">

**Gate fixtures** · `evals/scores.py`

One page full of defects the gates must flag, one clean page where the gates must stay
silent. The defective fixture raises `f01`, `f11`, `f12` and `r01`; the clean one raises
nothing. A false positive on good work is a failure, not caution.

**Repository checks** · `scripts/audit.py`

**37 checks passed, 0 warnings**: frontmatter against the Agent Skills spec, data
integrity, the HTML contract, banned content, icon dimensions, the plugin manifest, eval
shape, package modules, and the colour math above.

</td>
</tr>
</table>

```bash
python3 -m pytest tests/ -q        # 89 passed
python3 scripts/audit.py           # 37 checks passed, 0 warnings
python3 scripts/decide.py audit .  # no mechanical anti-slop violations
python3 evals/run.py               # recall 0.92, precision 1.00
python3 evals/scores.py            # fixture gates behave as specified
python3 scripts/build_site.py      # built 12 pages
```

The same run is in `.github/workflows/check.yml`, on every push and pull request, on
Python 3.12. The job installs the package in editable mode and then runs each command
above from the repository root. A second job exercises the package itself: it drives the
MCP server over stdio in both protocol modes, asserts the tool list has 11 entries, and
asserts the HTTP transport answers 401 without a bearer token and 200 with one. A further
step in the first job asserts the CLI's exit codes: the clean fixture 0, the defective
fixture 1, a 4.48:1 pair 1.

## The CLI

Installed as `ferrule`, or run as `python3 -m ferrule.cli`.

```bash
ferrule doctor                     # environment check
ferrule adapters detect            # which agent hosts are on this machine
ferrule install --detect           # link the skill into them
ferrule init                       # write .ferrule/intent.yaml
ferrule design discover            # framework, tokens, colours, type, breakpoints
ferrule verify                     # run the rules over the project
ferrule browser --perf             # five viewports, keyboard walk, axe, Lighthouse
ferrule browser --provision        # build a working Playwright venv if the system one is broken
ferrule proof create               # write a proof passport
ferrule report --out report.md     # the same, as a pull request comment
ferrule impact --changed src/a.css # what the change affects
ferrule plan --brief "a cafe in Lisbon"   # kind, leads, visual budget, screen order
ferrule lookup --domain style --query "fintech dashboard"
ferrule critique --scores 4,5,3,2,4,3 --note "..."
ferrule lint --path .              # static checks the design rules imply
ferrule mcp serve                  # MCP over stdio
ferrule mcp http --token "$T"      # MCP over HTTP, loopback by default
ferrule perf                       # Lighthouse and Core Web Vitals
```

Every command takes `--json` and uses the same exit codes: 0 success, 1 findings,
2 usage, 3 operational failure.

## The intent contract

`.ferrule/intent.yaml` records the decisions a project has made, and every rule resolves
against it:

```yaml
version: 1
project: {name: acme, platform: web}
identity: {direction: editorial, density: balanced}
typography: {max_font_families: 2}
accessibility: {target: WCAG-2.2-AA, keyboard_navigation: required}
verification: {fail_on: [floor]}
```

`ferrule intent validate` rejects unknown directions and short waiver reasons before they
reach a build.

## CI

```yaml
- uses: izynu/Ferrule@main
  with:
    path: .
    comment: true
```

The action verifies the project, writes the report to the job summary, and updates a
single pull request comment in place rather than adding one on every push. It fails the
job only when a rule fails, never when a check was simply unable to run.

`ferrule report` produces the same Markdown on its own, for any CI that can run a command.

## MCP

`ferrule mcp serve` exposes fourteen tools over stdio, including planning, catalogue
search, static lint, per-element browser verification and proof creation. It speaks both the stateless `2026-07-28` revision and the older
`initialize` handshake. See [docs/MCP.md](docs/MCP.md).

## Agent compatibility

Nine hosts read the portable skill at `.agents/skills/ferrule` natively; two need an
adapter file; Aider has no integration. The full matrix, with the source URL and
limitation for each, is in
[docs/UNIVERSAL_AGENT_COMPATIBILITY.md](docs/UNIVERSAL_AGENT_COMPATIBILITY.md).

## Planning before pixels

Two commands answer the question that comes before styling.

`ferrule plan` reads a brief and decides what kind of page it is: a place, a product, a
service, software, hardware, a game or editorial. Each kind leads with something
different, allows a different visual budget, and needs a different screen order. A cafe
gets photographs and a visit block on screen two; a developer tool gets its own interface
doing something. A plan that ignores the kind produces the generic landing page.

`ferrule critique` scores a plan on six axes from 1 to 5 before any CSS exists:
philosophy, hierarchy, execution, specificity, restraint and variety. Anything under 3 is
a revision, not a note. It keeps a log, so a build that repeats the last one on more than
three structural axes is flagged rather than quietly shipped.

## The catalogue

`ferrule lookup` searches a curated catalogue instead of rereading prose: 89 visual
styles, 194 product archetypes, 194 colour systems, 74 type pairings, 141 UX guidelines,
25 chart choices, 20 motion recipes, plus icons, landing sections and app components.
Ranking is BM25 over the row's own columns, with a bonus when the query matches a row's
name, so "fintech dashboard" reaches Financial Dashboard rather than a DeFi style that
merely mentions finance.

## Static lint

`ferrule lint` finds the defects a linter can: a literal colour outside the token block,
`transition: all`, an animation with no reduced-motion path, `overflow-x: hidden` on the
body, a `1fr` track without `minmax(0, ...)`, `:focus` without `:focus-visible`, an emoji
used as an icon. It is regex-based and says so; the rules it cannot see are listed in its
own output rather than implied to have passed.

Run against this repository's own site, it found two real failures: `overflow-x: hidden`
on `body` and a skip link animated with `top`. Both are fixed.

## Verification

`ferrule browser` drives Chromium at five viewports and reports five things a source scan
cannot: horizontal overflow, the result of a real keyboard walk, axe-core violations, the
contrast of text against the backdrop it actually sits on, and console errors. Only rules
that could run are ever reported as passing; everything else is `UNVERIFIED` with the
reason.

On this repository's own site: 164 keyboard stops with no missing indicator, 104 rendered
text pairs above threshold, zero axe violations across twelve pages, Lighthouse 100 for
accessibility, best practices and SEO.

`ferrule perf` runs Lighthouse and reports Core Web Vitals plus the largest opportunities.
Scores vary with host load and are reported as samples, not grades.

## Limitations

Native and mobile verification, and certification-level accessibility claims, are out of
scope. [docs/LIMITATIONS.md](docs/LIMITATIONS.md) states each gap, what exists instead, and
what closing it would take.

## Security

No network at runtime, no telemetry, no secrets read, and an installer that refuses to
overwrite anything it did not create. MCP over stdio opens no socket; MCP over HTTP refuses
a non-loopback bind without `--allow-remote` and a bearer token. See
[docs/SECURITY.md](docs/SECURITY.md).

---

## Repository

```text
Ferrule/
├── .agents/skills/ferrule/      the portable skill (canonical)
├── ferrule/                     the Python package
│   ├── cli.py                   ferrule command
│   ├── engine/                  contrast, intent, discovery, rules,
│   │                            browser, route, proof, impact
│   ├── adapters/                host registry and installer
│   ├── integrations/mcp/        MCP server, stdio and HTTP
│   ├── schemas/                 intent.schema.json
│   ├── data/                    routes.json shipped inside the wheel
│   └── yamlish.py               YAML subset used when PyYAML is absent
├── integrations/playwright/     browser probe, axe, Lighthouse
├── skill/ferrule/
│   ├── SKILL.md                 seven passes, scale tiers, gotchas
│   ├── references/              routing, composition, colour, type,
│   │                            interface, liquid glass, motion,
│   │                            evidence, gates
│   └── examples/                a worked run and an anti-pattern catalogue
├── scripts/
│   ├── decide.py                eight commands, standard library only
│   ├── contrast_audit.py        per-element contrast resolution
│   ├── audit.py                 37 repository checks
│   └── build_site.py            static site assembler
├── tests/                       89 tests, standard library plus pytest
├── data/
│   ├── routes.json              31 visual directions
│   ├── fonts.json               165 font records with source and licence
│   └── pairings.json            66 curated pairings
├── evals/                       trigger queries and gate fixtures
├── site/                        twelve static pages
├── .github/workflows/
│   ├── check.yml                tests, audits, evals, CLI, MCP protocol
│   ├── release.yml              builds a wheel on a tag, publishes nothing
│   └── pages.yml                deploys the site
└── .claude-plugin/              plugin and marketplace manifests
```

---

## Development

Python 3.12 is what CI runs; the package itself declares 3.9 or newer. From the
repository root:

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"            # pytest, PyYAML, Playwright
pytest tests/ -q                   # 89 passed
python scripts/audit.py            # 37 checks passed, 0 warnings
python scripts/decide.py audit .   # no mechanical anti-slop violations
python evals/run.py                # trigger eval
python evals/scores.py             # gate fixtures
```

PyYAML is optional but recommended: the built-in `ferrule/yamlish.py` parser rejects
flow collections, so the starter intent file written by `ferrule init` validates only
when PyYAML is importable.

A tag push matching `v*` runs `.github/workflows/release.yml`, which builds a wheel with
`python -m build --wheel` and uploads it as the `ferrule-wheel` artifact. It does not
publish to any index. The console script is `ferrule`, or `python -m ferrule.cli` from a
checkout; `docs/CLI_REFERENCE.md` documents every command, flag and exit code.

---

## Credits

Built and maintained by [Zynu](https://github.com/izynu) and
[Shraddha](https://github.com/xhraddha).

Font records and pairings derive from [Fontlore](https://github.com/izynu/fontlore) (MIT),
which sources each record from its foundry or catalogue page. The style taxonomy builds on
[Ochrelle](https://github.com/izynu/ochrelle) (MIT), the verification method on
[Weftline](https://github.com/izynu/Weftline) (MIT), the colour gates on
[Chromary](https://github.com/izynu/chromary) (MIT), and the evidence ledger on
[Arguo](https://github.com/izynu/arguo) (Apache-2.0).

Verify a font licence at its source URL before shipping the typeface. Ferrule ships no font
files and grants no font licence.

---

<div align="center">

<sub><a href="https://github.com/izynu/Ferrule/blob/main/LICENSE">MIT</a> ·
<a href="https://izynu.github.io/Ferrule/privacy.html">Privacy</a> ·
<a href="https://izynu.github.io/Ferrule/terms.html">Terms</a> ·
<a href="https://github.com/izynu/Ferrule/issues">Issues</a></sub>

</div>
