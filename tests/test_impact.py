"""Tests for the impact graph."""

import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ferrule.engine import impact, intent, discovery


def _project():
    root = tempfile.mkdtemp()
    os.makedirs(os.path.join(root, "src"))
    open(os.path.join(root, "src", "theme.css"), "w").write(
        ":root{--brand:#c4707f;--bg:#0b0c11}")
    open(os.path.join(root, "src", "unused.css"), "w").write(".x{color:#111}")
    open(os.path.join(root, "index.html"), "w").write(
        '<link rel="stylesheet" href="src/theme.css"><h1>a</h1><p>--brand</p>')
    i = intent.Intent(intent.default("t"))
    ds = discovery.discover(root)
    return root, i, ds


def test_graph_has_the_six_kinds():
    root, i, ds = _project()
    g = impact.build(root, i, ds, [{"id": "p1", "status": "PASS",
                                    "intent_fingerprint": i.fingerprint()}])
    kinds = {n.kind for n in g.nodes.values()}
    assert {"decision", "token", "page", "file", "rule", "proof"} <= kinds


def test_changed_stylesheet_reaches_its_tokens_and_page():
    root, i, ds = _project()
    g = impact.build(root, i, ds)
    res = impact.analyze(g, ["src/theme.css"])
    ids = {a["id"] for a in res["affected"]}
    assert "token:--brand" in ids
    assert "page:index.html" in ids
    assert res["count"] > 0


def test_unrelated_stylesheet_does_not_reach_the_page():
    root, i, ds = _project()
    g = impact.build(root, i, ds)
    res = impact.analyze(g, ["src/unused.css"])
    ids = {a["id"] for a in res["affected"]}
    assert "page:index.html" not in ids


def test_every_affected_node_carries_a_reason():
    root, i, ds = _project()
    g = impact.build(root, i, ds)
    res = impact.analyze(g, ["src/theme.css"])
    assert all(a["reason"] for a in res["affected"])


def test_proof_goes_stale_when_an_input_changes():
    root, i, ds = _project()
    g = impact.build(root, i, ds, [{"id": "p1", "status": "PASS",
                                    "intent_fingerprint": i.fingerprint()}])
    res = impact.analyze(g, ["src/theme.css"])
    assert res["stale_proofs"]
    assert res["stale_proofs"][0]["proof"] == "p1"


def test_explain_traces_from_file_to_token():
    root, i, ds = _project()
    g = impact.build(root, i, ds)
    ex = impact.explain(g, "token:--brand")
    assert "file:src/theme.css" in ex["chain"]


def test_explain_accepts_a_bare_name():
    root, i, ds = _project()
    g = impact.build(root, i, ds)
    ex = impact.explain(g, "--brand")
    assert "error" not in ex
    assert ex["node"]["id"] == "token:--brand"


def test_explain_unknown_node_is_reported():
    root, i, ds = _project()
    g = impact.build(root, i, ds)
    assert "error" in impact.explain(g, "token:nope")


def test_empty_change_set_affects_nothing():
    root, i, ds = _project()
    g = impact.build(root, i, ds)
    res = impact.analyze(g, [])
    assert res["count"] == 0
    assert res["stale_proofs"] == []


def test_to_dict_is_serialisable():
    import json
    root, i, ds = _project()
    g = impact.build(root, i, ds)
    json.dumps(g.to_dict())
