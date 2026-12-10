"""Adapter registry.

Entries that are not yet verified against a fetched source carry `verified: pending`
and an empty `source_urls`, and the CLI reports them as unverified rather than
implying support. Update an entry only after reading the current official docs.
"""

from __future__ import annotations

import os
from . import Adapter, FULL, PARTIAL, ADAPTER, MCP, MANUAL


def _adapter(**kw) -> Adapter:
    return Adapter(**kw)


REGISTRY: dict[str, Adapter] = {}


def register(a: Adapter) -> Adapter:
    REGISTRY[a.id] = a
    return a


register(_adapter(
    id="codex",
    name="OpenAI Codex CLI",
    level=FULL,
    description="Reads the open Agent Skills format from .agents/skills, with a user and an admin scope.",
    skill_paths={
        "global": [".agents/skills"],
        "workspace": [".agents/skills"],
    },
    instruction_files={
        "global": [".codex/AGENTS.md"],
        "workspace": ["AGENTS.md"],
    },
    source_urls=[
        "https://developers.openai.com/codex/",
        "https://developers.openai.com/codex/agent-configuration/agents-md.md",
    ],
    verified="2026-12-10",
    limitations="AGENTS.md is instructions, not a skill. Skill discovery is automatic; a restart may be needed after adding a folder.",
))

register(_adapter(
    id="gemini",
    name="Gemini CLI",
    level=FULL,
    description="Reads the open Agent Skills format, preferring .agents/skills over .gemini/skills within a tier.",
    skill_paths={
        "global": [".agents/skills"],
        "workspace": [".agents/skills"],
    },
    instruction_files={
        "global": [".gemini/GEMINI.md"],
        "workspace": ["GEMINI.md"],
    },
    source_urls=["https://github.com/google-gemini/gemini-cli", "https://geminicli.com/docs/"],
    verified="2026-12-10",
    limitations="Extensions can bundle skills under a skills/ folder; not generated here because an extension needs its own manifest and install step.",
))

register(_adapter(
    id="claude",
    name="Claude Code",
    level=FULL,
    description="Native skills at .claude/skills, plus plugins and a marketplace for one-command install.",
    skill_paths={
        "global": [".claude/skills"],
        "workspace": [".claude/skills"],
    },
    instruction_files={
        "global": [".claude/CLAUDE.md"],
        "workspace": ["CLAUDE.md"],
    },
    source_urls=["https://code.claude.com/docs/en/skills", "https://code.claude.com/docs/en/plugins"],
    verified="2026-12-10",
    limitations="Plugin install is the smoother path for this host; the plugin manifest in .claude-plugin/ already exists.",
))

register(_adapter(
    id="cursor",
    name="Cursor",
    level=ADAPTER,
    description="Reads AGENTS.md and .cursor/rules/*.mdc; project rules are always applied.",
    skill_paths={"global": [], "workspace": []},
    instruction_files={
        "global": [],
        "workspace": [".cursor/rules/ferrule.mdc", "AGENTS.md"],
    },
    source_urls=["https://docs.cursor.com/context/rules"],
    verified="2026-12-10",
    limitations="Rules must be .mdc with frontmatter; a plain .md in .cursor/rules is ignored. This is instruction injection, not native SKILL.md discovery.",
    hosts_skills=False,
))

register(_adapter(
    id="copilot",
    name="GitHub Copilot",
    level=ADAPTER,
    description="Repository instructions in .github/copilot-instructions.md, path-scoped .instructions.md, and AGENTS.md.",
    skill_paths={"global": [], "workspace": []},
    instruction_files={
        "global": [],
        "workspace": [".github/copilot-instructions.md"],
    },
    source_urls=["https://docs.github.com/en/copilot/how-tos/configure-custom-instructions"],
    verified="2026-12-10",
    limitations="The nearest AGENTS.md wins; path-scoped files use an applyTo frontmatter key. No SKILL.md discovery, so Ferrule's tools are reached through MCP or the CLI.",
    hosts_skills=False,
))

register(_adapter(
    id="goose",
    name="Goose",
    level=FULL,
    description="Reads the open Agent Skills format from .agents/skills at user and project scope.",
    skill_paths={
        "global": [".agents/skills"],
        "workspace": [".agents/skills"],
    },
    instruction_files={"global": [], "workspace": [".goosehints"]},
    source_urls=["https://goose-docs.ai/"],
    verified="2026-12-10",
    limitations="The older block.github.io docs URL is dead; hints need the Developer extension. Skill discovery itself follows the shared convention.",
))

register(_adapter(
    id="opencode",
    name="OpenCode",
    level=FULL,
    description="Reads skills from .opencode/skills in the project and ~/.config/opencode/skills globally.",
    skill_paths={
        "global": [".config/opencode/skills"],
        "workspace": [".opencode/skills"],
    },
    instruction_files={"global": [], "workspace": ["AGENTS.md"]},
    source_urls=["https://github.com/sst/opencode"],
    verified="2026-12-10",
    limitations="Project skills live under .opencode/skills, not .agents/skills, so the installer links them separately.",
))

register(_adapter(
    id="aider",
    name="Aider",
    level=MANUAL,
    description="No skill, plugin or instruction discovery. A conventions file must be passed explicitly.",
    skill_paths={"global": [], "workspace": []},
    instruction_files={"global": [], "workspace": []},
    source_urls=["https://aider.chat/docs/usage/conventions.html"],
    verified="2026-12-10",
    limitations="Aider has no .aider/skills, no SKILL.md convention, no AGENTS.md support. Pass CONVENTIONS.md with --read if you want the guidance in context.",
    hosts_skills=False,
))

register(_adapter(
    id="cline",
    name="Cline",
    level=FULL,
    description="Reads skills from .cline/skills or .clinerules/skills, and rules from .clinerules/.",
    skill_paths={"global": [], "workspace": [".cline/skills"]},
    instruction_files={"global": [], "workspace": [".clinerules/ferrule.md"]},
    source_urls=["https://docs.cline.bot/features/cline-rules"],
    verified="2026-12-10",
    limitations=".clinerules is a directory, not a single file. Conditional rules use a YAML frontmatter key and are always loaded, unlike skills.",
))

register(_adapter(
    id="roo",
    name="Roo Code",
    level=FULL,
    description="Reads .roo/rules recursively, with mode-specific folders, and project skills.",
    skill_paths={"global": [], "workspace": [".roo/skills"]},
    instruction_files={"global": [], "workspace": [".roo/rules/ferrule.md"]},
    source_urls=["https://docs.roocode.com/features/custom-modes"],
    verified="2026-12-10",
    limitations="Rule files have no frontmatter or glob scoping; they are loaded wholesale and ordered by path.",
))
register(_adapter(
    id="windsurf",
    name="Windsurf",
    level=FULL,
    description="Reads project skills and .windsurf/rules, with global rules in .windsurf/global_rules.md.",
    skill_paths={"global": [], "workspace": [".agents/skills"]},
    instruction_files={"global": [".windsurf/global_rules.md"], "workspace": [".windsurf/rules/ferrule.md"]},
    source_urls=["https://docs.devin.ai/"],
    verified="2026-12-10",
    limitations="docs.windsurf.com now redirects to docs.devin.ai. Rules are scoped by directory and trigger mode, not globs.",
))

register(_adapter(
    id="zed",
    name="Zed",
    level=FULL,
    description="Reads skills from .agents/skills, and project instructions by a fixed filename order.",
    skill_paths={"global": [".agents/skills"], "workspace": [".agents/skills"]},
    instruction_files={"global": [], "workspace": ["AGENTS.md"]},
    source_urls=["https://zed.dev/docs/ai/rules"],
    verified="2026-12-10",
    limitations="Skills load only from trusted worktrees. The legacy .rules file has no frontmatter; Zed's docs say skills and instructions replaced it.",
))

register(_adapter(
    id="mcp",
    name="Any MCP host",
    level=MCP,
    description="Ferrule tools over the Model Context Protocol, for hosts that do not read skills.",
    skill_paths={"global": [], "workspace": []},
    instruction_files={"global": [], "workspace": []},
    source_urls=["https://modelcontextprotocol.io/specification/"],
    verified="2026-12-10",
    limitations="MCP exposes tools, not the skill instructions. Pair it with the host's instructions file.",
    hosts_skills=False,
))

register(_adapter(
    id="generic",
    name="Generic agent",
    level=MANUAL,
    description="Copy the skill folder into whatever directory the agent reads, or paste SKILL.md into its system prompt.",
    skill_paths={"global": [], "workspace": []},
    instruction_files={"global": [], "workspace": []},
    source_urls=["https://agentskills.io/specification"],
    verified="2026-12-10",
    limitations="No automatic discovery is possible without host support.",
    hosts_skills=False,
))


def all_adapters() -> list[Adapter]:
    return [REGISTRY[k] for k in sorted(REGISTRY)]


def get(adapter_id: str) -> Adapter | None:
    return REGISTRY.get(adapter_id)


def detect(root: str, home: str) -> list[dict]:
    """Report which adapters have evidence of the host on this machine.

    Detection is a heuristic over config paths and binaries. It says "detected",
    never "installed", because a config directory does not prove a working install.
    """
    import shutil
    out = []
    for a in all_adapters():
        signals = []
        if a.id == "claude" and (os.path.isdir(os.path.join(home, ".claude"))
                                 or shutil.which("claude")):
            signals.append("~/.claude or claude binary")
        if a.id == "codex" and (os.path.isdir(os.path.join(home, ".codex")) or shutil.which("codex")):
            signals.append("~/.codex or codex binary")
        if a.id == "gemini" and (os.path.isdir(os.path.join(home, ".gemini")) or shutil.which("gemini")):
            signals.append("~/.gemini or gemini binary")
        if a.id == "cursor" and os.path.isdir(os.path.join(home, ".cursor")):
            signals.append("~/.cursor")
        if a.id == "copilot" and (os.path.isdir(os.path.join(root, ".github")) or shutil.which("gh")):
            signals.append(".github or gh binary")
        if a.id == "aider" and shutil.which("aider"):
            signals.append("aider binary")
        if a.id == "goose" and shutil.which("goose"):
            signals.append("goose binary")
        if a.id == "opencode" and shutil.which("opencode"):
            signals.append("opencode binary")
        if signals:
            out.append({"id": a.id, "name": a.name, "signals": signals,
                        "level": a.level, "installed": _looks_installed(root, home, a)})
    return out


def _looks_installed(root: str, home: str, a: Adapter) -> bool:
    for scope, base in (("global", home), ("workspace", root)):
        for rel in a.skill_paths.get(scope, []):
            if os.path.isdir(os.path.join(base, rel, "ferrule")):
                return True
    return False
