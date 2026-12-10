"""Adapter framework.

An adapter is a small, declarative description of how one host discovers skills,
instructions and hooks. It generates files; it never copies divergent rules. Every
adapter points at the one canonical skill at `.agents/skills/ferrule`.

Support levels, used verbatim in the compatibility matrix:

  FULL     native skill discovery, automatic invocation
  PARTIAL  skills supported with limitations
  ADAPTER  needs host-specific instructions or a plugin manifest
  MCP      Ferrule tools reachable over MCP; skill invocation needs separate guidance
  MANUAL   no supported automatic integration

An adapter may only claim a level its `verified` field supports. The audit refuses an
adapter that claims FULL without a verified source URL.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

FULL = "FULL"
PARTIAL = "PARTIAL"
ADAPTER = "ADAPTER"
MCP = "MCP"
MANUAL = "MANUAL"
LEVELS = (FULL, PARTIAL, ADAPTER, MCP, MANUAL)

SCOPES = ("global", "workspace")


@dataclass
class Adapter:
    id: str
    name: str
    level: str
    description: str
    # Where this host looks for skills, relative to a scope root. Empty when the host
    # has no skill discovery.
    skill_paths: dict[str, list[str]] = field(default_factory=dict)
    # Instruction files this host reads, relative to a scope root.
    instruction_files: dict[str, list[str]] = field(default_factory=dict)
    # Extra files to generate at each scope, as {relative_path: template_name}.
    extra_files: dict[str, dict[str, str]] = field(default_factory=dict)
    source_urls: list[str] = field(default_factory=list)
    verified: str = ""
    limitations: str = ""
    hosts_skills: bool = True
    notes: list[str] = field(default_factory=list)

    def install_targets(self, scope: str, home: str, project: str) -> list[str]:
        """Absolute directories where the skill folder should be placed."""
        root = home if scope == "global" else project
        return [os.path.join(root, p) for p in self.skill_paths.get(scope, [])]

    def instruction_targets(self, scope: str, home: str, project: str) -> list[str]:
        root = home if scope == "global" else project
        return [os.path.join(root, p) for p in self.instruction_files.get(scope, [])]

    def as_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "level": self.level,
            "description": self.description,
            "skill_paths": self.skill_paths,
            "instruction_files": self.instruction_files,
            "source_urls": self.source_urls,
            "verified": self.verified,
            "limitations": self.limitations,
        }


# The canonical portable location. Hosts that follow the open Agent Skills convention
# read this; hosts with their own path get a copy or a link from the installer.
CANONICAL = os.path.join(".agents", "skills", "ferrule")
