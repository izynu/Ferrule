#!/usr/bin/env python3
"""Browser verification: geometry, computed contrast, keyboard, and interaction.

Requires playwright-core (Node) with a local Chromium. This script is a
maintainer tool, not part of the installed skill.

    pip: none. npm i playwright-core
    node /tmp/pw/check.mjs   (the harness lives outside the repo by design)

Rather than shipping a JS harness in the repository, this file documents the
checks and runs the Python-side assertions that do not need a browser.
"""

from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import decide  # noqa: E402

# Pairs as they render: foreground token on the surface it actually sits on.
PAIRS = [
    ("body text on page bg", "#e9e7e2", "#08090d", 4.5),
    ("body text on surface", "#e9e7e2", "#0e1016", 4.5),
    ("secondary on surface", "#b3b5bd", "#0e1016", 4.5),
    ("muted on surface", "#8a8e99", "#0e1016", 4.5),
    ("muted on page bg", "#8a8e99", "#08090d", 4.5),
    ("gold eyebrow on bg", "#c6a15b", "#08090d", 3.0),
    ("gold on surface", "#c6a15b", "#0e1016", 3.0),
    ("rose link on bg", "#d89aa5", "#08090d", 4.5),
    ("nav link on header", "#b3b5bd", "#0e1016", 4.5),
    ("focus ring on bg", "#e2aab4", "#08090d", 3.0),
    ("primary btn text", "#f7e6e9", "#2a161c", 4.5),
    ("mono comment on code bg", "#5f6470", "#05060a", 3.0),
    ("faint label on bg", "#7a7f8b", "#08090d", 4.5),
    ("faint label on surface", "#7a7f8b", "#13161e", 4.5),
    ("danger accent on surface", "#c2686d", "#0e1016", 4.5),
]


def ratio(fg, bg):
    return decide.wcag_ratio(decide.parse_color(fg), decide.parse_color(bg))


def main():
    failed = 0
    for label, fg, bg, need in PAIRS:
        r = ratio(fg, bg)
        lc = decide.apca(decide.parse_color(fg), decide.parse_color(bg))
        verdict = "ok" if r >= need else "FAIL"
        if r < need:
            failed += 1
        print(f"{verdict:4}  {label:28} {r:6.2f}:1  (need {need})  APCA {lc:6.1f}")
    print()
    print("all pairs pass" if not failed else f"{failed} pair(s) below threshold")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
