"""Design proof passport.

A proof records what was checked, against which intent, in which environment, with
which measurements, and with what status. It exists so a later reader can tell a
verified claim from a confident one, and so a change to the intent can mark the proof
stale instead of leaving it looking current.

Layout:
    .ferrule/proofs/<id>/
        manifest.json        index of files and statuses
        intent.json          the intent the proof was checked against
        results.json         every rule result
        environment.json     OS, python, browser, viewport
        report.html          human-readable
        screenshots/         optional visual evidence
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
import sys
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone

PROOF_DIR = os.path.join(".ferrule", "proofs")
PASS = "PASS"
FAIL = "FAIL"
UNVERIFIED = "UNVERIFIED"
SKIPPED = "SKIPPED"
NOT_APPLICABLE = "NOT_APPLICABLE"
STALE = "STALE"
ALL_STATUSES = (PASS, FAIL, UNVERIFIED, SKIPPED, NOT_APPLICABLE, STALE)


@dataclass
class RuleResult:
    id: str
    title: str
    status: str
    tier: str = "reflex"
    detail: str = ""
    measured: dict = field(default_factory=dict)
    evidence: list[str] = field(default_factory=list)

    def as_dict(self):
        return asdict(self)


@dataclass
class Proof:
    proof_id: str
    created: str
    ferrule_version: str
    intent_fingerprint: str
    intent: dict
    environment: dict
    results: list[RuleResult]
    git_commit: str = ""
    screenshots: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def status(self) -> str:
        if any(r.status == FAIL for r in self.results):
            return FAIL
        if any(r.status == UNVERIFIED for r in self.results):
            return UNVERIFIED
        if not self.results:
            return SKIPPED
        return PASS

    def counts(self) -> dict[str, int]:
        out = {s: 0 for s in ALL_STATUSES}
        for r in self.results:
            out[r.status] = out.get(r.status, 0) + 1
        return out

    def as_dict(self):
        return {
            "proof_id": self.proof_id,
            "created": self.created,
            "ferrule_version": self.ferrule_version,
            "intent_fingerprint": self.intent_fingerprint,
            "status": self.status,
            "counts": self.counts(),
            "git_commit": self.git_commit,
            "environment": self.environment,
            "results": [r.as_dict() for r in self.results],
            "screenshots": self.screenshots,
            "notes": self.notes,
        }


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _git_commit(root: str) -> str:
    head = os.path.join(root, ".git", "HEAD")
    try:
        ref = open(head, encoding="utf-8").read().strip()
        if ref.startswith("ref: "):
            p = os.path.join(root, ".git", ref[5:])
            return open(p, encoding="utf-8").read().strip()[:12]
        return ref[:12]
    except OSError:
        return ""


def environment() -> dict:
    browser = "not available"
    try:
        import playwright  # noqa: F401
        browser = f"playwright {getattr(playwright, '__version__', 'installed')}"
    except ImportError:
        pass
    return {
        "os": platform.platform(),
        "machine": platform.machine(),
        "python": sys.version.split()[0],
        "node": _node_version(),
        "browser": browser,
        "captured": _now(),
    }


def _node_version() -> str:
    try:
        import subprocess
        r = subprocess.run(["node", "--version"], capture_output=True, text=True, timeout=5)
        return r.stdout.strip() or "unknown"
    except (OSError, Exception):
        return "not installed"


def next_id(root: str) -> str:
    base = os.path.join(root, PROOF_DIR)
    if not os.path.isdir(base):
        return "proof-001"
    existing = []
    for name in os.listdir(base):
        if name.startswith("proof-"):
            try:
                existing.append(int(name.split("-")[1]))
            except (IndexError, ValueError):
                continue
    n = max(existing) + 1 if existing else 1
    return f"proof-{n:03d}"


def create(root: str, intent_data: dict, intent_fp: str, results: list[RuleResult],
           ferrule_version: str, screenshots: list[str] | None = None,
           notes: list[str] | None = None, proof_id: str | None = None) -> Proof:
    pid = proof_id or next_id(root)
    return Proof(
        proof_id=pid,
        created=_now(),
        ferrule_version=ferrule_version,
        intent_fingerprint=intent_fp,
        intent=intent_data,
        environment=environment(),
        results=results,
        git_commit=_git_commit(root),
        screenshots=screenshots or [],
        notes=notes or [],
    )


def save(root: str, proof: Proof) -> str:
    out = os.path.join(root, PROOF_DIR, proof.proof_id)
    os.makedirs(out, exist_ok=True)
    _write_json(os.path.join(out, "intent.json"), proof.intent)
    _write_json(os.path.join(out, "environment.json"), proof.environment)
    _write_json(os.path.join(out, "results.json"),
                {"status": proof.status, "counts": proof.counts(),
                 "results": [r.as_dict() for r in proof.results]})
    manifest = proof.as_dict()
    manifest.pop("results")
    manifest["files"] = sorted(
        os.path.relpath(os.path.join(b, n), out)
        for b, _, names in os.walk(out) for n in names
        if n != "manifest.json"
    )
    if proof.screenshots:
        shots = os.path.join(out, "screenshots")
        os.makedirs(shots, exist_ok=True)
        kept = []
        for src in proof.screenshots:
            if os.path.exists(src):
                dst = os.path.join(shots, os.path.basename(src))
                shutil.copy2(src, dst)
                kept.append(os.path.relpath(dst, out))
        manifest["screenshots"] = kept
    _write_json(os.path.join(out, "manifest.json"), manifest)
    with open(os.path.join(out, "report.html"), "w", encoding="utf-8") as fh:
        fh.write(render_html(proof))
    return out


def _write_json(path: str, data) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=True, default=str)
        fh.write("\n")


def load(root: str, proof_id: str | None = None) -> dict:
    base = os.path.join(root, PROOF_DIR)
    if proof_id is None:
        ids = sorted(os.listdir(base)) if os.path.isdir(base) else []
        if not ids:
            raise FileNotFoundError("no proofs found")
        proof_id = ids[-1]
    out = os.path.join(base, proof_id)
    manifest = json.load(open(os.path.join(out, "manifest.json"), encoding="utf-8"))
    results = json.load(open(os.path.join(out, "results.json"), encoding="utf-8"))
    manifest["results"] = results.get("results", [])
    manifest["status"] = results.get("status", manifest.get("status"))
    manifest["counts"] = results.get("counts")
    return manifest


def list_proofs(root: str) -> list[dict]:
    base = os.path.join(root, PROOF_DIR)
    if not os.path.isdir(base):
        return []
    out = []
    for name in sorted(os.listdir(base)):
        mp = os.path.join(base, name, "manifest.json")
        if not os.path.exists(mp):
            continue
        m = json.load(open(mp, encoding="utf-8"))
        out.append({
            "id": m.get("proof_id", name),
            "created": m.get("created"),
            "status": m.get("status"),
            "intent_fingerprint": m.get("intent_fingerprint"),
            "git_commit": m.get("git_commit"),
        })
    return out


def stale(root: str, proof: dict, current_intent_fp: str) -> bool:
    return proof.get("intent_fingerprint") != current_intent_fp


def compare(a: dict, b: dict) -> dict:
    """Compare two proofs rule by rule."""
    amap = {r["id"]: r for r in a.get("results", [])}
    bmap = {r["id"]: r for r in b.get("results", [])}
    changed = []
    for rid in sorted(set(amap) | set(bmap)):
        before = (amap.get(rid) or {}).get("status")
        after = (bmap.get(rid) or {}).get("status")
        if before != after:
            changed.append({"id": rid, "before": before, "after": after,
                            "title": (bmap.get(rid) or amap.get(rid) or {}).get("title", "")})
    return {"a": a.get("proof_id"), "b": b.get("proof_id"),
            "status_a": a.get("status"), "status_b": b.get("status"),
            "changed": changed}


def render_html(proof: Proof) -> str:
    rows = []
    for r in proof.results:
        cls = r.status.lower()
        measured = ", ".join(f"{k}={v}" for k, v in r.measured.items())
        rows.append(
            f"<tr class='{cls}'><td>{_esc(r.id)}</td><td>{_esc(r.title)}</td>"
            f"<td>{_esc(r.tier)}</td><td>{_esc(r.status)}</td>"
            f"<td>{_esc(r.detail)}</td><td><code>{_esc(measured)}</code></td></tr>"
        )
    counts = proof.counts()
    env = proof.environment
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>Ferrule proof {_esc(proof.proof_id)}</title>
<style>
body{{margin:0;background:#08090d;color:#e9e7e2;font:15px/1.6 system-ui,sans-serif}}
main{{max-width:960px;margin:0 auto;padding:40px 20px}}
h1{{font-size:28px;margin:0 0 4px}} .sub{{color:#8a8e99;margin:0 0 28px;font-size:14px}}
table{{width:100%;border-collapse:collapse;font-size:13px}}
th,td{{text-align:left;padding:8px 10px;border-bottom:1px solid #20242e;vertical-align:top}}
th{{color:#8a8e99;font-weight:500;font-size:11px;text-transform:uppercase;letter-spacing:.08em}}
tr.pass td:nth-child(4){{color:#c6a15b}} tr.fail td:nth-child(4){{color:#c2686d}}
tr.unverified td:nth-child(4){{color:#8fa9c9}} tr.stale td:nth-child(4){{color:#a99bc4}}
code{{font-family:ui-monospace,Menlo,monospace;font-size:11px;color:#8a8e99}}
dl{{display:grid;grid-template-columns:160px 1fr;gap:4px 12px;font-size:13px;margin:0 0 28px}}
dt{{color:#8a8e99}} dd{{margin:0}}
.bar{{display:flex;gap:16px;margin:0 0 24px;font-size:13px;color:#b3b5bd}}
</style></head><body><main>
<h1>Design proof {_esc(proof.proof_id)}</h1>
<p class="sub">Created {_esc(proof.created)} · Ferrule {_esc(proof.ferrule_version)} · commit {_esc(proof.git_commit or 'none')}</p>
<div class="bar"><span><strong>{_esc(proof.status)}</strong></span>
<span>pass {counts.get(PASS,0)}</span><span>fail {counts.get(FAIL,0)}</span>
<span>unverified {counts.get(UNVERIFIED,0)}</span><span>skipped {counts.get(SKIPPED,0)}</span></div>
<dl>
<dt>intent fingerprint</dt><dd>{_esc(proof.intent_fingerprint)}</dd>
<dt>os</dt><dd>{_esc(env.get('os',''))}</dd>
<dt>python</dt><dd>{_esc(env.get('python',''))}</dd>
<dt>browser</dt><dd>{_esc(env.get('browser',''))}</dd>
</dl>
<table><thead><tr><th>id</th><th>rule</th><th>tier</th><th>status</th><th>detail</th><th>measured</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table>
</main></body></html>
"""


def render_markdown(proof: Proof, changed_only: bool = False) -> str:
    """A report shaped for a pull-request comment.

    Failures first, then unverified, then a one-line total. A reader who is scrolling a
    long PR should be able to stop after the first section.
    """
    counts = proof.counts()
    fails = [r for r in proof.results if r.status == FAIL]
    unknown = [r for r in proof.results if r.status == UNVERIFIED]
    stale = [r for r in proof.results if r.status == STALE]

    lines = [f"### Ferrule: {proof.status}", ""]
    lines.append(
        f"{counts.get(PASS, 0)} passed, {counts.get(FAIL, 0)} failed, "
        f"{counts.get(UNVERIFIED, 0)} unverified, "
        f"{counts.get(NOT_APPLICABLE, 0)} not applicable. "
        f"Intent `{proof.intent_fingerprint}`.")
    lines.append("")

    if fails:
        lines.append(f"**{len(fails)} failing**")
        lines.append("")
        lines.append("| Rule | What | Where |")
        lines.append("|---|---|---|")
        for r in fails:
            detail = (r.detail or "").replace("|", "\\|")[:120]
            lines.append(f"| `{r.id}` {r.title} | {detail} | {r.tier} |")
        lines.append("")
    if stale:
        lines.append(f"**{len(stale)} stale**: the intent changed since this proof was made.")
        lines.append("")

    if unknown and not changed_only:
        lines.append(f"<details><summary>{len(unknown)} checks could not run</summary>")
        lines.append("")
        for r in unknown[:12]:
            lines.append(f"- `{r.id}` {r.title}: {(r.detail or 'no reason recorded')[:100]}")
        if len(unknown) > 12:
            lines.append(f"- and {len(unknown) - 12} more")
        lines.append("")
        lines.append("</details>")
        lines.append("")

    lines.append(
        f"<sub>Ferrule {proof.ferrule_version} · commit {proof.git_commit or 'none'} · "
        f"{proof.environment.get('python', '')} · {proof.created}</sub>")
    return "\n".join(lines)


def _esc(s) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def digest(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()[:16]
