---
description: Scan a path for mechanical anti-slop violations
argument-hint: [path]
allowed-tools: Bash(python3:*), Read, Grep
---

# Ferrule audit

Run the deterministic audit against the requested path, then report what it found without
softening it.

Determine the target from the argument. Default to the current working directory.

1. Locate the repository scripts: read the nearest `scripts/decide.py` relative to this
   plugin, or use `${CLAUDE_PLUGIN_ROOT}/scripts/decide.py` when the variable resolves.
2. Run:

```bash
python3 "<root>/scripts/decide.py" audit "<target>"
python3 "<root>/scripts/audit.py"
```

The second command validates the Ferrule repository itself when the target is this repo,
and is optional elsewhere.

3. Report the findings grouped by rule, with file and line. For each mechanical finding,
state the fix in one line. Do not invent findings the tool did not report.
4. Note which checks are qualitative and therefore not covered by the tool: fabricated
   claims, vague hero copy, and visual hierarchy judgment. Name those as unverified, not
   as clean.
