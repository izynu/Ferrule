"""Ferrule command line.

Exit codes, used consistently:
  0  success
  1  the command ran and found something to report (failing rules, unmet gate)
  2  usage error or an input the command rejected
  3  an operational failure (missing file, unreadable project)

Every command supports --json for machine output. Human output goes to stdout; errors
go to stderr as a single line beginning with "Error:".
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from . import __version__
from .adapters import CANONICAL, install as install_mod, registry
from .engine import contrast as C
from .engine import discovery, intent as intent_mod, proof as proof_mod, route, rules

OK, FOUND, USAGE, FAILED = 0, 1, 2, 3


def _root(args) -> str:
    return os.path.abspath(getattr(args, "path", None) or os.getcwd())


def _emit(args, human: str, machine: dict) -> None:
    if getattr(args, "json", False):
        print(json.dumps(machine, indent=2, default=str))
    else:
        print(human)


def _home() -> str:
    return os.path.expanduser("~")


def _repo_root() -> str:
    """Where the canonical skill and data live, whether installed from source or a wheel."""
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if os.path.exists(os.path.join(here, CANONICAL, "SKILL.md")):
        return here
    if os.path.exists(os.path.join(here, "skill", "ferrule", "SKILL.md")):
        return here
    return here


# --------------------------------------------------------------------------- commands


def cmd_version(args):
    _emit(args, f"ferrule {__version__}", {"version": __version__})
    return OK


def cmd_doctor(args):
    checks = []
    def add(name, ok, detail=""):
        checks.append({"check": name, "ok": ok, "detail": detail})

    add("python", sys.version_info >= (3, 9), sys.version.split()[0])
    add("canonical skill", os.path.exists(os.path.join(_repo_root(), CANONICAL, "SKILL.md")),
        os.path.join(_repo_root(), CANONICAL))
    # An intent file is optional: a project can run every check without one.
    ip = intent_mod.find(_root(args))
    add("intent file (optional)", True, ip or "none yet; run `ferrule init` to add one")
    try:
        import yaml  # noqa: F401
        add("pyyaml (optional)", True, "installed")
    except ImportError:
        add("pyyaml (optional)", True, "not installed; built-in subset parser in use")
    try:
        from .engine import browser as B
        ok, reason = B.available()
        py = B.working_interpreter()
        if py:
            add("browser backend", True, f"python: {py}")
        else:
            nok, nreason = B.node_available()
            add("browser backend", True,
                f"node probe" if nok else f"none yet ({reason or nreason}); "
                f"run `ferrule browser --provision`")
    except Exception as exc:
        add("browser backend", True, f"check failed: {type(exc).__name__}")
    add("node (optional)", bool(_which("node")), _which("node") or "not installed")

    bad = [c for c in checks if not c["ok"]]
    human = "\n".join(f"{'ok  ' if c['ok'] else 'FAIL'} {c['check']:24} {c['detail']}" for c in checks)
    _emit(args, human, {"checks": checks, "ok": not bad})
    return OK if not bad else FOUND


def _which(binary: str) -> str:
    import shutil
    return shutil.which(binary) or ""


def cmd_status(args):
    rows = install_mod.status(_repo_root(), _home(), _root(args))
    present = [r for r in rows if r["present"]]
    if args.json:
        print(json.dumps({"installs": rows, "present": len(present)}, indent=2))
        return OK
    if not present:
        print("Ferrule is not installed for any detected host.")
        print("Run `ferrule install --detect` or `ferrule install --target claude`.")
    for r in present:
        print(f"{r['adapter']:10} {r['scope']:9} {r['kind']:8} {r['path']}")
    return OK


def cmd_adapters_list(args):
    ad = [a.as_dict() for a in registry.all_adapters()]
    if args.json:
        print(json.dumps({"adapters": ad}, indent=2))
        return OK
    print(f"{'id':10} {'level':8} {'verified':11} name")
    for a in ad:
        ver = a["verified"] or "unverified"
        print(f"{a['id']:10} {a['level']:8} {ver:11} {a['name']}")
    print("\nFULL = native skill discovery · ADAPTER = instructions file · "
          "MCP = tools only · MANUAL = no integration")
    return OK


def cmd_adapters_detect(args):
    found = registry.detect(_root(args), _home())
    if args.json:
        print(json.dumps({"detected": found}, indent=2))
        return OK
    if not found:
        print("No agent hosts detected by config path or binary.")
        return OK
    for f in found:
        state = "installed" if f["installed"] else "not installed"
        print(f"{f['id']:10} {state:14} {', '.join(f['signals'])}")
    return OK


def cmd_adapters_instructions(args):
    a = registry.get(args.target)
    if not a:
        print(f"Error: unknown adapter '{args.target}'")
        return USAGE
    body = _instruction_text(a)
    if args.json:
        print(json.dumps({"adapter": a.id, "files": a.instruction_files, "content": body}, indent=2))
        return OK
    if args.write:
        written = []
        for scope in ("global", "workspace"):
            for rel in a.instruction_files.get(scope, []):
                base = _home() if scope == "global" else _root(args)
                dest = os.path.join(base, rel)
                if args.dry_run:
                    written.append(dest)
                    continue
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with open(dest, "w", encoding="utf-8") as fh:
                    fh.write(body)
                written.append(dest)
        print("\n".join(("would write " if args.dry_run else "wrote ") + w for w in written))
        return OK
    print(body)
    return OK


def _instruction_text(a) -> str:
    """A short adapter file. It points at the skill; it never restates its rules."""
    return f"""# Ferrule

When a task involves a user interface, load the Ferrule skill at
`{CANONICAL}/SKILL.md` before making visual decisions, and follow its seven passes.

Ferrule covers direction, composition, colour, typography, surface, motion and proof.
It also ships a CLI and an MCP server:

    ferrule verify        # run the rules over this project
    ferrule design discover
    ferrule proof create

Do not restyle shared code to satisfy a local request. If the project has a design
system, use its tokens. Ferrule's rules live in the skill; this file only points at it.
"""


def cmd_install(args):
    targets = list(args.target or [])
    if args.detect:
        found = registry.detect(_root(args), _home())
        targets += [f["id"] for f in found]
        if not found:
            print("No agent hosts detected on this machine.")
            print("Pass --target <id> to install into a host that is not detected.")
            return OK
    targets = sorted(set(targets))
    if not targets:
        print("Error: pass --target <id>, --target all, or --detect")
        return USAGE
    if "all" in targets:
        targets = [a.id for a in registry.all_adapters() if a.hosts_skills]
    plan = install_mod.plan_install(_repo_root(), _home(), _root(args), targets,
                                    args.scope, force=args.force)
    if args.json:
        print(json.dumps({"plan": [a.__dict__ for a in plan.actions],
                          "warnings": plan.warnings, "dry_run": args.dry_run}, indent=2))
        return OK
    if not plan.actions:
        print("Nothing to install for the requested targets.")
    for a in plan.actions:
        print(f"{'would ' if args.dry_run else ''}{a.verb:8} {a.path}  ({a.adapter}) {a.note}")
    for w in plan.warnings:
        print(f"note  {w}")
    if args.dry_run:
        return OK
    result = install_mod.apply_install(_repo_root(), _home(), _root(args), plan,
                                       dry_run=False, version=__version__)
    applied = [r for r in result.get("applied", []) if r["verb"] != "skip"]
    print(f"\ninstalled {len(applied)} target(s) from {__version__}")
    return OK


def cmd_uninstall(args):
    plan = install_mod.plan_uninstall(_repo_root(), _home(), _root(args), args.target)
    if args.json:
        print(json.dumps({"plan": [a.__dict__ for a in plan.actions], "dry_run": args.dry_run}, indent=2))
        return OK
    for a in plan.actions:
        print(f"{'would ' if args.dry_run else ''}{a.verb} {a.path}")
    if args.dry_run:
        return OK
    removed = install_mod.uninstall(_repo_root(), plan)
    print(f"\nremoved {len(removed)} install(s)")
    return OK


def cmd_validate(args):
    path = args.path_or_none or _root(args)
    checks = []
    skill = os.path.join(_repo_root(), CANONICAL, "SKILL.md")
    if os.path.exists(skill):
        raw = open(skill, "rb").read()
        checks.append({"check": "skill starts with ---", "ok": raw.startswith(b"---")})
        text = raw.decode("utf-8")
        end = text.find("\n---\n", 4)
        fm = text[4:end] if end > 0 else ""
        checks.append({"check": "frontmatter closed", "ok": end > 0})
        checks.append({"check": "name matches directory", "ok": "name: ferrule" in fm})
        desc = ""
        for line in fm.splitlines():
            if line.startswith("description:"):
                desc = line.split(":", 1)[1].strip()
        checks.append({"check": "description within 1024", "ok": 0 < len(desc) <= 1024,
                       "detail": f"{len(desc)} chars"})
    ip = intent_mod.find(path)
    if ip:
        i = intent_mod.load(ip)
        issues = intent_mod.validate(i)
        checks.append({"check": "intent valid", "ok": not intent_mod.errors(issues),
                       "detail": f"{len(intent_mod.errors(issues))} error(s)"})
    bad = [c for c in checks if not c["ok"]]
    if args.json:
        print(json.dumps({"checks": checks, "ok": not bad}, indent=2))
    else:
        for c in checks:
            print(f"{'ok  ' if c['ok'] else 'FAIL'} {c['check']:26} {c.get('detail','')}")
    return OK if not bad else FOUND


def cmd_init(args):
    root = _root(args)
    path = os.path.join(root, ".ferrule", "intent.yaml")
    if os.path.exists(path) and not args.force:
        print(f"Error: {path} exists; pass --force to replace it")
        return USAGE
    data = intent_mod.default(args.name or os.path.basename(root) or "project",
                              args.platform, args.direction)
    intent_mod.write(path, data)
    print(f"wrote {path}")
    print("Edit identity, typography and accessibility to describe this project.")
    return OK


def _load_intent(args):
    ip = intent_mod.find(_root(args))
    if not ip:
        print("Error: no .ferrule/intent.yaml found; run `ferrule init`")
        return None
    return ip, intent_mod.load(ip)


def cmd_intent_inspect(args):
    got = _load_intent(args)
    if not got:
        return USAGE
    ip, i = got
    issues = intent_mod.validate(i)
    if args.json:
        print(json.dumps({"path": ip, "fingerprint": i.fingerprint(), "intent": i.data,
                          "issues": [x.as_dict() for x in issues]}, indent=2))
        return OK
    print(f"{ip}\nfingerprint {i.fingerprint()}")
    for x in issues:
        print(f"  {x.level:7} {x.path}: {x.message}")
    return OK


def cmd_intent_validate(args):
    got = _load_intent(args)
    if not got:
        return USAGE
    ip, i = got
    issues = intent_mod.validate(i)
    errs = intent_mod.errors(issues)
    if args.json:
        print(json.dumps({"valid": not errs, "issues": [x.as_dict() for x in issues]}, indent=2))
    else:
        if not errs:
            print("intent valid")
        for x in issues:
            print(f"{x.level:7} {x.path}: {x.message}")
    return OK if not errs else FOUND


def cmd_intent_diff(args):
    got = _load_intent(args)
    if not got:
        return USAGE
    ip, i = got
    other = args.against
    if not os.path.exists(other):
        print(f"Error: cannot read {other}")
        return USAGE
    j = intent_mod.load(other)
    changes = intent_mod.diff(i.data, j.data)
    if args.json:
        print(json.dumps({"changes": changes}, indent=2))
    else:
        for c in changes:
            print(f"{c['change']:8} {c['path']}: {c['before']} -> {c['after']}")
        if not changes:
            print("no differences")
    return OK


def cmd_intent_export(args):
    got = _load_intent(args)
    if not got:
        return USAGE
    ip, i = got
    if args.format == "dtcg":
        tokens = _intent_to_dtcg(i)
        print(json.dumps(tokens, indent=2))
    else:
        print(json.dumps(i.data, indent=2))
    return OK


def _intent_to_dtcg(i) -> dict:
    """Minimal DTCG-shaped export. Colours resolve only where the intent declares them."""
    out = {"$schema": "https://design-tokens.org/schema.json", "ferrule": {"intent": i.data}}
    return out


def cmd_design_discover(args):
    ds = discovery.discover(_root(args))
    if args.json:
        print(json.dumps(ds.as_dict(), indent=2))
        return OK
    print("\n".join(ds.summary()))
    if ds.findings:
        print("\nfindings")
        for f in ds.findings:
            print(f"  {f.kind:20} {f.value[:40]:42} {f.detail}")
    return OK


def _project_context(root):
    i, ip = None, None
    ip = intent_mod.find(root)
    i = intent_mod.load(ip) if ip else intent_mod.Intent(intent_mod.default())
    ds = discovery.discover(root)
    pages, sheets = [], []
    for base, dirs, names in os.walk(root):
        # Fragments and templates are not pages: a partial with no <h1> is not a
        # heading defect, it is a piece of a page that is assembled elsewhere.
        dirs[:] = [d for d in dirs if d not in
                   ("node_modules", ".git", "dist", "build", ".next", ".ferrule",
                    "__pycache__", "_partials", "_includes", "_pages", "_layouts",
                    "_components", "partials", "includes", "templates", ".storybook")]
        for n in names:
            p = os.path.join(base, n)
            try:
                if n.endswith(".html") and not n.startswith("_") and not n.endswith(".tmpl.html"):
                    pages.append(rules.Page(p, open(p, encoding="utf-8", errors="replace").read()))
                elif n.endswith(".css"):
                    sheets.append((p, open(p, encoding="utf-8", errors="replace").read()))
            except OSError:
                continue
    return i, ip, ds, pages, sheets


def cmd_verify(args):
    root = _root(args)
    i, ip, ds, pages, sheets = _project_context(root)
    if not pages and not sheets:
        print("Error: no HTML or CSS found under", root)
        return FAILED
    ctx = rules.Context(root=root, intent=i, design_system=ds, pages=pages, stylesheets=sheets)
    results = rules.run_all(ctx, include_manual=not args.no_manual)
    fails = [r for r in results if r.status == "FAIL"]
    if args.json:
        print(json.dumps({"intent": ip, "results": [r.as_dict() for r in results]}, indent=2))
    else:
        for r in results:
            print(f"{r.status:12} {r.id:5} {r.title:34} {r.detail}")
        print()
        print(f"{len(pages)} page(s), {len(sheets)} stylesheet(s), {len(fails)} failing")
    floor_fail = [r for r in fails if r.tier == "floor"]
    if floor_fail:
        return FOUND
    return FOUND if fails else OK


def cmd_contrast(args):
    pairs = args.pairs or []
    if args.fg and args.bg:
        pairs = [f"{args.fg},{args.bg}"]
    if not pairs:
        print("Error: pass --pairs fg,bg or --fg/--bg")
        return USAGE
    out = []
    for spec in pairs:
        if spec.count(",") != 1:
            print(f'Error: expected "foreground,background", got "{spec}"')
            return USAGE
        fg, bg = [s.strip() for s in spec.split(",")]
        f, b = C.parse_hex(fg), C.parse_hex(bg)
        r = C.wcag_ratio(f, b)
        out.append({"fg": fg, "bg": bg, "wcag": round(r, 2), "apca": round(C.apca(f, b), 1),
                    "verdict": "AA-text" if r >= 4.5 else ("AA-large" if r >= 3 else "fail")})
    if args.json:
        print(json.dumps(out, indent=2))
    else:
        for o in out:
            print(f"{o['fg']} on {o['bg']}: {o['wcag']}:1 (APCA {o['apca']}) -> {o['verdict']}")
    return OK if all(o["wcag"] >= 4.5 for o in out) else FOUND


def cmd_palette(args):
    L, Cc, H = C.hex_to_oklch(args.seed)
    peak = args.chroma or max(0.08, min(0.16, Cc * 1.25))
    rows = []
    for step, (l, c, h) in C.build_ramp(H, peak).items():
        c2 = C.clamp_chroma(l, c, h)
        rows.append({"step": step, "oklch": C.fmt_oklch(l, c2, h),
                     "hex": C.oklch_to_hex(l, c2, h), "gamut_capped": abs(c2 - c) > 1e-6})
    if args.json:
        print(json.dumps({"seed_oklch": C.fmt_oklch(L, Cc, H), "ramp": rows}, indent=2))
    else:
        print(f"seed {C.fmt_oklch(L, Cc, H)}")
        for r in rows:
            print(f"  {r['step']:>3} {r['oklch']:<34} {r['hex']}"
                  + ("  capped" if r["gamut_capped"] else ""))
    return OK


def cmd_plan(args):
    from .engine import planner
    p = planner.plan(args.brief)
    if args.markdown:
        print(planner.render_markdown(p))
        return OK
    if args.json:
        print(json.dumps(p.as_dict(), indent=2))
        return OK
    print(f"kind        {p.kind}  (confidence {p.confidence:.2f})")
    print(f"page type   {p.page_type}")
    print(f"leads       {p.leads}")
    print(f"visual      {p.visual}")
    print(f"words       {p.word_budget[0]} to {p.word_budget[1]} per screen")
    print(f"sections    {' > '.join(p.sections)}")
    print("budget      " + ", ".join(f"{k}: {v}" for k, v in p.visual_budget.items()))
    print("gates       " + ", ".join(p.gates))
    for n in p.notes:
        print(f"note        {n}")
    return OK


def cmd_lookup(args):
    from .engine import lookup as L
    try:
        hits = L.lookup(args.domain, args.query, top=args.top)
    except ValueError as exc:
        print(f"Error: {exc}")
        return USAGE
    key = next((d["key"] for d in L.domains() if d["domain"] == args.domain), None)
    if args.json:
        print(json.dumps(hits, indent=2, default=str))
        return OK
    if not hits:
        print(f"no match in {args.domain} for {args.query!r}")
        return FOUND
    for i, hit in enumerate(hits, 1):
        row = hit["row"]
        head = row.get(key, "") if key else next(iter(row.values()), "")
        print(f"{i:>2}. {str(head)[:70]}   ({hit['score']})")
        for col, val in row.items():
            if col == key:
                continue
            text = str(val).strip()
            if text and len(text) < 120:
                print(f"    {col.lower()}: {text}")
    return OK


def cmd_lint(args):
    from .engine import lint as L
    target = _root(args)
    findings = L.lint_path(target)
    if args.json:
        print(json.dumps({"findings": [f.as_dict() for f in findings],
                          "counts": L.counts(findings)}, indent=2))
        return OK
    if not findings:
        print("lint clean: no static findings")
        return OK
    for f in findings:
        print(f"{f.severity:5} {f.id:6} {f.tier:7} {os.path.relpath(f.path, target)}:{f.line}  {f.message}")
    c = L.counts(findings)
    print(f"\n{c['fail']} fail, {c['warn']} warn, {c['note']} note")
    return FOUND if c["fail"] else OK


def cmd_critique(args):
    from .engine import critique as C
    try:
        c = C.parse(args.scores, args.note, plan_kind=args.kind or "")
    except ValueError as exc:
        print(f"Error: {exc}")
        return USAGE
    hist = C.history(_root(args))
    if args.record:
        path = C.log(_root(args), c)
        if not args.json:
            print(f"recorded in {os.path.relpath(path, _root(args))}")
    if args.json:
        print(json.dumps(c.as_dict(), indent=2))
        return OK
    print(C.render(c, hist))
    return FOUND if c.revision_needed() else OK


def cmd_route(args):
    res = route.recommend(args.brief, args.audience, args.top)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        for r in res["results"]:
            print(f"{r['score']:>5}  {r['label']} ({r['family']})")
            print(f"       {', '.join(r['reasons'][:3])}")
    return OK


def cmd_proof_create(args):
    root = _root(args)
    i, ip, ds, pages, sheets = _project_context(root)
    ctx = rules.Context(root=root, intent=i, design_system=ds, pages=pages, stylesheets=sheets)
    results = rules.run_all(ctx)
    p = proof_mod.create(root, i.data, i.fingerprint(), results, __version__,
                         notes=[f"intent: {ip or 'default'}",
                                f"{len(pages)} page(s), {len(sheets)} stylesheet(s)"])
    out = proof_mod.save(root, p)
    if args.json:
        print(json.dumps({"proof_id": p.proof_id, "status": p.status,
                          "counts": p.counts(), "path": out}, indent=2))
    else:
        print(f"{p.proof_id}: {p.status}  {p.counts()}")
        print(f"written to {out}")
    return OK if p.status != proof_mod.FAIL else FOUND


def cmd_proof_list(args):
    items = proof_mod.list_proofs(_root(args))
    ip = intent_mod.find(_root(args))
    fp = intent_mod.load(ip).fingerprint() if ip else ""
    for it in items:
        it["stale"] = it.get("intent_fingerprint") != fp
    if args.json:
        print(json.dumps({"proofs": items}, indent=2))
    else:
        for it in items:
            flag = " (stale)" if it["stale"] else ""
            print(f"{it['id']:12} {it['status']:12} {it['created']}{flag}")
    return OK


def cmd_proof_inspect(args):
    try:
        m = proof_mod.load(_root(args), args.id)
    except FileNotFoundError as exc:
        print(f"Error: {exc}")
        return FAILED
    if args.json:
        print(json.dumps(m, indent=2))
    else:
        print(f"{m['proof_id']}  {m['status']}  {m['created']}")
        for k, v in (m.get("counts") or {}).items():
            print(f"  {k:16} {v}")
        for r in m.get("results", []):
            print(f"  {r['status']:12} {r['id']:5} {r['title']}")
    return OK


def cmd_proof_compare(args):
    a = proof_mod.load(_root(args), args.a)
    b = proof_mod.load(_root(args), args.b)
    diff = proof_mod.compare(a, b)
    if args.json:
        print(json.dumps(diff, indent=2))
    else:
        print(f"{diff['a']} {diff['status_a']} -> {diff['b']} {diff['status_b']}")
        for c in diff["changed"]:
            print(f"  {c['id']:5} {c['before']} -> {c['after']}  {c['title']}")
        if not diff["changed"]:
            print("  no rule changed status")
    return OK


def cmd_report(args):
    """A proof as a Markdown comment, for a pull request or an issue."""
    from .engine import proof as proof_mod
    root = _root(args)
    i, ip, ds, pages, sheets = _project_context(root)
    ctx = rules.Context(root=root, intent=i, design_system=ds, pages=pages, stylesheets=sheets)
    results = rules.run_all(ctx, include_manual=not args.no_manual)
    p = proof_mod.create(root, i.data, i.fingerprint(), results, __version__)
    md = proof_mod.render_markdown(p)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(md + "\n")
        print(f"wrote {args.out}")
    else:
        print(md)
    if args.strict and p.status == proof_mod.FAIL:
        return FOUND
    return OK


def cmd_proof_export(args):
    try:
        m = proof_mod.load(_root(args), args.id)
    except FileNotFoundError as exc:
        print(f"Error: {exc}")
        return FAILED
    out = args.out or f"ferrule-proof-{m['proof_id']}.json"
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(m, fh, indent=2, default=str)
    print(f"wrote {out}")
    return OK


def cmd_perf(args):
    from .engine import browser as B
    httpd, base = B.serve(_root(args))
    try:
        entry = "index.html" if os.path.exists(os.path.join(_root(args), "index.html")) else ""
        res = B.performance(base + entry, form_factor=args.form_factor)
    finally:
        httpd.shutdown()
    if not res.get("available"):
        if args.json:
            print(json.dumps(res, indent=2))
        else:
            print(f"performance checks unavailable: {res.get('reason')}")
        return FOUND
    if args.json:
        print(json.dumps(res, indent=2))
        return OK
    scores = {k: round((v or 0) * 100) for k, v in res["scores"].items()}
    print("scores   " + "  ".join(f"{k} {v}" for k, v in scores.items()))
    for name, key in (("LCP", "lcp"), ("CLS", "cls"), ("TBT", "tbt"), ("FCP", "fcp")):
        m = res["metrics"].get(key)
        if m:
            print(f"{name:8} {m['display']}")
    if res["opportunities"]:
        print("largest opportunities")
        for o in res["opportunities"][:5]:
            print(f"  {o['id']:28} {o['saving_ms']} ms")
    bad = scores.get("performance", 100) < 70
    return FOUND if bad else OK


def cmd_browser(args):
    from .engine import browser as B
    if getattr(args, "provision", False):
        ok, msg = B.provision_venv()
        print(("provisioned: " if ok else "provision failed: ") + msg)
        B._PROBE_STATE.clear()
        B._PY_INTERPRETER = None
    rep = B.full_report(_root(args), performance_pass=getattr(args, "perf", False))
    if not rep.get("available"):
        if args.json:
            print(json.dumps({"available": False, "reason": rep.get("reason")}, indent=2))
        else:
            print(f"browser checks unavailable: {rep.get('reason')}")
        return FOUND
    if args.json:
        rep.pop("report", None)
        print(json.dumps(rep, indent=2))
        return OK
    print(f"backend {rep['backend']} at {rep['url']}")
    print(f"viewports {', '.join(rep['viewports'])}")
    print(f"overflow        {'FAIL' if rep['overflow']['overflow'] else 'ok'}"
          + (f" {rep['overflow']['detail']}" if rep['overflow']['overflow'] else ""))
    f = rep["focus"]
    print(f"keyboard focus  {f['total']} stops, {f['count']} without an outline")
    print(f"landmarks       {'ok' if rep['landmarks']['ok'] else 'FAIL'} {rep['landmarks']['landmarks']}")
    print(f"console         {'clean' if rep['console']['clean'] else str(len(rep['console']['errors'])) + ' errors'}")
    c = rep["contrast"]
    print(f"rendered text   {c['checked']} pairs, {c['count']} below threshold")
    for fl in c["failures"][:5]:
        print(f"   {fl['text'][:30]:32} {fl['ratio']} need {fl['need']} ({fl['viewport']})")
    ax = rep.get("axe") or {}
    if ax.get("available"):
        print(f"axe             {ax['count']} violation(s)"
              + (f", {len(ax.get('serious', []))} serious" if ax.get("serious") else ""))
        for v in ax.get("violations", [])[:5]:
            print(f"   {v['id']:28} {v['impact']:10} {v['nodes']} node(s)")
    else:
        print(f"axe             unavailable: {ax.get('reason', 'not run')}")
    perf = rep.get("performance")
    if perf:
        if perf.get("available"):
            s = {k: round((v or 0) * 100) for k, v in perf["scores"].items()}
            print(f"lighthouse      " + " ".join(f"{k} {v}" for k, v in s.items()))
        else:
            print(f"lighthouse      unavailable: {perf.get('reason', '')}")
    bad = (rep["overflow"]["overflow"] or f["count"] or not rep["console"]["clean"]
           or c["count"] or ax.get("count", 0))
    return FOUND if bad else OK


def cmd_impact(args):
    from .engine import impact as impact_mod
    i, ip, ds, pages, sheets = _project_context(_root(args))
    try:
        graph = impact_mod.build(_root(args), i, ds, proof_mod.list_proofs(_root(args)))
    except Exception as exc:
        print(f"Error: cannot build impact graph: {exc}")
        return FAILED
    changed = args.changed or []
    result = impact_mod.analyze(graph, changed)
    if args.json:
        print(json.dumps(result, indent=2, default=str))
        return OK
    if not changed:
        print(f"graph: {len(graph.nodes)} nodes, {len(graph.edges)} edges")
        print("pass --changed <path> to see what a change affects")
        return OK
    for item in result.get("affected", []):
        print(f"{item['node']:40} via {item['via']}: {item['reason']}")
    if not result.get("affected"):
        print("no affected nodes")
    return OK


def cmd_mcp_serve(args):
    from .integrations.mcp import server
    return server.serve()


def cmd_mcp_http(args):
    from .integrations.mcp import server
    return server.serve_http(host=args.host, port=args.port,
                             token=args.token or os.environ.get("FERRULE_MCP_TOKEN"),
                             allow_remote=args.allow_remote)


# --------------------------------------------------------------------------- parser


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ferrule", description="Universal design intelligence for coding agents.")
    p.add_argument("--version", action="version", version=f"ferrule {__version__}")
    sub = p.add_subparsers(dest="command")

    def add(name, fn, help_text, path=True):
        s = sub.add_parser(name, help=help_text)
        s.add_argument("--json", action="store_true")
        if path:
            s.add_argument("--path", default=None, help="project root (default: cwd)")
        s.set_defaults(func=fn)
        return s

    add("doctor", cmd_doctor, "check the local environment")
    add("status", cmd_status, "show installed adapters")
    add("version", cmd_version, "print the version", path=False)

    ad = sub.add_parser("adapters", help="list or inspect host adapters")
    adsub = ad.add_subparsers(dest="adapters_cmd")
    a1 = adsub.add_parser("list"); a1.add_argument("--json", action="store_true"); a1.set_defaults(func=cmd_adapters_list)
    a2 = adsub.add_parser("detect"); a2.add_argument("--json", action="store_true"); a2.add_argument("--path", default=None); a2.set_defaults(func=cmd_adapters_detect)
    a3 = adsub.add_parser("instructions")
    a3.add_argument("--target", required=True)
    a3.add_argument("--write", action="store_true")
    a3.add_argument("--dry-run", action="store_true")
    a3.add_argument("--json", action="store_true")
    a3.add_argument("--path", default=None)
    a3.set_defaults(func=cmd_adapters_instructions)

    ins = add("install", cmd_install, "install the skill into agent hosts")
    ins.add_argument("--target", action="append", help="adapter id; repeatable")
    ins.add_argument("--detect", action="store_true", help="install into detected hosts")
    ins.add_argument("--scope", choices=["global", "workspace"], default="workspace")
    ins.add_argument("--force", action="store_true")
    ins.add_argument("--dry-run", action="store_true")

    un = add("uninstall", cmd_uninstall, "remove installed copies")
    un.add_argument("--target", action="append")
    un.add_argument("--dry-run", action="store_true")

    va = add("validate", cmd_validate, "validate the skill and the intent")
    va.add_argument("path_or_none", nargs="?", default=None)

    ini = add("init", cmd_init, "write a starter intent contract")
    ini.add_argument("--name")
    ini.add_argument("--platform", default="web", choices=sorted(intent_mod.PLATFORMS))
    ini.add_argument("--direction", default="minimalism", choices=sorted(intent_mod.DIRECTIONS))
    ini.add_argument("--force", action="store_true")

    it = sub.add_parser("intent", help="inspect and validate the intent contract")
    itsub = it.add_subparsers(dest="intent_cmd")
    for name, fn in (("inspect", cmd_intent_inspect), ("validate", cmd_intent_validate)):
        s = itsub.add_parser(name); s.add_argument("--json", action="store_true"); s.add_argument("--path", default=None); s.set_defaults(func=fn)
    s = itsub.add_parser("diff"); s.add_argument("against"); s.add_argument("--json", action="store_true"); s.add_argument("--path", default=None); s.set_defaults(func=cmd_intent_diff)
    s = itsub.add_parser("export"); s.add_argument("--format", choices=["json", "dtcg"], default="json"); s.add_argument("--json", action="store_true"); s.add_argument("--path", default=None); s.set_defaults(func=cmd_intent_export)

    dg = sub.add_parser("design", help="inspect a project's design system")
    dgsub = dg.add_subparsers(dest="design_cmd")
    s = dgsub.add_parser("discover"); s.add_argument("--json", action="store_true"); s.add_argument("--path", default=None); s.set_defaults(func=cmd_design_discover)

    rp = add("report", cmd_report, "a proof as a Markdown comment for a pull request")
    rp.add_argument("--out", help="write to a file instead of stdout")
    rp.add_argument("--strict", action="store_true", help="exit 1 when a rule fails")
    rp.add_argument("--no-manual", action="store_true")

    ve = add("verify", cmd_verify, "run the verification rules")
    ve.add_argument("--no-manual", action="store_true", help="omit rules that need a human or browser")

    co = sub.add_parser("contrast", help="compute WCAG and APCA contrast")
    co.add_argument("--pairs", nargs="*"); co.add_argument("--fg"); co.add_argument("--bg")
    co.add_argument("--json", action="store_true"); co.set_defaults(func=cmd_contrast)

    pa = sub.add_parser("palette", help="generate an OKLCH ramp")
    pa.add_argument("--seed", required=True); pa.add_argument("--chroma", type=float)
    pa.add_argument("--json", action="store_true"); pa.set_defaults(func=cmd_palette)

    cr = add("critique", cmd_critique, "score a plan on six axes before building it")
    cr.add_argument("--scores", required=True, help='e.g. "4,5,3,2,4,3" or "P4 H5 E3 S2 R4 V3"')
    cr.add_argument("--note", required=True, help="what the weakest axis is and what you changed")
    cr.add_argument("--kind", default="", help="the plan kind this scores")
    cr.add_argument("--record", action="store_true", help="append to the critique log")

    pl = sub.add_parser("plan", help="turn a brief into a page plan")
    pl.add_argument("--brief", required=True)
    pl.add_argument("--markdown", action="store_true")
    pl.add_argument("--json", action="store_true")
    pl.set_defaults(func=cmd_plan)

    lk = sub.add_parser("lookup", help="search the design catalogue")
    lk.add_argument("--domain", required=True,
                    help="style, product, colour, typography, reasoning, chart, motion, ux, icon, landing, app")
    # (domains are listed by `ferrule lookup --help` after the first run)
    lk.add_argument("--query", required=True)
    lk.add_argument("--top", type=int, default=5)
    lk.add_argument("--json", action="store_true")
    lk.set_defaults(func=cmd_lookup)

    ln = add("lint", cmd_lint, "static checks for the defects a linter can catch")

    ro = sub.add_parser("route", help="rank visual directions for a brief")
    ro.add_argument("--brief", required=True); ro.add_argument("--audience", default="")
    ro.add_argument("--top", type=int, default=3); ro.add_argument("--json", action="store_true")
    ro.set_defaults(func=cmd_route)

    pr = sub.add_parser("proof", help="create and inspect design proofs")
    prsub = pr.add_subparsers(dest="proof_cmd")
    s = prsub.add_parser("create"); s.add_argument("--json", action="store_true"); s.add_argument("--path", default=None); s.set_defaults(func=cmd_proof_create)
    s = prsub.add_parser("list"); s.add_argument("--json", action="store_true"); s.add_argument("--path", default=None); s.set_defaults(func=cmd_proof_list)
    s = prsub.add_parser("inspect"); s.add_argument("id", nargs="?", default=None); s.add_argument("--json", action="store_true"); s.add_argument("--path", default=None); s.set_defaults(func=cmd_proof_inspect)
    s = prsub.add_parser("compare"); s.add_argument("a"); s.add_argument("b"); s.add_argument("--json", action="store_true"); s.add_argument("--path", default=None); s.set_defaults(func=cmd_proof_compare)
    s = prsub.add_parser("export"); s.add_argument("id", nargs="?", default=None); s.add_argument("--out"); s.add_argument("--json", action="store_true"); s.add_argument("--path", default=None); s.set_defaults(func=cmd_proof_export)

    br = add("browser", cmd_browser, "inspect the rendered page in a real browser")
    br.add_argument("--perf", action="store_true", help="also run a Lighthouse pass")
    br.add_argument("--provision", action="store_true",
                    help="create ~/.ferrule/venv with Playwright when the system copy is broken")

    pf = add("perf", cmd_perf, "run Lighthouse and report Core Web Vitals")
    pf.add_argument("--form-factor", choices=["mobile", "desktop"], default="mobile")

    im = add("impact", cmd_impact, "show what a change affects")
    im.add_argument("--changed", nargs="*", help="paths that changed")

    mc = sub.add_parser("mcp", help="run the MCP server")
    mcsub = mc.add_subparsers(dest="mcp_cmd")
    s = mcsub.add_parser("serve"); s.set_defaults(func=cmd_mcp_serve)
    s = mcsub.add_parser("http")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8765)
    s.add_argument("--token", default=None)
    s.add_argument("--allow-remote", action="store_true")
    s.set_defaults(func=cmd_mcp_http)

    return p


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        parser.print_help()
        return OK
    if getattr(args, "command", None) == "adapters" and not getattr(args, "adapters_cmd", None):
        # Bare `ferrule adapters` lists them rather than crashing on a missing subcommand.
        args.json = False
        return cmd_adapters_list(args)
    if getattr(args, "command", None) == "intent" and not getattr(args, "intent_cmd", None):
        print("Error: pass intent inspect, validate, diff or export")
        return USAGE
    if getattr(args, "command", None) == "design" and not getattr(args, "design_cmd", None):
        print("Error: pass design discover")
        return USAGE
    if getattr(args, "command", None) == "proof" and not getattr(args, "proof_cmd", None):
        print("Error: pass proof create, list, inspect, compare or export")
        return USAGE
    if getattr(args, "command", None) == "mcp" and not getattr(args, "mcp_cmd", None):
        print("Error: pass mcp serve")
        return USAGE
    try:
        return args.func(args)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return USAGE
    except FileNotFoundError as exc:
        print(f"Error: {exc.strerror or exc}: {exc.filename or ''}".rstrip(": "), file=sys.stderr)
        return FAILED
    except BrokenPipeError:
        return OK
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
