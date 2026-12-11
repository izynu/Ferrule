"""Pre-build critique.

Before a page is built, score the plan on six axes from 1 to 5. Anything under 3 is a
revision, not a note: the cheapest time to change direction is before any CSS exists.

This is a judgement tool, not a measurement, so the engine does not score for you. It
asks the question, validates the shape of your answer, keeps a log so consecutive builds
can be compared, and names the weakest axis so the revision has a target.

Credit to Hallmark's pre-emit critique for the six-axis idea. The implementation and
wording here are Ferrule's own, and the log is keyed to gate ids so a critique can be
cited in a proof.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

AXES = {
    "philosophy": "has a position a reader could disagree with, not just a tone",
    "hierarchy": "the first thing seen is the thing that matters; survives the squint test",
    "execution": "would pass the gates first time; no loose details left",
    "specificity": "could belong to no other product; not the category default",
    "restraint": "lost something you liked; one decoration fewer than felt safe",
    "variety": "differs from the last builds on at least three structural axes",
}
AXIS_ORDER = list(AXES)

LOG_DIR = os.path.join(".ferrule", "critiques")


@dataclass
class Critique:
    scores: dict[str, int]
    weakest: str
    note: str
    plan_kind: str = ""
    structural: dict = field(default_factory=dict)

    def revision_needed(self) -> bool:
        return any(v < 3 for v in self.scores.values())

    def stamp(self) -> str:
        letters = "P H E S R V".split()
        body = " ".join(f"{l}{self.scores[a]}" for l, a in zip(letters, AXIS_ORDER))
        return f"{body} | weakest: {self.weakest[0].upper()}, {self.note}"

    def as_dict(self):
        return {
            "scores": self.scores,
            "weakest": self.weakest,
            "note": self.note,
            "plan_kind": self.plan_kind,
            "structural": self.structural,
            "revision_needed": self.revision_needed(),
            "stamp": self.stamp(),
        }


def parse(spec: str, note: str, plan_kind: str = "") -> Critique:
    """Parse "4,5,3,2,4,3" or "P4 H5 E3 S2 R4 V3" into a Critique."""
    import re
    s = spec.strip()
    scores: dict[str, int] = {}
    pairs = re.findall(r"\b([PHESRV])[\s:]*(\d)", s.upper())
    if pairs and len(pairs) < 6:
        pairs = []
    if len(pairs) == 6:
        for letter, val in pairs:
            idx = "PHESRV".index(letter.upper())
            scores[AXIS_ORDER[idx]] = int(val)
    else:
        nums = [int(x) for x in re.findall(r"[1-5]", s)]
        if len(nums) != 6:
            raise ValueError(
                f"expected six scores from 1 to 5, got {len(nums)}. "
                "Example: --scores 4,5,3,2,4,3 (philosophy, hierarchy, execution, "
                "specificity, restraint, variety)")
        scores = dict(zip(AXIS_ORDER, nums))
    if not note or len(note.strip()) < 24:
        raise ValueError("a note under 24 characters names nothing; say what the weakest "
                         "axis is and what you changed")
    weakest = min(scores, key=lambda a: scores[a])
    return Critique(scores=scores, weakest=weakest, note=note.strip(), plan_kind=plan_kind)


def log(root: str, c: Critique) -> str:
    """Append the critique to the project log so variety can be compared across builds."""
    d = os.path.join(root, LOG_DIR)
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, "log.jsonl")
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(c.as_dict(), ensure_ascii=True) + "\n")
    return path


def history(root: str, limit: int = 5) -> list[dict]:
    path = os.path.join(root, LOG_DIR, "log.jsonl")
    if not os.path.exists(path):
        return []
    out = []
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out[-limit:]


# Structural axes used to tell whether two builds actually differ.
STRUCTURAL = ("ground", "type_lead", "symmetry", "lede", "section_count", "action")


def similarity(a: dict, b: dict) -> int:
    """How many of the six structural axes two builds share. Above three is a repeat."""
    sa, sb = a.get("structural") or {}, b.get("structural") or {}
    shared = 0
    for axis in STRUCTURAL:
        if axis in sa and axis in sb and sa[axis] == sb[axis]:
            shared += 1
    return shared


def render(c: Critique, hist: list[dict]) -> str:
    lines = ["# Pre-build critique", ""]
    lines.append(f"**{c.stamp()}**")
    lines.append("")
    lines.append("| Axis | Score | What a 5 means |")
    lines.append("|---|---|---|")
    for axis in AXIS_ORDER:
        mark = " **<- weakest**" if axis == c.weakest else ""
        lines.append(f"| {axis} | {c.scores[axis]} | {AXES[axis]}{mark} |")
    lines.append("")
    if c.revision_needed():
        lines.append(f"**Revise before building.** {c.weakest} scored "
                     f"{c.scores[c.weakest]}, below 3.")
    else:
        lines.append("Every axis clears the floor; build it.")
    if hist:
        lines.append("")
        lines.append("## Previous builds")
        lines.append("")
        for h in hist:
            shared = similarity(c.as_dict(), h)
            flag = " (repeats the last build on too many axes)" if shared > 3 else ""
            lines.append(f"- {h.get('plan_kind') or 'unlabelled'}: "
                         f"{shared}/6 structural axes shared{flag}")
    if c.note:
        lines += ["", "## Why this score", "", c.note]
    return "\n".join(lines)
