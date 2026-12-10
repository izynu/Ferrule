"""Design decision impact graph.

Links a decision to the tokens it produced, the components that use them, the pages
that include them, the rules that check them, and the proofs that recorded a result.
When something changes, the graph answers which pages and proofs are affected and why,
so a rerun checks the blast radius instead of everything.

Node ids are namespaced strings: `decision:<path>`, `token:<name>`, `page:<path>`,
`rule:<id>`, `proof:<id>`, `file:<path>`.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass
class Node:
    id: str
    kind: str
    label: str
    meta: dict = field(default_factory=dict)

    def as_dict(self):
        return {"id": self.id, "kind": self.kind, "label": self.label, "meta": self.meta}


@dataclass
class Edge:
    src: str
    dst: str
    relation: str

    def as_dict(self):
        return {"from": self.src, "to": self.dst, "relation": self.relation}


@dataclass
class Graph:
    nodes: dict[str, Node] = field(default_factory=dict)
    edges: list[Edge] = field(default_factory=list)

    def add(self, node_id, kind, label, **meta):
        if node_id not in self.nodes:
            self.nodes[node_id] = Node(node_id, kind, label, meta)
        return self.nodes[node_id]

    def link(self, src, dst, relation):
        if src in self.nodes and dst in self.nodes:
            self.edges.append(Edge(src, dst, relation))

    def to_dict(self):
        return {
            "nodes": [n.as_dict() for n in self.nodes.values()],
            "edges": [e.as_dict() for e in self.edges],
            "counts": {"nodes": len(self.nodes), "edges": len(self.edges)},
        }

    def children(self) -> dict[str, list[tuple[str, str]]]:
        out: dict[str, list[tuple[str, str]]] = {}
        for e in self.edges:
            out.setdefault(e.src, []).append((e.dst, e.relation))
        return out

    def parents(self) -> dict[str, list[tuple[str, str]]]:
        out: dict[str, list[tuple[str, str]]] = {}
        for e in self.edges:
            out.setdefault(e.dst, []).append((e.src, e.relation))
        return out


DECISIONS_OF_INTEREST = ("identity.direction", "identity.density", "typography.max_font_families",
                         "accessibility.target", "appearance.dark_mode", "appearance.light_mode")


def build(root: str, intent, design_system, proofs: list[dict] | None = None) -> Graph:
    """Assemble the graph from an intent, a discovered design system, and existing proofs."""
    g = Graph()
    proofs = proofs or []

    # decisions
    flat = _flatten(intent.data)
    for path in DECISIONS_OF_INTEREST:
        if path in flat:
            g.add(f"decision:{path}", "decision", path, value=flat[path])

    # tokens, and which file each came from
    for name, value in (design_system.tokens if design_system else {}).items():
        tid = f"token:{name}"
        g.add(tid, "token", name, value=value)

    # pages and the files they reference
    pages = []
    for base, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in
                   ("node_modules", ".git", "dist", "build", ".next", ".ferrule",
                    "__pycache__", "tests")]
        for n in names:
            if n.endswith(".html"):
                pages.append(os.path.relpath(os.path.join(base, n), root))

    sheets = {}
    for base, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in
                   ("node_modules", ".git", "dist", "build", ".next", ".ferrule",
                    "__pycache__", "tests")]
        for n in names:
            if n.endswith(".css"):
                rel = os.path.relpath(os.path.join(base, n), root)
                try:
                    sheets[rel] = open(os.path.join(base, n), encoding="utf-8",
                                       errors="replace").read()
                except OSError:
                    sheets[rel] = ""

    for rel, text in sheets.items():
        fid = f"file:{rel}"
        g.add(fid, "file", rel)
        for name in (design_system.tokens if design_system else {}):
            if name in text:
                g.add(f"token:{name}", "token", name)
                g.link(fid, f"token:{name}", "declares")

    for rel in pages:
        pid = f"page:{rel}"
        g.add(pid, "page", rel)
        try:
            html = open(os.path.join(root, rel), encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        for sheet in sheets:
            base = os.path.basename(sheet)
            if base in html:
                g.add(f"file:{sheet}", "file", sheet)
                g.link(f"file:{sheet}", pid, "styles")

    # rules as nodes, linked to the tier they belong to
    from . import rules as rules_mod
    try:
        ctx = rules_mod.Context(root=root, intent=intent, design_system=design_system, pages=[])
        results = rules_mod.run_all(ctx, include_manual=False)
    except Exception:
        results = []
    for r in results:
        rid = f"rule:{r.id}"
        g.add(rid, "rule", r.title, tier=r.tier, status=r.status)
        for page in pages:
            g.link(f"page:{page}", rid, "checked by")

    # proofs, linked to the rules they recorded and the intent they were built against
    for p in proofs:
        pid = f"proof:{p.get('id')}"
        g.add(pid, "proof", p.get("id", ""), status=p.get("status"),
              fingerprint=p.get("intent_fingerprint"))
        g.link(pid, "decision:identity.direction", "built against")

    return g


def _flatten(data, prefix="") -> dict:
    out = {}
    if isinstance(data, dict):
        for k, v in data.items():
            key = f"{prefix}.{k}" if prefix else str(k)
            if isinstance(v, dict):
                out.update(_flatten(v, key))
            else:
                out[key] = v
    return out


KIND_OF_FILE = {
    ".css": "file", ".scss": "file", ".sass": "file", ".less": "file",
    ".html": "page", ".htm": "page",
}


def _nodes_for_path(graph: Graph, changed: str) -> list[tuple[str, str]]:
    """Map a changed path to graph nodes and the reason it touches them."""
    hits = []
    changed = changed.replace("\\", "/").lstrip("./")
    base = os.path.basename(changed)
    for nid, node in graph.nodes.items():
        path = node.meta.get("path") or node.label
        if node.kind in ("page", "file") and (node.label == changed or os.path.basename(
                node.label) == base):
            hits.append((nid, f"the changed file is {node.label}"))
    return hits


def _descendants(graph: Graph, start: str) -> list[tuple[str, str, str]]:
    """Breadth-first walk downward. Returns (node, via_relation, path_string)."""
    kids = graph.children()
    seen = set()
    queue = [(start, "", start)]
    out = []
    while queue:
        node, relation, path = queue.pop(0)
        if node in seen:
            continue
        seen.add(node)
        if node != start:
            out.append((node, relation, path))
        for child, rel in kids.get(node, []):
            if child not in seen:
                queue.append((child, rel, f"{path} -> {child}"))
    return out


def analyze(graph: Graph, changed_paths: list[str]) -> dict:
    """Which nodes and proofs a set of changed files affects, with a reason each."""
    affected = []
    stale_proofs = []
    touched = set()

    for path in changed_paths:
        for nid, reason in _nodes_for_path(graph, path):
            if nid in touched:
                continue
            touched.add(nid)
            for node, relation, chain in _descendants(graph, nid):
                if node in touched and node != nid:
                    continue
                touched.add(node)
                nd = graph.nodes[node]
                affected.append({
                    "node": nd.label, "id": node, "kind": nd.kind,
                    "via": relation, "reason": f"{reason}; reached through {relation}",
                    "chain": chain,
                })

    for nid, node in graph.nodes.items():
        if node.kind == "proof" and any(
                a["kind"] in ("page", "file") for a in affected):
            stale_proofs.append({"proof": node.label, "status": node.meta.get("status"),
                                 "reason": "an input file changed since this proof was created"})

    return {
        "changed": changed_paths,
        "affected": affected,
        "count": len(affected),
        "stale_proofs": stale_proofs,
    }


def explain(graph: Graph, node_id: str) -> dict:
    """Trace a node back to the decisions that reach it."""
    parents = graph.parents()
    if node_id not in graph.nodes:
        if not node_id.startswith(("decision:", "token:", "page:", "rule:", "proof:", "file:")):
            for prefix in ("page:", "file:", "rule:", "token:"):
                if f"{prefix}{node_id}" in graph.nodes:
                    node_id = f"{prefix}{node_id}"
                    break
    node = graph.nodes.get(node_id)
    if node is None:
        return {"error": f"no node {node_id}"}
    chain = [node_id]
    seen = {node_id}
    cur = node_id
    while True:
        ps = parents.get(cur, [])
        if not ps:
            break
        nxt = ps[0][0]
        if nxt in seen:
            break
        seen.add(nxt)
        chain.append(nxt)
        cur = nxt
    return {
        "node": node.as_dict(),
        "chain": list(reversed(chain)),
        "reaches": [graph.nodes[n].label for n in reversed(chain) if n in graph.nodes],
    }
