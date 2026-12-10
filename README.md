# Ferrule

**Design decisions that hold under use.** One open Agent Skill that binds art direction,
composition, color, typography, interface craft, motion, and evidence into a method an
agent can run and a person can audit.

Ferrule loads automatically on interface work. No command is required. A two-line spacing
fix gets a two-minute pass; a new product shell gets the full sequence.

- **Site:** https://izynu.github.io/Ferrule
- **Format:** [Agent Skills](https://agentskills.io/specification), one `SKILL.md` plus
  eight on-demand references
- **Tools:** one standard-library Python CLI, no network, no dependencies
- **License:** MIT

## Why it exists

Most agent output fails the same way. The palette is fine, the type is fine, the spacing
is fine, and together they read as a template. The parts were chosen in isolation and
never reconciled.

Ferrule fixes that with three things: one committed visual direction, computed color and
contrast instead of guesses, and an evidence pass that labels what was actually verified.

## What is inside

| Part | Contents |
|---|---|
| `skill/ferrule/SKILL.md` | The seven-pass method, scale tiers, universal rules, banned defaults |
| `skill/ferrule/references/` | Routing, composition, color, typography, interface, liquid glass, motion, evidence, gates |
| `skill/ferrule/examples/` | A worked run and an anti-pattern catalog |
| `data/routes.json` | 31 visual directions with choose and avoid conditions |
| `data/fonts.json` | 165 font records, license and source attached |
| `data/pairings.json` | 66 curated pairings with rationale |
| `scripts/decide.py` | `palette`, `contrast`, `theme`, `route`, `fonts`, `pair`, `audit`, `contrast-file` |
| `scripts/contrast_audit.py` | Resolves text and background per element in an HTML page |
| `evals/` | Trigger queries and gate fixtures with runners |
| `scripts/audit.py` | Structural and anti-slop audit for this repository |
| `scripts/build_site.py` | Static site assembler, no runtime build |
| `site/` | The project site, eleven pages, dark by default |
| `.claude-plugin/` | Plugin and marketplace manifests for one-command install |

## Install

**As a user skill** (every project on your machine):

```bash
git clone https://github.com/izynu/ferrule.git
mkdir -p ~/.claude/skills
cp -R ferrule/skill/ferrule ~/.claude/skills/ferrule
```

**As a project skill** (shared with a repository):

```bash
mkdir -p .claude/skills
cp -R path/to/ferrule/skill/ferrule .claude/skills/ferrule
```

**As a plugin** (adds two commands, `/ferrule:audit` and `/ferrule:palette`):

```bash
/plugin marketplace add izynu/ferrule
/plugin install ferrule@ferrule
```

The skill activates from its description. The commands are optional shortcuts.

The description is tested, not assumed: `evals/run.py` scores it against 24 labelled
queries and refuses to pass under recall 0.75 or precision 0.80. The scorer is a lexical
proxy, not a model, and says so; run the real eval in a session before a release.

## The method

| Pass | Focus | Output |
|---|---|---|
| 01 | Direction | One committed visual direction, research routed |
| 02 | Composition | Hierarchy, grid, spacing scale, density |
| 03 | Color | OKLCH tokens, every pair gated on computed contrast |
| 04 | Type | Families by constraint, a scale that ships small |
| 05 | Surface | One material, full interaction state matrix |
| 06 | Motion | Only motion that passes the purpose test |
| 07 | Evidence | Verified, unverified, blocked, stated plainly |

Every rule carries an id and a tier in `references/gates.md`: `floor` (never ships with a
violation), `reflex` (ships only with a written waiver), `finish` (a note). The audit maps
mechanical checks to those ids and exits non-zero only for floor and reflex findings.

## The tools

```bash
python3 scripts/decide.py palette --seed "#C4707F"
python3 scripts/decide.py contrast --pairs "#E8E6E1,#0A0B0F"
python3 scripts/decide.py theme --seed "#C4707F" --mode both
python3 scripts/decide.py route --brief "premium finance dashboard" --top 3
python3 scripts/decide.py fonts --project dashboard --script latin --tone neutral
python3 scripts/decide.py pair --heading newsreader
python3 scripts/decide.py audit site
python3 scripts/decide.py contrast-file page.html
python3 evals/run.py            # trigger recall and precision
python3 evals/scores.py         # gate fixtures
```

Deterministic and offline. The same input produces the same output, so a design note can
be reproduced by a reviewer.

## Develop the site

```bash
python3 scripts/build_site.py     # assemble site/_pages into site/
python3 scripts/make_icons.py     # regenerate PNG icons and the OG card
python3 scripts/audit.py          # structural and anti-slop audit
python3 scripts/check_contrast.py  # rendered token pairs
python3 -m http.server -d site 8000
```

## What it refuses

Purple gradients as a design decision. Pill buttons by default. Emoji icons. Fake reviews,
counters, or "trusted by" rows. Vague hero copy. Scroll hijacking and custom cursors.
AI stock imagery presented as product screenshots. Placeholder body copy in a deliverable.
Em dashes in interface copy.

The audit tool flags the mechanical ones; the rest are review rules in the skill.

## Credits and provenance

Font records and curated pairings are derived from [Fontlore](https://github.com/izynu/fontlore)
(MIT), which sources each record from its foundry or catalog page. The style taxonomy and
combination rules build on [Ochrelle](https://github.com/izynu/ochrelle) (MIT). The
verification method builds on [Weftline](https://github.com/izynu/Weftline) (MIT), the
color gates on [Chromary](https://github.com/izynu/chromary) (MIT), and the evidence
ledger on [Arguo](https://github.com/izynu/arguo) (Apache-2.0). Verify font licenses at the
source URL before shipping any typeface.

## License

MIT. See [LICENSE](LICENSE).
