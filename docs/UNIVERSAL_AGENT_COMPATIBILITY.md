# Universal Agent Compatibility

Ferrule is one Agent Skill. This file records, host by host, where each coding agent
looks for a skill, which instruction file it reads, and what it does not do. Every row
is generated from `ferrule/adapters/registry.py`, which is the single source of truth.
Nothing here is inferred from memory, and no level is upgraded above what the registry
declares.

The matrix covers 14 adapters. Nine claim FULL, two claim ADAPTER, one claims MCP, and
two claim MANUAL. No adapter currently claims PARTIAL.

## What FULL means here

FULL means the host reads a `SKILL.md` from a skills directory on its own. The host
parses the frontmatter, exposes the `name` and `description` to its model, and the model
decides whether to load the body. That is the whole promise.

It is model-driven on every host in this table. The registry records where a host looks;
it does not, and cannot, record that the host will invoke Ferrule for any particular
prompt. No host in this list guarantees invocation. A skill that is correctly installed
and discovered may still sit unused if the model judges the task to be unrelated, and two
models can disagree on the same prompt. FULL is about the discovery mechanism, not about
behaviour you can rely on prompt by prompt.

The honest phrasing is: "this host reads skills from this path, and decides activation
from the description." Anything stronger would be a claim the verification pass below
cannot support.

## Support levels

These definitions are copied from `ferrule/adapters/__init__.py`, where they are used
verbatim in the matrix.

| Level | Meaning |
|---|---|
| FULL | native skill discovery, automatic invocation |
| PARTIAL | skills supported with limitations |
| ADAPTER | needs host-specific instructions or a plugin manifest |
| MCP | Ferrule tools reachable over MCP; skill invocation needs separate guidance |
| MANUAL | no supported automatic integration |

An adapter may only claim a level its `verified` field supports. The audit refuses an
adapter that claims FULL without a verified source URL.

## At a glance

Skill discovery is "yes" only where the registry lists at least one skill path. The
paths themselves are in the per-adapter sections below.

| id | name | level | skill discovery | verified |
|---|---|---|---|---|
| aider | Aider | MANUAL | no | 2026-12-10 |
| claude | Claude Code | FULL | yes | 2026-12-10 |
| cline | Cline | FULL | yes | 2026-12-10 |
| codex | OpenAI Codex CLI | FULL | yes | 2026-12-10 |
| copilot | GitHub Copilot | ADAPTER | no | 2026-12-10 |
| cursor | Cursor | ADAPTER | no | 2026-12-10 |
| gemini | Gemini CLI | FULL | yes | 2026-12-10 |
| generic | Generic agent | MANUAL | no | 2026-12-10 |
| goose | Goose | FULL | yes | 2026-12-10 |
| mcp | Any MCP host | MCP | no | 2026-12-10 |
| opencode | OpenCode | FULL | yes | 2026-12-10 |
| roo | Roo Code | FULL | yes | 2026-12-10 |
| windsurf | Windsurf | FULL | yes | 2026-12-10 |
| zed | Zed | FULL | yes | 2026-12-10 |

Adapters are listed alphabetically by id, matching `ferrule adapters list`.

## Adapters

Each section gives the registry `description`, the discovery paths under the global
scope (relative to the home directory) and the workspace scope (relative to the project
root), the instruction files under the same two scopes, the verification date, the source
URLs the entry was checked against, and the limitation string exactly as the registry
stores it.

Empty lists mean the host has no such path in that scope. They are shown as "none"
rather than omitted, so a missing capability is visible rather than implied.

### Aider (aider)

- Level: MANUAL
- Registry description: No skill, plugin or instruction discovery. A conventions file must be passed explicitly.
- Skill paths, global: none
- Skill paths, workspace: none
- Instruction files, global: none
- Instruction files, workspace: none
- Verified: 2026-12-10
- Source: https://aider.chat/docs/usage/conventions.html
- Limitation: Aider has no .aider/skills, no SKILL.md convention, no AGENTS.md support. Pass CONVENTIONS.md with --read if you want the guidance in context.

### Claude Code (claude)

- Level: FULL
- Registry description: Native skills at .claude/skills, plus plugins and a marketplace for one-command install.
- Skill paths, global: `.claude/skills`
- Skill paths, workspace: `.claude/skills`
- Instruction files, global: `.claude/CLAUDE.md`
- Instruction files, workspace: `CLAUDE.md`
- Verified: 2026-12-10
- Sources: https://code.claude.com/docs/en/skills, https://code.claude.com/docs/en/plugins
- Limitation: Plugin install is the smoother path for this host; the plugin manifest in .claude-plugin/ already exists.

### Cline (cline)

- Level: FULL
- Registry description: Reads skills from .cline/skills or .clinerules/skills, and rules from .clinerules/.
- Skill paths, global: none
- Skill paths, workspace: `.cline/skills`
- Instruction files, global: none
- Instruction files, workspace: `.clinerules/ferrule.md`
- Verified: 2026-12-10
- Source: https://docs.cline.bot/features/cline-rules
- Limitation: .clinerules is a directory, not a single file. Conditional rules use a YAML frontmatter key and are always loaded, unlike skills.

### OpenAI Codex CLI (codex)

- Level: FULL
- Registry description: Reads the open Agent Skills format from .agents/skills, with a user and an admin scope.
- Skill paths, global: `.agents/skills`
- Skill paths, workspace: `.agents/skills`
- Instruction files, global: `.codex/AGENTS.md`
- Instruction files, workspace: `AGENTS.md`
- Verified: 2026-12-10
- Sources: https://developers.openai.com/codex/, https://developers.openai.com/codex/agent-configuration/agents-md.md
- Limitation: AGENTS.md is instructions, not a skill. Skill discovery is automatic; a restart may be needed after adding a folder.

### GitHub Copilot (copilot)

- Level: ADAPTER
- Registry description: Repository instructions in .github/copilot-instructions.md, path-scoped .instructions.md, and AGENTS.md.
- Skill paths, global: none
- Skill paths, workspace: none
- Instruction files, global: none
- Instruction files, workspace: `.github/copilot-instructions.md`
- Verified: 2026-12-10
- Source: https://docs.github.com/en/copilot/how-tos/configure-custom-instructions
- Limitation: The nearest AGENTS.md wins; path-scoped files use an applyTo frontmatter key. No SKILL.md discovery, so Ferrule's tools are reached through MCP or the CLI.

### Cursor (cursor)

- Level: ADAPTER
- Registry description: Reads AGENTS.md and .cursor/rules/*.mdc; project rules are always applied.
- Skill paths, global: none
- Skill paths, workspace: none
- Instruction files, global: none
- Instruction files, workspace: `.cursor/rules/ferrule.mdc`, `AGENTS.md`
- Verified: 2026-12-10
- Source: https://docs.cursor.com/context/rules
- Limitation: Rules must be .mdc with frontmatter; a plain .md in .cursor/rules is ignored. This is instruction injection, not native SKILL.md discovery.

### Gemini CLI (gemini)

- Level: FULL
- Registry description: Reads the open Agent Skills format, preferring .agents/skills over .gemini/skills within a tier.
- Skill paths, global: `.agents/skills`
- Skill paths, workspace: `.agents/skills`
- Instruction files, global: `.gemini/GEMINI.md`
- Instruction files, workspace: `GEMINI.md`
- Verified: 2026-12-10
- Sources: https://github.com/google-gemini/gemini-cli, https://geminicli.com/docs/
- Limitation: Extensions can bundle skills under a skills/ folder; not generated here because an extension needs its own manifest and install step.

### Generic agent (generic)

- Level: MANUAL
- Registry description: Copy the skill folder into whatever directory the agent reads, or paste SKILL.md into its system prompt.
- Skill paths, global: none
- Skill paths, workspace: none
- Instruction files, global: none
- Instruction files, workspace: none
- Verified: 2026-12-10
- Source: https://agentskills.io/specification
- Limitation: No automatic discovery is possible without host support.

### Goose (goose)

- Level: FULL
- Registry description: Reads the open Agent Skills format from .agents/skills at user and project scope.
- Skill paths, global: `.agents/skills`
- Skill paths, workspace: `.agents/skills`
- Instruction files, global: none
- Instruction files, workspace: `.goosehints`
- Verified: 2026-12-10
- Source: https://goose-docs.ai/
- Limitation: The older block.github.io docs URL is dead; hints need the Developer extension. Skill discovery itself follows the shared convention.

### Any MCP host (mcp)

- Level: MCP
- Registry description: Ferrule tools over the Model Context Protocol, for hosts that do not read skills.
- Skill paths, global: none
- Skill paths, workspace: none
- Instruction files, global: none
- Instruction files, workspace: none
- Verified: 2026-12-10
- Source: https://modelcontextprotocol.io/specification/
- Limitation: MCP exposes tools, not the skill instructions. Pair it with the host's instructions file.

### OpenCode (opencode)

- Level: FULL
- Registry description: Reads skills from .opencode/skills in the project and ~/.config/opencode/skills globally.
- Skill paths, global: `.config/opencode/skills`
- Skill paths, workspace: `.opencode/skills`
- Instruction files, global: none
- Instruction files, workspace: `AGENTS.md`
- Verified: 2026-12-10
- Source: https://github.com/sst/opencode
- Limitation: Project skills live under .opencode/skills, not .agents/skills, so the installer links them separately.

### Roo Code (roo)

- Level: FULL
- Registry description: Reads .roo/rules recursively, with mode-specific folders, and project skills.
- Skill paths, global: none
- Skill paths, workspace: `.roo/skills`
- Instruction files, global: none
- Instruction files, workspace: `.roo/rules/ferrule.md`
- Verified: 2026-12-10
- Source: https://docs.roocode.com/features/custom-modes
- Limitation: Rule files have no frontmatter or glob scoping; they are loaded wholesale and ordered by path.

### Windsurf (windsurf)

- Level: FULL
- Registry description: Reads project skills and .windsurf/rules, with global rules in .windsurf/global_rules.md.
- Skill paths, global: none
- Skill paths, workspace: `.agents/skills`
- Instruction files, global: `.windsurf/global_rules.md`
- Instruction files, workspace: `.windsurf/rules/ferrule.md`
- Verified: 2026-12-10
- Source: https://docs.devin.ai/
- Limitation: docs.windsurf.com now redirects to docs.devin.ai. Rules are scoped by directory and trigger mode, not globs.

### Zed (zed)

- Level: FULL
- Registry description: Reads skills from .agents/skills, and project instructions by a fixed filename order.
- Skill paths, global: `.agents/skills`
- Skill paths, workspace: `.agents/skills`
- Instruction files, global: none
- Instruction files, workspace: `AGENTS.md`
- Verified: 2026-12-10
- Source: https://zed.dev/docs/ai/rules
- Limitation: Skills load only from trusted worktrees. The legacy .rules file has no frontmatter; Zed's docs say skills and instructions replaced it.

## Hosts that share a discovery path

Several hosts read the same `.agents/skills` directory: Codex, Gemini, Goose, Windsurf
and Zed. The installer links that directory once and records which adapters share it, so
there is one copy on disk rather than five. The `install` command prints a note for each
adapter that was folded into an existing link, for example "Gemini CLI shares
.../.agents/skills/ferrule with codex; installed once".

Cline, Roo Code and OpenCode use their own project paths and are linked separately.
Claude Code reads `.claude/skills`.

## Hosts that do not read skills

These adapters set `hosts_skills` to false, so the installer will not place a skill folder
for them. They are reached through an instruction file, over MCP, or by hand.

- Cursor and GitHub Copilot are ADAPTER level: Ferrule's guidance is injected as an
  instruction file, and the CLI or MCP server is used for the tools.
- Any MCP host is MCP level: it gets the tools but not the skill text.
- Aider and the generic agent are MANUAL level: a person passes the file explicitly.

Running `ferrule install --target cursor` or `--target aider` prints a note explaining
that the host does not use skill folders and points at `ferrule adapters instructions`
instead. It does not fail, and it installs nothing.

## How this was verified

Verified on 2026-12-10.

In this pass, verification was documentation reading and file placement, and this
section states exactly how far that went.

What was actually done to produce this matrix:

- `ferrule/adapters/registry.py` was read in full, and the matrix was generated from it.
  The `name`, `level`, `description`, `skill_paths`, `instruction_files`, `source_urls`,
  `verified` date and `limitations` for every adapter were taken programmatically from
  `python3 -m ferrule.cli adapters list --json`, then written into the sections above.
  A check confirmed every limitation string and every path appears verbatim.
- On this machine, `ferrule adapters detect` was run to see which hosts are visible by
  config path or binary, and `ferrule install --dry-run` was run to see the planned
  placement. `ferrule adapters instructions --target cursor --write --dry-run` confirmed
  the instruction-file target for one ADAPTER-level host. These confirm what the installer
  would write, not that a host then reads it.
- The source URLs in each entry are the ones the registry records as the basis for that
  entry's `verified` date. This pass did not re-open those URLs and re-read every host's
  documentation; the registry entries were taken as already verified on 2026-12-10, and
  this document did not change any date or level.

What this pass did not do:

- It did not run any host against a live model and observe whether the model chose to
  invoke Ferrule for a given prompt. No host was installed and driven end to end. The
  claim in this file is therefore about documented discovery paths and correct file
  placement, not about activation behaviour under a live model.
- It did not re-fetch or re-read the per-host documentation. If any of the recorded
  limitations has since changed at the source, this file will repeat the stale version
  until the registry entry is re-checked and its `verified` date is updated.

If you are relying on a specific host for production work, open its entry in
`registry.py`, check the source URL, then run one prompt through the host after installing
and confirm the skill loads before you depend on it.

## Regenerating this matrix

The authoritative form of this data is the registry. To print it as the CLI sees it:

```bash
python3 -m ferrule.cli adapters list
python3 -m ferrule.cli adapters list --json
```

The JSON form carries every field used above: `id`, `name`, `level`, `description`,
`skill_paths`, `instruction_files`, `source_urls`, `verified` and `limitations`. When a
registry entry changes, update its `verified` date only after reading the current official
docs, then regenerate this matrix from the new output rather than editing it by hand.
