"""Design intent contract: the executable record of what a project has decided.

`.ferrule/intent.yaml` is the single source of truth for direction, type, colour,
spacing, surfaces, motion and accessibility. Every verification rule resolves against
it, and every proof records the intent it was checked against, so a later change can
be diffed and its evidence marked stale.

The schema is validated in pure Python so a broken intent file fails with a precise
message instead of producing silent nonsense downstream.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any

from .. import yamlish

INTENT_DIR = ".ferrule"
INTENT_FILE = "intent.yaml"
CURRENT_VERSION = 1

DIRECTIONS = {
    "minimalism", "editorial", "swiss", "brutalism", "neo-brutalism", "glassmorphism",
    "liquid-glass", "neumorphism", "claymorphism", "material", "flat", "maximalism",
    "terminal", "japandi", "art-deco", "retro", "y2k", "vaporwave", "cyberpunk",
    "frutiger-aero", "memphis", "corporate-memphis", "hand-drawn", "pixel",
    "futuristic-hud",
}
DENSITIES = {"compact", "balanced", "spacious"}
PLATFORMS = {"web", "mobile-web", "ios", "android", "desktop", "terminal"}
WCAG_TARGETS = {"WCAG-2.2-AA", "WCAG-2.2-AAA", "WCAG-2.1-AA"}

REQUIRED = {
    "project": {"name", "platform"},
    "identity": {"direction", "density"},
    "accessibility": {"target"},
}


@dataclass
class Issue:
    level: str  # "error" | "warning" | "note"
    path: str
    message: str

    def as_dict(self):
        return {"level": self.level, "path": self.path, "message": self.message}


@dataclass
class Intent:
    data: dict[str, Any]
    path: str | None = None
    issues: list[Issue] = field(default_factory=list)

    # ---- convenience accessors used by the engine ----
    @property
    def direction(self) -> str:
        return ((self.data.get("identity") or {}).get("direction") or "").lower()

    @property
    def density(self) -> str:
        return ((self.data.get("identity") or {}).get("density") or "").lower()

    @property
    def platform(self) -> str:
        return ((self.data.get("project") or {}).get("platform") or "web").lower()

    @property
    def wcag_target(self) -> str:
        return ((self.data.get("accessibility") or {}).get("target") or "WCAG-2.2-AA")

    @property
    def max_font_families(self) -> int:
        return int(((self.data.get("typography") or {}).get("max_font_families")) or 2)

    def requires(self, key: str) -> bool:
        value = (self.data.get("accessibility") or {}).get(key)
        return str(value).lower() in ("required", "true", "yes")

    @property
    def dark_mode(self) -> bool:
        return str(((self.data.get("appearance") or {}).get("dark_mode")) or "false").lower() == "true"

    @property
    def light_mode(self) -> bool:
        return str(((self.data.get("appearance") or {}).get("light_mode")) or "false").lower() == "true"

    def fingerprint(self) -> str:
        """Stable hash of the decisions, used to detect when a proof went stale."""
        import hashlib
        import json
        canonical = json.dumps(self.data, sort_keys=True, separators=(",", ":"), default=str)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def find(root: str | os.PathLike = ".") -> str | None:
    """Locate the intent file from a directory or any path inside the project."""
    cur = os.path.abspath(root)
    if os.path.isfile(cur):
        cur = os.path.dirname(cur)
    for _ in range(40):
        candidate = os.path.join(cur, INTENT_DIR, INTENT_FILE)
        if os.path.exists(candidate):
            return candidate
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    return None


def default(name: str = "project", platform: str = "web", direction: str = "minimalism") -> dict:
    return {
        "version": CURRENT_VERSION,
        "project": {"name": name, "platform": platform},
        "identity": {
            "direction": direction,
            "density": "balanced",
            "personality": [],
        },
        "typography": {"max_font_families": 2},
        "appearance": {"light_mode": True, "dark_mode": True},
        "accessibility": {
            "target": "WCAG-2.2-AA",
            "keyboard_navigation": "required",
            "reduced_motion": "required",
        },
        "responsive": {"mobile": "required", "tablet": "optional", "desktop": "required"},
        "exceptions": [],
        "verification": {"fail_on": ["floor"], "min_contrast": 4.5},
    }


def load(path: str) -> Intent:
    text = open(path, encoding="utf-8").read()
    try:
        data = yamlish.load(text) or {}
    except yamlish.YamlError as exc:
        raise ValueError(f"{path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"{path}: intent must be a mapping at the top level")
    return Intent(data=data, path=path)


def write(path: str, data: dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(yamlish.dump(data))
        fh.write("\n")


def validate(intent: Intent) -> list[Issue]:
    """Return errors and warnings. Errors mean the intent cannot govern a build."""
    issues: list[Issue] = []
    d = intent.data

    version = d.get("version")
    if version is None:
        issues.append(Issue("error", "version", "missing version field"))
    elif version != CURRENT_VERSION:
        if isinstance(version, int) and version > CURRENT_VERSION:
            issues.append(Issue("error", "version",
                                f"version {version} is newer than this Ferrule understands ({CURRENT_VERSION})"))
        else:
            issues.append(Issue("warning", "version", f"version {version} will be migrated to {CURRENT_VERSION}"))

    for section, keys in REQUIRED.items():
        block = d.get(section)
        if not isinstance(block, dict):
            issues.append(Issue("error", section, f"missing required section '{section}'"))
            continue
        for key in keys:
            if key not in block or block[key] in (None, ""):
                issues.append(Issue("error", f"{section}.{key}", "required value is missing"))

    direction = intent.direction
    if direction and direction not in DIRECTIONS:
        issues.append(Issue("error", "identity.direction",
                            f"unknown direction '{direction}'. Known: {', '.join(sorted(DIRECTIONS))}"))
    if intent.density and intent.density not in DENSITIES:
        issues.append(Issue("error", "identity.density",
                            f"density must be one of {', '.join(sorted(DENSITIES))}"))
    if intent.platform and intent.platform not in PLATFORMS:
        issues.append(Issue("error", "project.platform",
                            f"platform must be one of {', '.join(sorted(PLATFORMS))}"))
    if intent.wcag_target not in WCAG_TARGETS:
        issues.append(Issue("error", "accessibility.target",
                            f"target must be one of {', '.join(sorted(WCAG_TARGETS))}"))

    families = (d.get("typography") or {}).get("max_font_families")
    if families is not None:
        if not isinstance(families, int) or families < 1 or families > 4:
            issues.append(Issue("error", "typography.max_font_families", "must be an integer from 1 to 4"))
        elif families > 2:
            issues.append(Issue("warning", "typography.max_font_families",
                                f"{families} families is above the usual two-family ceiling"))

    if intent.dark_mode and intent.light_mode:
        issues.append(Issue("note", "appearance", "both themes declared; every token pair must hold in each"))

    exceptions = d.get("exceptions")
    if exceptions is not None:
        if not isinstance(exceptions, list):
            issues.append(Issue("error", "exceptions", "must be a list"))
        else:
            for i, exc in enumerate(exceptions):
                if not isinstance(exc, dict) or "rule" not in exc or "reason" not in exc:
                    issues.append(Issue("error", f"exceptions[{i}]", "needs 'rule' and 'reason'"))
                elif len(str(exc.get("reason", ""))) < 24:
                    issues.append(Issue("error", f"exceptions[{i}].reason",
                                        "a reason under 24 characters is not a reason"))

    verification = d.get("verification")
    if verification is not None and not isinstance(verification, dict):
        issues.append(Issue("error", "verification", "must be a mapping"))

    return issues


def errors(issues: list[Issue]) -> list[Issue]:
    return [i for i in issues if i.level == "error"]


def diff(a: dict, b: dict, prefix: str = "") -> list[dict]:
    """Structural diff of two intents, for `ferrule intent diff` and stale proofs."""
    out = []
    keys = set(a) | set(b)
    for k in sorted(keys):
        path = f"{prefix}.{k}" if prefix else str(k)
        if k not in a:
            out.append({"path": path, "change": "added", "before": None, "after": b[k]})
        elif k not in b:
            out.append({"path": path, "change": "removed", "before": a[k], "after": None})
        elif isinstance(a[k], dict) and isinstance(b[k], dict):
            out.extend(diff(a[k], b[k], path))
        elif a[k] != b[k]:
            out.append({"path": path, "change": "changed", "before": a[k], "after": b[k]})
    return out
