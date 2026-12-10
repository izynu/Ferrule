#!/usr/bin/env python3
"""Trigger eval scorer for the Ferrule skill description.

WHAT THIS IS: a lexical relevance proxy. It tokenizes the skill description and each
eval query, weights terms by inverse document frequency across the query set, and
compares them to a threshold. It finds a description that has drifted away from the
tasks it claims to cover, and it catches over-broad descriptions that match mechanical
edits.

WHAT THIS IS NOT: an accuracy measurement. Real triggering is decided by a model reading
the description against the user's request. No script can reproduce that. Treat this as a
smoke test that runs in CI, and run the real eval in a model session before a release.

Usage:
  python3 evals/run.py                  # score, print precision/recall, exit 1 on regression
  python3 evals/run.py --json           # machine-readable
  python3 evals/run.py --verbose        # per-query decision
  python3 evals/run.py --threshold 0.3  # tune the cutoff
  python3 evals/run.py --help

Exit codes: 0 clean, 1 regression or unmet floor, 2 usage error.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, "skill", "ferrule", "SKILL.md")
EVALS = os.path.join(ROOT, "evals", "trigger.json")

STOP = set("""a an the and or but if then than that this these those to of in on at for with
from by as is are was were be been being it its it's i you we they our your their me my
can could should would will just please some any into over under about after before while
do does did done has have had not no nor so too very more most much many few other such
only own same up down out off again further once here there when where why how all both
each either neither one two three what which who whom whose""".split())


def words(text: str) -> set[str]:
    toks = re.findall(r"[a-z0-9]+(?:[-][a-z0-9]+)?", text.lower())
    out = set()
    for t in toks:
        if t in STOP or len(t) < 2:
            continue
        out.add(t)
        if "-" in t:
            out.update(p for p in t.split("-") if p not in STOP and len(p) > 1)
        if t.endswith("s") and len(t) > 4:
            out.add(t[:-1])
        if t.endswith("ing") and len(t) > 6:
            out.add(t[:-3])
        if t.endswith("ed") and len(t) > 5:
            out.add(t[:-2])
    return out


def description() -> str:
    raw = open(SKILL, encoding="utf-8").read()
    m = re.search(r"^description:\s*(.+?)(?=^\w[\w-]*:|\n---)", raw, re.M | re.S)
    if not m:
        raise SystemExit(f"Error: no description field in {SKILL}")
    return " ".join(m.group(1).split())


def score(desc_tokens: set[str], query_tokens: set[str], idf: dict[str, float]) -> float:
    """Weighted overlap, normalized by the query's own information mass.

    A query term that appears in the description contributes its idf, so rare, specific
    terms (oklch, contrast, drawer) count more than common ones (page, use).
    """
    if not query_tokens:
        return 0.0
    # A verbatim hex value in the query is a strong signal that this is a color task,
    # and no description can enumerate hex values. Credit it as one specific term.
    has_hex = any(t.startswith(("0x",)) or re.fullmatch(r"[0-9a-f]{6}", t) for t in query_tokens)
    mass = sum(idf.get(t, 1.0) for t in query_tokens)
    hit = sum(idf.get(t, 1.0) for t in query_tokens if t in desc_tokens)
    if has_hex and "color" in desc_tokens:
        hit += max(idf.values() or [1.0]) if idf else 1.0
        mass += max(idf.values() or [1.0]) if idf else 1.0
    return hit / mass if mass else 0.0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--threshold", type=float, default=0.30)
    ap.add_argument("--min-recall", type=float, default=0.75)
    ap.add_argument("--min-precision", type=float, default=0.80)
    args = ap.parse_args()

    if args.threshold < 0 or args.threshold > 1:
        print('Error: --threshold must be between 0 and 1.')
        return 2
    try:
        data = json.load(open(EVALS, encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Error: cannot read {EVALS}: {exc}")
        return 2
    queries = data["queries"]
    if len(queries) < 16:
        print(f"Error: expected at least 16 eval queries, found {len(queries)}.")
        return 2

    desc_tokens = words(description())
    qsets = [(q, words(q["query"])) for q in queries]
    n = len(qsets)
    df: dict[str, int] = {}
    for _, toks in qsets:
        for t in toks:
            df[t] = df.get(t, 0) + 1
    idf = {t: math.log((n + 1) / (c + 0.5)) for t, c in df.items()}

    rows = []
    for q, toks in qsets:
        s = score(desc_tokens, toks, idf)
        fired = s >= args.threshold
        correct = fired == bool(q["should_trigger"])
        rows.append({"id": q["id"], "query": q["query"], "score": round(s, 3),
                     "fired": fired, "expected": bool(q["should_trigger"]),
                     "correct": correct})

    tp = sum(1 for r in rows if r["expected"] and r["fired"])
    fp = sum(1 for r in rows if not r["expected"] and r["fired"])
    fn = sum(1 for r in rows if r["expected"] and not r["fired"])
    positives = sum(1 for r in rows if r["expected"])
    negatives = n - positives
    recall = tp / positives if positives else 0.0
    precision = tp / (tp + fp) if (tp + fp) else 1.0
    false_fire = fp / negatives if negatives else 0.0

    description_len = len(description())
    summary = {
        "description_chars": description_len,
        "queries": n,
        "threshold": args.threshold,
        "recall": round(recall, 3),
        "precision": round(precision, 3),
        "false_fire_rate": round(false_fire, 3),
        "passed": recall >= args.min_recall and precision >= args.min_precision and description_len <= 1024,
        "rows": rows,
    }

    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        if args.verbose:
            for r in rows:
                mark = "ok " if r["correct"] else "MISS"
                print(f"{mark} {r['id']:>4} {r['score']:.2f} fired={str(r['fired']):5} "
                      f"want={str(r['expected']):5} {r['query'][:62]}")
            print()
        print(f"description  {description_len} chars (limit 1024)")
        print(f"queries      {n} ({positives} positive, {negatives} negative)")
        print(f"recall       {recall:.2f} (floor {args.min_recall})")
        print(f"precision    {precision:.2f} (floor {args.min_precision})")
        print(f"false fires  {false_fire:.2f} of negatives")
        if not summary["passed"]:
            print()
            print("FAIL: description does not meet the trigger floor (see /tmp and the rows above).")
            for r in rows:
                if not r["correct"]:
                    print(f"  {r['id']}: score {r['score']}, expected trigger={r['expected']}: {r['query']}")
        else:
            print()
            print("pass: description covers the positive set without firing on mechanical edits.")
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
