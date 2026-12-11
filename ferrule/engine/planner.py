"""Page planner.

A brief decides what the page should be before any styling happens. The most useful
first question is not "which style" but "what kind of thing is this", because a cafe,
a developer tool and a place to hire people want different pages, and a plan that
ignores the kind produces the generic landing page every model defaults to.

This module turns a brief into a plan: the page type, what leads each screen, how many
sections the page honestly needs, what visual carries it, and which gate ids apply.

The taxonomy follows the observation that the kind of business decides the page, with
credit to the taste skill's `sections.md`. The wording and the plan structure here are
Ferrule's own; no text is copied.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# kind -> how it is recognised in a brief
KINDS = {
    "software": {
        "keywords": ["saas", "app", "software", "platform", "developer", "devtool", "api",
                     "dashboard", "cli", "infrastructure", "tool", "analytics", "ai", "agent"],
        "leads": "the product's own interface, shown working",
        "visual": "a real screen of the product doing its job",
        "sections": ["hero", "proof", "how-it-works", "details", "pricing", "final"],
    },
    "gaming": {
        "keywords": ["game", "gaming", "studio", "player", "multiplayer", "rpg", "arcade"],
        "leads": "the world, at full bleed, with the name set large",
        "visual": "key art of the world, or the name over a photograph of the setting",
        "sections": ["hero", "world", "systems", "media", "release", "final"],
    },
    "hardware": {
        "keywords": ["hardware", "device", "drone", "robot", "keyboard", "camera", "sensor",
                     "gadget", "wearable", "headset"],
        "leads": "the object, whole, at the size it would be held",
        "visual": "a photograph of the object itself",
        "sections": ["hero", "specs", "details", "in-use", "buy", "final"],
    },
    "product": {
        "keywords": ["shop", "store", "buy", "product", "brand", "ecommerce", "furniture",
                     "clothing", "coffee beans", "bike", "chair", "bicycle", "cycle",
                     "furniture", "jewellery", "ceramics", "skateboard"],
        "leads": "the product, photographed, large",
        "visual": "photographs of the product, one per section, never the same view twice",
        "sections": ["hero", "product", "details", "materials", "buy", "final"],
    },
    "service": {
        "keywords": ["agency", "consultancy", "clinic", "law", "firm", "studio", "hire",
                     "service", "freelance", "team", "contractor"],
        "leads": "the work or the people, with the offer stated plainly",
        "visual": "photographs of the work, or the people doing it",
        "sections": ["hero", "work", "approach", "proof", "contact", "final"],
    },
    "place": {
        "keywords": ["cafe", "restaurant", "bar", "bakery", "hotel", "guesthouse", "shop",
                     "florist", "gym", "salon", "venue", "book", "menu", "visit", "local"],
        "leads": "photographs of the place, never an illustration of it",
        "visual": "photographs, one composition per section; the visit block early",
        "sections": ["hero", "visit", "menu", "place", "booking", "final"],
    },
    "editorial": {
        "keywords": ["blog", "magazine", "news", "journal", "publication", "essay", "docs",
                     "documentation", "writing", "research"],
        "leads": "the writing, with the strongest piece first",
        "visual": "type, with images only where they carry information",
        "sections": ["hero", "index", "featured", "about", "subscribe", "final"],
    },
}

# What the visual budget allows. Effects belong to software-like pages, not to a bakery.
VISUAL_BUDGET = {
    "software": {"photographs": "optional", "effects": "one effect allowed", "icons": "real icon set"},
    "gaming": {"photographs": "key art", "effects": "one effect allowed", "icons": "real icon set"},
    "hardware": {"photographs": "required", "effects": "none", "icons": "real icon set"},
    "product": {"photographs": "required", "effects": "none", "icons": "real icon set"},
    "service": {"photographs": "required", "effects": "none", "icons": "real icon set"},
    "place": {"photographs": "required, 8 to 20", "effects": "none", "icons": "real icon set"},
    "editorial": {"photographs": "where informative", "effects": "none", "icons": "rarely"},
}

# Gate ids that matter for each kind, from references/gates.md.
GATES = {
    "place": ["f01", "f03", "f07", "f08", "f13", "r01", "r05"],
    "product": ["f01", "f03", "f08", "f13", "r01", "r06"],
    "service": ["f01", "f03", "f08", "f13", "r01", "r05"],
    "software": ["f01", "f03", "f04", "f07", "f08", "f09", "f12", "r03", "r05", "r06"],
    "gaming": ["f01", "f03", "f08", "f13", "r03", "r11"],
    "hardware": ["f01", "f03", "f08", "f13", "r01", "r04"],
    "editorial": ["f01", "f03", "f08", "r01", "r05", "r06", "r20"],
}


@dataclass
class Plan:
    kind: str
    confidence: float
    page_type: str
    leads: str
    visual: str
    sections: list[str]
    visual_budget: dict
    gates: list[str]
    word_budget: tuple[int, int]
    notes: list[str] = field(default_factory=list)
    alternatives: list[tuple[str, float]] = field(default_factory=list)

    def as_dict(self):
        return {
            "kind": self.kind,
            "confidence": round(self.confidence, 2),
            "page_type": self.page_type,
            "leads": self.leads,
            "visual": self.visual,
            "sections": self.sections,
            "visual_budget": self.visual_budget,
            "gates": self.gates,
            "word_budget": list(self.word_budget),
            "notes": self.notes,
            "alternatives": [{"kind": k, "confidence": round(c, 2)} for k, c in self.alternatives],
        }


# Words per screen by kind: a place says less at once than a software page.
WORDS = {
    "software": (60, 90),
    "gaming": (40, 80),
    "hardware": (50, 80),
    "product": (40, 70),
    "service": (60, 90),
    "place": (30, 60),
    "editorial": (120, 200),
}


def _stem(word: str) -> str:
    """Fold a plural to its singular, conservatively.

    "bicycles" must reach "bicycle" and "cafes" must reach "cafe". Stripping a bare
    trailing "s" does both; stripping "es" after a consonant does neither. The common
    -ies, -ches, -shes, -xes and -sses forms get their own rules, everything else loses
    one "s" and no more.
    """
    w = word.lower()
    if len(w) <= 3:
        return w
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith(("ches", "shes", "xes", "sses")):
        return w[:-2]
    if w.endswith("s") and not w.endswith(("ss", "us", "is")):
        return w[:-1]
    return w


def _tokens(text: str) -> set[str]:
    return {_stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 2}


# Extra stems that mean the same kind of thing to a reader.
SYNONYMS = {
    "bicycle": "bike", "bicyclet": "bike", "cycle": "bike", "cyclet": "bike",
    "bike": "bike", "motorbike": "bike", "motorcycle": "bike", "eatery": "restaurant", "cafe": "cafe",
    "coffee": "cafe", "coffeeshop": "cafe", "lodging": "hotel", "inn": "hotel",
    "consultancy": "consultancy", "attorney": "law", "lawyer": "law",
    "devtool": "developer", "sdk": "developer", "lib": "developer",
    "storefront": "store", "boutique": "store", "apparel": "clothing",
    "furniture": "furniture", "chair": "chair", "sofa": "furniture",
}


def classify(brief: str) -> list[tuple[str, float]]:
    """Score each kind against the brief. Returns sorted (kind, score) pairs."""
    toks = _tokens(brief)
    for t in list(toks):
        if t in SYNONYMS:
            toks.add(SYNONYMS[t])
    scores = {}
    for kind, spec in KINDS.items():
        hits = 0
        for kw in spec["keywords"]:
            parts = {_stem(p) for p in kw.split()}
            if parts <= toks:
                hits += 3 if len(parts) > 1 else 2
            elif {_stem(kw)} & toks:
                hits += 2
            elif any(p in " ".join(toks) for p in parts):
                hits += 1
        scores[kind] = float(hits)
    total = sum(scores.values()) or 1.0
    ranked = sorted(((k, v / total) for k, v in scores.items() if v > 0),
                    key=lambda kv: (-kv[1], kv[0]))
    return ranked or [("software", 0.0)]


def plan(brief: str) -> Plan:
    ranked = classify(brief)
    kind, confidence = ranked[0]
    spec = KINDS[kind]
    page_type = "software" if kind in ("software", "gaming", "hardware") else kind
    notes = []

    if confidence == 0.0:
        notes.append("the brief names no recognisable kind; defaulting to software. "
                     "Say what is being sold and rerun for a real plan")
    if kind == "place":
        notes.append("a place leads with photographs and puts the visit block on the second "
                     "screen; no shader, gradient or looping visual belongs here")
    if kind == "software":
        notes.append("show the product's own interface doing something, not a generic "
                     "dashboard or a diagram of it")
    if len(ranked) > 1 and ranked[1][1] >= 0.25:
        notes.append(f"the brief also reads as {ranked[1][0]}; confirm the kind before building")

    return Plan(
        kind=kind,
        confidence=confidence,
        page_type=page_type,
        leads=spec["leads"],
        visual=spec["visual"],
        sections=list(spec["sections"]),
        visual_budget=dict(VISUAL_BUDGET[kind]),
        gates=list(GATES[kind]),
        word_budget=WORDS[kind],
        notes=notes,
        alternatives=ranked[1:4],
    )


def render_markdown(p: Plan) -> str:
    lines = [
        f"# Page plan: {p.kind}",
        "",
        f"**Confidence:** {p.confidence:.2f}",
        f"**Page type:** `{p.page_type}` (declare it on `<html data-type>` for consistency checks)",
        "",
        "## What leads",
        "",
        f"{p.leads.capitalize()}.",
        "",
        "## Visual",
        "",
        f"{p.visual.capitalize()}.",
        "",
        "| Budget | Value |",
        "|---|---|",
    ]
    for k, v in p.visual_budget.items():
        lines.append(f"| {k} | {v} |")
    lines += [
        "",
        "## Screen order",
        "",
    ]
    for i, s in enumerate(p.sections, 1):
        lines.append(f"{i}. {s}")
    lines += [
        "",
        f"## Word budget",
        "",
        f"{p.word_budget[0]} to {p.word_budget[1]} words on any one screen.",
        "",
        "## Gates that matter here",
        "",
        ", ".join(f"`{g}`" for g in p.gates),
        "",
    ]
    if p.notes:
        lines.append("## Notes")
        lines.append("")
        for n in p.notes:
            lines.append(f"- {n.capitalize()}.")
        lines.append("")
    if p.alternatives:
        lines.append("## Other readings")
        lines.append("")
        for k, c in p.alternatives:
            lines.append(f"- {k} ({c:.2f})")
        lines.append("")
    return "\n".join(lines)
