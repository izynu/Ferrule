#!/usr/bin/env python3
"""Output-quality checks over the eval fixtures.

Runs the gate functions directly against the fixtures in evals/quality.json and asserts
the expected and unexpected findings. This is a checksum on the deterministic layer: it
proves the gates fire on the defects they claim and stay quiet on clean work. It does not
judge whether a design run produced a good page; that needs a model in the loop.

    python3 evals/scores.py
    python3 evals/scores.py --json

Exit codes: 0 clean, 1 mismatch, 2 cannot read a case.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import decide  # noqa: E402


def scan(path: str) -> set[str]:
    """Return the gate ids the mechanical rules raise for one file."""
    findings = []
    rules = decide.AUDIT_RULES
    body = open(path, encoding="utf-8", errors="replace").read()
    if decide.SMOOTH.search(body) and not decide.REDUCED_GUARD.search(body):
        findings.append("r11")
    for line in body.splitlines():
        if decide.POLICY_HINT.search(line):
            continue
        for _name, rule_id, pattern, _msg in rules:
            if __import__("re").search(pattern, line):
                findings.append(rule_id)
    return set(findings)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    path = os.path.join(ROOT, "evals", "quality.json")
    try:
        spec = json.load(open(path, encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Error: cannot read {path}: {exc}")
        return 2

    results = []
    missed = 0
    for case in spec["cases"]:
        fixture = os.path.join(ROOT, case["fixture"])
        if not os.path.exists(fixture):
            print(f"Error: fixture not found: {case['fixture']}")
            return 2
        found = scan(fixture)
        missing = [g for g in case["must_flag"] if g not in found]
        extra = [g for g in case["must_not_flag"] if g in found]
        ok = not missing and not extra
        if not ok:
            missed += 1
        results.append({"id": case["id"], "found": sorted(found), "missing": missing,
                        "unexpected": extra, "passed": ok})

    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for r in results:
            state = "ok  " if r["passed"] else "FAIL"
            print(f"{state} {r['id']}: raised {', '.join(r['found']) or 'nothing'}")
            if r["missing"]:
                print(f"       missed: {', '.join(r['missing'])}")
            if r["unexpected"]:
                print(f"       false positive: {', '.join(r['unexpected'])}")
        print()
        print("fixture gates behave as specified" if not missed else f"{missed} case(s) wrong")
    return 0 if not missed else 1


if __name__ == "__main__":
    sys.exit(main())
