# Universal agent compatibility

How Ferrule reaches each agent host, what was verified, and what each level means.

This matrix is generated from `ferrule/adapters/registry.py`, the same source the
installer reads, so the documentation and the behaviour cannot drift.

**Verified:** 2026-12-10, by reading each host's current official documentation.

## What the levels mean

| Level | Meaning |
|---|---|
| **FULL** | The host reads a `SKILL.md` directory and decides activation from its description. |
| **PARTIAL** | Skills are read, with a documented limitation that changes how you install or use them. |
| **ADAPTER** | The host reads instruction files but has no skill discovery. Ferrule writes an adapter file that points at the skill. |
| **MCP** | The host can reach Ferrule's tools over MCP, but not the skill instructions. |
| **MANUAL** | No supported automatic integration. You pass Ferrule's guidance by hand. |

**Automatic activation is model-driven on every host.** No host guarantees that a
given prompt will invoke a skill. A `FULL` rating means the mechanism exists and the
description is the trigger; it does not mean activation was observed.

## Matrix

| Host | Level | Workspace path | Global path | Adapter file | Verified |
|---|---|---|---|---|---|
| Claude Code | FULL | `.claude/skills` | `.claude/skills` | `CLAUDE.md`<br>`.claude/CLAUDE.md` | 2026-12-10 |
| Cline | FULL | `.cline/skills` | none | `.clinerules/ferrule.md` | 2026-12-10 |
| OpenAI Codex CLI | FULL | `.agents/skills` | `.agents/skills` | `AGENTS.md`<br>`.codex/AGENTS.md` | 2026-12-10 |
| Gemini CLI | FULL | `.agents/skills` | `.agents/skills` | `GEMINI.md`<br>`.gemini/GEMINI.md` | 2026-12-10 |
| Goose | FULL | `.agents/skills` | `.agents/skills` | `.goosehints` | 2026-12-10 |
| OpenCode | FULL | `.opencode/skills` | `.config/opencode/skills` | `AGENTS.md` | 2026-12-10 |
| Roo Code | FULL | `.roo/skills` | none | `.roo/rules/ferrule.md` | 2026-12-10 |
| Windsurf | FULL | `.agents/skills` | none | `.windsurf/rules/ferrule.md`<br>`.windsurf/global_rules.md` | 2026-12-10 |
| Zed | FULL | `.agents/skills` | `.agents/skills` | `AGENTS.md` | 2026-12-10 |
| Aider | MANUAL | none | none | none | 2026-12-10 |
| GitHub Copilot | ADAPTER | none | none | `.github/copilot-instructions.md` | 2026-12-10 |
| Cursor | ADAPTER | none | none | `.cursor/rules/ferrule.mdc`<br>`AGENTS.md` | 2026-12-10 |
| Generic agent | MANUAL | none | none | none | 2026-12-10 |
| Any MCP host | MCP | none | none | none | 2026-12-10 |

## Per-host notes

### Aider (`aider`)

**Level:** MANUAL  
**Source:** https://aider.chat/docs/usage/conventions.html  
**Verified:** 2026-12-10

Aider has no .aider/skills, no SKILL.md convention, no AGENTS.md support. Pass CONVENTIONS.md with --read if you want the guidance in context.

### Claude Code (`claude`)

**Level:** FULL  
**Source:** https://code.claude.com/docs/en/skills  
**Verified:** 2026-12-10

Skill discovery:

- `.claude/skills` (global)
- `.claude/skills` (workspace)

Instruction files:

- `CLAUDE.md`
- `.claude/CLAUDE.md`

Plugin install is the smoother path for this host; the plugin manifest in .claude-plugin/ already exists.

### Cline (`cline`)

**Level:** FULL  
**Source:** https://docs.cline.bot/features/cline-rules  
**Verified:** 2026-12-10

Skill discovery:

- `.cline/skills` (workspace)

Instruction files:

- `.clinerules/ferrule.md`

.clinerules is a directory, not a single file. Conditional rules use a YAML frontmatter key and are always loaded, unlike skills.

### OpenAI Codex CLI (`codex`)

**Level:** FULL  
**Source:** https://developers.openai.com/codex/  
**Verified:** 2026-12-10

Skill discovery:

- `.agents/skills` (global)
- `.agents/skills` (workspace)

Instruction files:

- `AGENTS.md`
- `.codex/AGENTS.md`

AGENTS.md is instructions, not a skill. Skill discovery is automatic; a restart may be needed after adding a folder.

### GitHub Copilot (`copilot`)

**Level:** ADAPTER  
**Source:** https://docs.github.com/en/copilot/how-tos/configure-custom-instructions  
**Verified:** 2026-12-10

Instruction files:

- `.github/copilot-instructions.md`

The nearest AGENTS.md wins; path-scoped files use an applyTo frontmatter key. No SKILL.md discovery, so Ferrule's tools are reached through MCP or the CLI.

### Cursor (`cursor`)

**Level:** ADAPTER  
**Source:** https://docs.cursor.com/context/rules  
**Verified:** 2026-12-10

Instruction files:

- `.cursor/rules/ferrule.mdc`
- `AGENTS.md`

Rules must be .mdc with frontmatter; a plain .md in .cursor/rules is ignored. This is instruction injection, not native SKILL.md discovery.

### Gemini CLI (`gemini`)

**Level:** FULL  
**Source:** https://github.com/google-gemini/gemini-cli  
**Verified:** 2026-12-10

Skill discovery:

- `.agents/skills` (global)
- `.agents/skills` (workspace)

Instruction files:

- `GEMINI.md`
- `.gemini/GEMINI.md`

Extensions can bundle skills under a skills/ folder; not generated here because an extension needs its own manifest and install step.

### Generic agent (`generic`)

**Level:** MANUAL  
**Source:** https://agentskills.io/specification  
**Verified:** 2026-12-10

No automatic discovery is possible without host support.

### Goose (`goose`)

**Level:** FULL  
**Source:** https://goose-docs.ai/  
**Verified:** 2026-12-10

Skill discovery:

- `.agents/skills` (global)
- `.agents/skills` (workspace)

Instruction files:

- `.goosehints`

The older block.github.io docs URL is dead; hints need the Developer extension. Skill discovery itself follows the shared convention.

### Any MCP host (`mcp`)

**Level:** MCP  
**Source:** https://modelcontextprotocol.io/specification/  
**Verified:** 2026-12-10

MCP exposes tools, not the skill instructions. Pair it with the host's instructions file.

### OpenCode (`opencode`)

**Level:** FULL  
**Source:** https://github.com/sst/opencode  
**Verified:** 2026-12-10

Skill discovery:

- `.config/opencode/skills` (global)
- `.opencode/skills` (workspace)

Instruction files:

- `AGENTS.md`

Project skills live under .opencode/skills, not .agents/skills, so the installer links them separately.

### Roo Code (`roo`)

**Level:** FULL  
**Source:** https://docs.roocode.com/features/custom-modes  
**Verified:** 2026-12-10

Skill discovery:

- `.roo/skills` (workspace)

Instruction files:

- `.roo/rules/ferrule.md`

Rule files have no frontmatter or glob scoping; they are loaded wholesale and ordered by path.

### Windsurf (`windsurf`)

**Level:** FULL  
**Source:** https://docs.devin.ai/  
**Verified:** 2026-12-10

Skill discovery:

- `.agents/skills` (workspace)

Instruction files:

- `.windsurf/rules/ferrule.md`
- `.windsurf/global_rules.md`

docs.windsurf.com now redirects to docs.devin.ai. Rules are scoped by directory and trigger mode, not globs.

### Zed (`zed`)

**Level:** FULL  
**Source:** https://zed.dev/docs/ai/rules  
**Verified:** 2026-12-10

Skill discovery:

- `.agents/skills` (global)
- `.agents/skills` (workspace)

Instruction files:

- `AGENTS.md`

Skills load only from trusted worktrees. The legacy .rules file has no frontmatter; Zed's docs say skills and instructions replaced it.

## Installing

```bash

ferrule adapters detect              # what is on this machine

ferrule install --detect --dry-run   # show the plan, write nothing

ferrule install --detect             # link the skill into detected hosts

ferrule adapters instructions --target cursor --write   # adapter file

ferrule status                       # what is installed, and how

```

Hosts that share `.agents/skills` (Codex, Gemini, Goose, Windsurf, Zed) are
installed once; the installer detects the shared path and says so.

## How this was verified

Each host's current documentation was fetched and read on 2026-12-10. Every entry
records the URL it came from. Where a documentation site served only a JavaScript
shell with no readable article (Cursor), the limitation is stated rather than guessed.

This pass verified documentation and file placement. It did **not** run each host
against a live model to observe activation. That remains unverified and is reported
as such.

## Migration from earlier versions

Ferrule 1.0 shipped only a `skill/ferrule` folder. Version 1.1 adds the canonical
`.agents/skills/ferrule` copy and the installer. Existing installs keep working;
`ferrule install --detect` adds links alongside them.
