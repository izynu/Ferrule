"""Direction recommendation.

Ranking is lexical over the brief and audience, weighted so a named direction,
a matched keyword and an audience fit all count, with patterns and paradigms ranked
below styles because they compose rather than lead. The scoring is intentionally
simple and inspectable: every point a direction receives is recorded as a reason.
"""

from __future__ import annotations

import json
import os
import re

_DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "routes.json")
with open(_DATA, encoding="utf-8") as _fh:
    ROUTES = json.load(_fh)["routes"]
INDEX = {r["id"]: r for r in ROUTES}


def recommend(brief: str, audience: str = "", top: int = 3, max_materials=None) -> dict:
    words = set(re.findall(r"[a-z-]+", (brief + " " + audience).lower()))
    scored = []
    for r in ROUTES:
        score = 0.0
        reasons = []
        if r["id"].replace("-", " ") in brief.lower() or r["id"] in brief.lower():
            score += 3.0
            reasons.append("named in the brief")
        for kw in r.get("keywords", []):
            if kw in words:
                score += 2.0
                reasons.append(f'brief mentions "{kw}"')
        for a in r.get("audiences", []):
            if a in audience.lower() or a in words:
                score += 1.5
                reasons.append(f"audience fit: {a}")
        if r["family"] in ("layout-pattern", "interaction-paradigm"):
            score -= 0.5
            reasons.append("composes with a style rather than leading")
        if max_materials is not None and r.get("materials", 0) > max_materials:
            continue
        scored.append((score, r, reasons))
    scored.sort(key=lambda x: (-x[0], x[1]["id"]))
    out = []
    for score, r, reasons in scored[:top]:
        out.append({
            "id": r["id"], "label": r["label"], "family": r["family"],
            "score": round(score, 2), "reasons": reasons or ["no keyword match; ranked by default order"],
            "use_when": r["use_when"], "avoid_when": r["avoid_when"],
        })
    return {"query": {"brief": brief, "audience": audience}, "results": out}
