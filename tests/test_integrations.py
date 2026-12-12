"""Tests for the MCP server, the installer, and the CLI.

These assert the contracts the docs promise: permission gating on writes, honest
status reporting, safe installs, and stable exit codes.
"""

import io
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ferrule.integrations.mcp import server                  # noqa: E402
from ferrule.adapters import install as install_mod          # noqa: E402
from ferrule.adapters import registry                        # noqa: E402
from ferrule import cli                                      # noqa: E402
from ferrule.engine import intent as I, proof                 # noqa: E402


def rpc(method, params=None, mid=1):
    return server.handle({"jsonrpc": "2.0", "id": mid, "method": method, "params": params or {}})


def content(reply):
    return json.loads(reply["result"]["content"][0]["text"])


# ----------------------------------------------------------------- MCP


def test_initialize_echoes_known_version():
    r = rpc("initialize", {"protocolVersion": "2025-06-18",
                           "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}})
    assert r["result"]["protocolVersion"] == "2025-06-18"
    assert r["result"]["serverInfo"]["name"] == "ferrule"


def test_initialize_falls_back_to_latest():
    r = rpc("initialize", {"protocolVersion": "1999-01-01",
                           "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}})
    assert r["result"]["protocolVersion"] == server.LATEST


def test_server_discover_is_stateless():
    r = rpc("server/discover", {"_meta": {"io.modelcontextprotocol/protocolVersion": "2026-07-28",
                                          "io.modelcontextprotocol/clientCapabilities": {}}})
    res = r["result"]
    assert res["resultType"] == "complete"
    assert "2026-07-28" in res["supportedVersions"]
    assert res["cacheScope"] in ("public", "private")


def test_unsupported_version_returns_32022():
    r = rpc("tools/list", {"_meta": {"io.modelcontextprotocol/protocolVersion": "1999-01-01"}})
    assert r["error"]["code"] == -32022
    assert "supported" in r["error"]["data"]


def test_missing_client_capabilities_returns_invalid_params():
    r = rpc("tools/list", {"_meta": {"io.modelcontextprotocol/protocolVersion": "2026-07-28"}})
    assert r["error"]["code"] == -32602


def test_tools_list_has_resulttype_and_cache_fields():
    r = rpc("tools/list")["result"]
    assert r["resultType"] == "complete"
    assert r["ttlMs"] > 0
    for tool in r["tools"]:
        assert tool["inputSchema"]["type"] == "object"
        assert 1 <= len(tool["name"]) <= 128


# Tools a host is documented to find. Adding one is fine; removing one silently is not.
REQUIRED_TOOLS = {
    "ferrule_discover_project", "ferrule_get_design_intent", "ferrule_validate_intent",
    "ferrule_verify", "ferrule_contrast", "ferrule_palette",
    "ferrule_recommend_direction", "ferrule_create_proof", "ferrule_list_proofs",
    "ferrule_browser", "ferrule_performance", "ferrule_plan", "ferrule_lookup",
    "ferrule_lint",
}


def test_every_documented_tool_exists():
    names = {t["name"] for t in rpc("tools/list")["result"]["tools"]}
    assert REQUIRED_TOOLS <= names, sorted(REQUIRED_TOOLS - names)


def test_tool_names_are_unique_and_prefixed():
    names = [t["name"] for t in rpc("tools/list")["result"]["tools"]]
    assert len(names) == len(set(names))
    assert all(n.startswith("ferrule_") for n in names), [n for n in names if not n.startswith("ferrule_")]


def test_every_tool_has_a_description():
    # An unlabelled tool is unreachable: the model picks by description.
    for t in rpc("tools/list")["result"]["tools"]:
        assert t.get("description") and len(t["description"]) > 20, t["name"]


def test_every_read_only_tool_declares_additional_properties_false():
    for t in rpc("tools/list")["result"]["tools"]:
        schema = t["inputSchema"]
        assert schema.get("additionalProperties") is False, t["name"]


def test_unknown_tool_is_a_tool_error_not_a_crash():
    r = rpc("tools/call", {"name": "not_a_tool", "arguments": {}})
    assert r["result"]["isError"] is True


def test_write_tool_refuses_without_confirm():
    r = rpc("tools/call", {"name": "ferrule_create_proof", "arguments": {"confirm": False}})
    assert r["result"]["isError"] is True
    assert "confirm" in content(r)["error"]


def test_write_tool_writes_with_confirm():
    root = tempfile.mkdtemp()
    open(os.path.join(root, "index.html"), "w").write("<html lang='en'><h1>A</h1></html>")
    r = rpc("tools/call", {"name": "ferrule_create_proof",
                           "arguments": {"confirm": True, "path": root}})
    out = content(r)
    assert not r["result"]["isError"]
    assert os.path.isdir(os.path.join(root, ".ferrule", "proofs", out["proof_id"]))
    assert out["status"] in ("PASS", "FAIL", "UNVERIFIED")


def test_contrast_tool_reports_failure_honestly():
    r = rpc("tools/call", {"name": "ferrule_contrast",
                           "arguments": {"pairs": [["#4a4f5a", "#0e1016"]]}})
    pair = content(r)["pairs"][0]
    assert pair["verdict"] == "fail"
    assert pair["wcag"] < 4.5


def test_stdio_framing_is_one_object_per_line():
    inp = io.StringIO('{"jsonrpc":"2.0","id":7,"method":"ping"}\n')
    out = io.StringIO()
    server.serve(inp, out)
    lines = [l for l in out.getvalue().splitlines() if l.strip()]
    assert len(lines) == 1
    assert json.loads(lines[0])["id"] == 7


def test_bad_json_gets_an_error_line_and_keeps_going():
    inp = io.StringIO('not json\n{"jsonrpc":"2.0","id":8,"method":"ping"}\n')
    out = io.StringIO()
    server.serve(inp, out)
    lines = out.getvalue().splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0])["error"]["code"] == server.PROTOCOL_ERROR
    assert json.loads(lines[1])["id"] == 8


# ----------------------------------------------------------------- install


def _repo():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_install_links_the_skill_and_records_it():
    home, proj = tempfile.mkdtemp(), tempfile.mkdtemp()
    plan = install_mod.plan_install(_repo(), home, proj, ["codex"], "workspace")
    assert [a.verb for a in plan.actions] == ["link"]
    install_mod.apply_install(_repo(), home, proj, plan, version="test")
    assert os.path.exists(os.path.join(proj, ".agents", "skills", "ferrule", "SKILL.md"))
    reg = install_mod.load_registry(_repo())
    assert any(i["path"].endswith(os.path.join(".agents", "skills", "ferrule"))
               for i in reg["installs"])


def test_shared_path_installs_once():
    home, proj = tempfile.mkdtemp(), tempfile.mkdtemp()
    plan = install_mod.plan_install(_repo(), home, proj, ["codex", "gemini"], "workspace")
    assert len([a for a in plan.actions if a.verb == "link"]) == 1
    assert any("shares" in w for w in plan.warnings)


def test_dry_run_writes_nothing():
    home, proj = tempfile.mkdtemp(), tempfile.mkdtemp()
    plan = install_mod.plan_install(_repo(), home, proj, ["claude"], "workspace")
    res = install_mod.apply_install(_repo(), home, proj, plan, dry_run=True)
    assert res["dry_run"] is True
    assert not os.path.exists(os.path.join(proj, ".claude"))


def test_non_ferrule_directory_is_not_overwritten():
    home, proj = tempfile.mkdtemp(), tempfile.mkdtemp()
    dest = os.path.join(proj, ".agents", "skills", "ferrule")
    os.makedirs(dest)
    open(os.path.join(dest, "notes.txt"), "w").write("user work")
    plan = install_mod.plan_install(_repo(), home, proj, ["codex"], "workspace")
    assert plan.actions[0].verb == "skip"
    install_mod.apply_install(_repo(), home, proj, plan, version="test")
    assert os.path.exists(os.path.join(dest, "notes.txt"))


def test_uninstall_removes_only_what_was_installed():
    home, proj = tempfile.mkdtemp(), tempfile.mkdtemp()
    plan = install_mod.plan_install(_repo(), home, proj, ["codex"], "workspace")
    install_mod.apply_install(_repo(), home, proj, plan, version="test")
    up = install_mod.plan_uninstall(_repo(), home, proj)
    install_mod.uninstall(_repo(), up)
    assert not os.path.exists(os.path.join(proj, ".agents", "skills", "ferrule"))


def test_instruction_adapters_do_not_claim_skill_support():
    for a in registry.all_adapters():
        if a.hosts_skills:
            assert a.skill_paths, f"{a.id} claims skill support but has no paths"
        if a.level == "FULL":
            assert a.verified != "pending", f"{a.id} claims FULL without verification"


# ----------------------------------------------------------------- CLI


def test_cli_version_exit_zero(capsys):
    assert cli.main(["version"]) == 0
    assert "ferrule" in capsys.readouterr().out


def test_cli_init_then_validate(tmp_path, capsys):
    assert cli.main(["init", "--name", "t", "--path", str(tmp_path)]) == 0
    capsys.readouterr()
    assert cli.main(["intent", "validate", "--path", str(tmp_path)]) == 0


def test_cli_verify_on_clean_project(tmp_path, capsys):
    (tmp_path / "index.html").write_text("<html lang='en'><h1>A</h1><p>ok</p></html>")
    capsys.readouterr()
    code = cli.main(["verify", "--no-manual", "--path", str(tmp_path), "--json"])
    assert code in (0, 1)
    out = json.loads(capsys.readouterr().out)
    assert "results" in out


def test_cli_verify_missing_project_is_exit_3(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    assert cli.main(["verify", "--path", str(empty)]) == 3


def test_cli_bad_contrast_pair_is_exit_2(capsys):
    assert cli.main(["contrast", "--pairs", "nonsense"]) == 2


def test_cli_unknown_nested_command_is_usage(tmp_path):
    assert cli.main(["intent"]) == 2
    assert cli.main(["proof"]) == 2


def test_proof_stale_detection(tmp_path):
    open(tmp_path / "index.html", "w").write("<h1>a</h1>")
    i = I.Intent(I.default())
    p = proof.create(str(tmp_path), i.data, i.fingerprint(), [], "test")
    proof.save(str(tmp_path), p)
    m = proof.load(str(tmp_path))
    assert proof.stale(str(tmp_path), m, i.fingerprint()) is False
    assert proof.stale(str(tmp_path), m, "other") is True


# ----------------------------------------------------------------- report

def test_markdown_report_is_valid_and_lists_failures():
    from ferrule.engine import proof as P
    results = [
        P.RuleResult("f03", "Body contrast", "PASS", "floor"),
        P.RuleResult("f07", "Form labels", "FAIL", "floor", "2 unlabelled inputs"),
        P.RuleResult("f09", "No horizontal scroll", "UNVERIFIED", "floor", "needs a browser"),
    ]
    p = P.create(tempfile.mkdtemp(), {}, "abc123", results, "test")
    md = P.render_markdown(p)
    assert md.startswith("### Ferrule: FAIL")
    assert "`f07` Form labels" in md
    assert "2 unlabelled inputs" in md
    assert "could not run" in md
    assert "abc123" in md


def test_markdown_report_hides_unverified_when_asked():
    from ferrule.engine import proof as P
    results = [P.RuleResult("f09", "No horizontal scroll", "UNVERIFIED", "floor", "needs a browser")]
    p = P.create(tempfile.mkdtemp(), {}, "x", results, "test")
    assert "could not run" not in P.render_markdown(p, changed_only=True)


def test_markdown_report_pipe_in_detail_does_not_break_the_table():
    from ferrule.engine import proof as P
    results = [P.RuleResult("f07", "Form labels", "FAIL", "floor", "a|b|c")]
    p = P.create(tempfile.mkdtemp(), {}, "x", results, "test")
    md = P.render_markdown(p)
    row = [l for l in md.splitlines() if l.startswith("| `f07`")][0]
    # The three cell separators are unescaped; any pipe in the detail must be escaped.
    assert row.count("\\|") == 2, row
    assert row.count(" | ") == 2, row


def test_report_command_exit_codes(tmp_path, capsys):
    (tmp_path / "index.html").write_text(
        "<html lang='en'><head><title>T</title></head><body><h1>A</h1></body></html>")
    out = tmp_path / "r.md"
    code = cli.main(["report", "--path", str(tmp_path), "--out", str(out)])
    assert code == 0
    assert out.read_text().startswith("### Ferrule:")
    capsys.readouterr()
