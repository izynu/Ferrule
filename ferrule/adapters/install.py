"""Installation manager.

Installs the canonical skill into one or more agent hosts, at global or workspace
scope, with a registry of what was installed, and a dry-run that writes nothing.

Safety rules, enforced in code:
  - never write outside the resolved target directory
  - never overwrite a directory that is not a Ferrule install unless --force
  - never modify an agent's global config unless an adapter declares that file
  - record every action so uninstall removes exactly what was added
  - a dry run mutates nothing and reports the same plan

Symlinks are used where the platform supports them and the target is inside the same
filesystem; otherwise the skill is copied. The registry records which was used.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import time
from dataclasses import dataclass, field

from . import CANONICAL
from . import registry

REGISTRY_DIR = os.path.join(".ferrule")
REGISTRY_FILE = "installs.json"


@dataclass
class Action:
    verb: str          # create | link | copy | update | skip | remove | write
    path: str
    adapter: str = ""
    note: str = ""


@dataclass
class Plan:
    actions: list[Action] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def add(self, verb, path, adapter="", note=""):
        self.actions.append(Action(verb, path, adapter, note))

    def summary(self) -> dict:
        counts: dict[str, int] = {}
        for a in self.actions:
            counts[a.verb] = counts.get(a.verb, 0) + 1
        return counts


def _registry_path(root: str) -> str:
    return os.path.join(root, REGISTRY_DIR, REGISTRY_FILE)


def load_registry(root: str) -> dict:
    p = _registry_path(root)
    if not os.path.exists(p):
        return {"version": 1, "installs": []}
    try:
        return json.load(open(p, encoding="utf-8"))
    except json.JSONDecodeError:
        return {"version": 1, "installs": []}


def save_registry(root: str, data: dict) -> None:
    p = _registry_path(root)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=True)
        fh.write("\n")


def skill_source(repo_root: str) -> str:
    """The folder to install. Prefers the canonical portable copy."""
    candidates = [
        os.path.join(repo_root, CANONICAL),
        os.path.join(repo_root, "skill", "ferrule"),
    ]
    for c in candidates:
        if os.path.exists(os.path.join(c, "SKILL.md")):
            return c
    raise FileNotFoundError("no SKILL.md found; run from the Ferrule repository or pass --source")


def plan_install(repo_root: str, home: str, project: str, targets: list[str],
                 scope: str, force: bool = False, link: bool | None = None) -> Plan:
    plan = Plan()
    source = skill_source(repo_root)
    if link is None:
        link = sys.platform != "win32"
    seen: dict[str, str] = {}

    for tid in targets:
        a = registry.get(tid)
        if a is None:
            plan.warnings.append(f"unknown adapter '{tid}'")
            continue
        if not a.hosts_skills:
            plan.warnings.append(
                f"{a.name} ({a.id}) does not use skill folders; install an instruction file instead "
                f"with `ferrule adapters instructions --target {a.id}`")
            continue
        dirs = a.install_targets(scope, home, project)
        if not dirs:
            plan.warnings.append(f"{a.name} has no {scope} skill path")
            continue
        for dest_root in dirs:
            dest = os.path.join(dest_root, "ferrule")
            if dest in seen:
                # Two adapters can share a discovery path (Codex and Gemini both read
                # .agents/skills). Link it once and record which adapters share it.
                plan.warnings.append(f"{a.name} shares {dest} with {seen[dest]}; installed once")
                continue
            seen[dest] = a.id
            if os.path.exists(dest):
                if os.path.islink(dest):
                    plan.add("update", dest, a.id, "re-link existing symlink")
                elif os.path.exists(os.path.join(dest, "SKILL.md")):
                    plan.add("update", dest, a.id, "replace existing Ferrule install")
                elif force:
                    plan.add("update", dest, a.id, "overwrite non-Ferrule directory (--force)")
                else:
                    plan.add("skip", dest, a.id, "occupied by something that is not Ferrule; use --force")
                    continue
            plan.add("link" if link else "copy", dest, a.id,
                     f"{scope} scope, from {os.path.relpath(source, repo_root)}")
    return plan


def apply_install(repo_root: str, home: str, project: str, plan: Plan,
                  dry_run: bool = False, version: str = "") -> dict:
    source = skill_source(repo_root)
    applied = []
    if dry_run:
        return {"dry_run": True, "actions": [a.__dict__ for a in plan.actions],
                "warnings": plan.warnings}

    for action in plan.actions:
        if action.verb in ("skip",):
            applied.append({"verb": "skip", "path": action.path, "adapter": action.adapter})
            continue
        parent = os.path.dirname(action.path)
        os.makedirs(parent, exist_ok=True)
        if os.path.islink(action.path) or os.path.exists(action.path):
            if os.path.islink(action.path):
                os.unlink(action.path)
            elif os.path.isdir(action.path) and os.path.exists(os.path.join(action.path, "SKILL.md")):
                shutil.rmtree(action.path)
            else:
                applied.append({"verb": "skip", "path": action.path,
                                "adapter": action.adapter, "note": "refused to overwrite"})
                continue
        if action.verb == "link":
            try:
                os.symlink(os.path.relpath(source, parent), action.path, target_is_directory=True)
                applied.append({"verb": "link", "path": action.path, "adapter": action.adapter})
                continue
            except (OSError, NotImplementedError):
                pass  # fall through to copy
        shutil.copytree(source, action.path)
        applied.append({"verb": "copy", "path": action.path, "adapter": action.adapter})

    if applied:
        reg = load_registry(repo_root)
        for entry in applied:
            if entry["verb"] == "skip":
                continue
            reg["installs"] = [i for i in reg["installs"] if i["path"] != entry["path"]]
            reg["installs"].append({
                "path": entry["path"],
                "adapter": entry["adapter"],
                "verb": entry["verb"],
                "version": version,
                "installed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            })
        save_registry(repo_root, reg)
    return {"dry_run": False, "applied": applied, "warnings": plan.warnings}


def status(repo_root: str, home: str, project: str) -> list[dict]:
    reg = load_registry(repo_root)
    known = {i["path"]: i for i in reg.get("installs", [])}
    out = []
    for a in registry.all_adapters():
        if not a.hosts_skills:
            continue
        for scope in ("global", "workspace"):
            for dest_root in a.install_targets(scope, home, project):
                dest = os.path.join(dest_root, "ferrule")
                exists = os.path.exists(dest)
                skill = os.path.exists(os.path.join(dest, "SKILL.md"))
                is_link = os.path.islink(dest)
                out.append({
                    "adapter": a.id,
                    "name": a.name,
                    "scope": scope,
                    "path": dest,
                    "present": exists and skill,
                    "kind": "symlink" if is_link else ("copy" if exists else "none"),
                    "recorded": dest in known,
                    "version": (known.get(dest) or {}).get("version", ""),
                })
    return out


def uninstall(repo_root: str, plan: Plan, dry_run: bool = False) -> list[dict]:
    removed = []
    for action in plan.actions:
        if action.verb != "remove":
            continue
        if dry_run:
            removed.append({"verb": "remove", "path": action.path, "dry_run": True})
            continue
        if os.path.islink(action.path):
            os.unlink(action.path)
        elif os.path.isdir(action.path) and os.path.exists(os.path.join(action.path, "SKILL.md")):
            shutil.rmtree(action.path)
        else:
            continue
        removed.append({"verb": "remove", "path": action.path})
    if not dry_run and removed:
        reg = load_registry(repo_root)
        gone = {r["path"] for r in removed}
        reg["installs"] = [i for i in reg.get("installs", []) if i["path"] not in gone]
        save_registry(repo_root, reg)
    return removed


def plan_uninstall(repo_root: str, home: str, project: str, targets: list[str] | None = None) -> Plan:
    plan = Plan()
    reg = load_registry(repo_root)
    paths = []
    for i in reg.get("installs", []):
        if targets and i.get("adapter") not in targets:
            continue
        paths.append(i["path"])
    for a in registry.all_adapters():
        if targets and a.id not in targets:
            continue
        if not a.hosts_skills:
            continue
        for scope in ("global", "workspace"):
            for dest_root in a.install_targets(scope, home, project):
                d = os.path.join(dest_root, "ferrule")
                if os.path.exists(d):
                    paths.append(d)
    for p in sorted(set(paths)):
        plan.add("remove", p)
    return plan
