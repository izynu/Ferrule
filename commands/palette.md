---
description: Derive an OKLCH ramp and semantic tokens from a seed color
argument-hint: [seed color, e.g. #C4707F]
allowed-tools: Bash(python3:*), Read
---

# Ferrule palette

Turn one seed color into a usable ramp with contrast facts attached.

1. Take the seed from the argument. If none was given, ask for a brand color or derive
   one from the product description in the conversation.
2. Run:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/decide.py" palette --seed "<seed>"
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/decide.py" theme --seed "<seed>" --mode both
```

3. Present the result as:
   - the ramp, with any step outside the UI chroma band called out;
   - the contrast table, with the actual ratios;
   - the light and dark token blocks, ready to paste.
4. Do not adjust the computed ratios by hand. If a pair fails, change the token role or
   step, rerun, and show the new numbers.
5. State which pairs were checked and which were not.
