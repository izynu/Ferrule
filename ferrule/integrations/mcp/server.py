"""Minimal MCP server over stdio.

Implements the JSON-RPC subset a tool server needs: initialize, tools/list, tools/call,
ping, and shutdown. One JSON object per line on stdin, one per line on stdout, per the
stdio transport.

Design choices:
  - standard library only, no SDK, so it runs anywhere Python runs
  - read-only tools by default; the one writing tool (proof create) refuses unless the
    caller passes confirm=true
  - every tool returns structured JSON in a text content block, so a host that only
    shows text still conveys the whole result
  - errors are returned as JSON-RPC errors with a code, never as a traceback

Protocol version is negotiated: the server echoes the client's version when it is one
it knows, otherwise it answers with its own and lets the client decide.
"""

from __future__ import annotations

import json
import os
import sys
import traceback

# 2026-07-28 is stateless: no initialize handshake, _meta on every request, and
# server/discover. Older revisions use the initialize handshake. Both are served.
SUPPORTED_VERSIONS = ("2026-07-28", "2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
LATEST = SUPPORTED_VERSIONS[0]
STATELESS_FROM = "2026-07-28"
SERVER_INFO = {"name": "ferrule", "version": "1.1.0"}
INSTRUCTIONS = (
    "Ferrule exposes design verification as tools. It complements the Ferrule skill; "
    "it does not replace the guidance in SKILL.md. Read-only unless a tool says it writes."
)

PROTOCOL_ERROR = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603


class ToolError(Exception):
    def __init__(self, message: str, code: int = INVALID_PARAMS):
        super().__init__(message)
        self.code = code


def tool_specs() -> list[dict]:
    """Tool catalogue. Kept declarative so tools/list and docs cannot drift."""
    return [
        {
            "name": "ferrule_discover_project",
            "description": "Scan a project for its design system: framework, token files, colours, type, breakpoints and theme modes. Read-only.",
            "inputSchema": {
                "type": "object",
                "properties": {"path": {"type": "string", "description": "Project root. Defaults to the server's working directory."}},
                "additionalProperties": False,
            },
        },
        {
            "name": "ferrule_get_design_intent",
            "description": "Read and validate .ferrule/intent.yaml, the project's design decisions. Read-only.",
            "inputSchema": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "additionalProperties": False,
            },
        },
        {
            "name": "ferrule_validate_intent",
            "description": "Validate an intent document passed inline, without reading disk. Read-only.",
            "inputSchema": {
                "type": "object",
                "properties": {"intent": {"type": "object"}},
                "required": ["intent"],
                "additionalProperties": False,
            },
        },
        {
            "name": "ferrule_verify",
            "description": "Run the verification rules over the project's HTML and stylesheets against its intent. Read-only.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "include_manual": {"type": "boolean", "default": True},
                },
                "additionalProperties": False,
            },
        },
        {
            "name": "ferrule_contrast",
            "description": "Compute WCAG 2.2 and APCA for a list of colour pairs. Read-only.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "pairs": {
                        "type": "array",
                        "items": {"type": "array", "items": {"type": "string"}, "minItems": 2, "maxItems": 2},
                        "description": "[[foreground, background], ...] in #rgb or #rrggbb",
                    }
                },
                "required": ["pairs"],
                "additionalProperties": False,
            },
        },
        {
            "name": "ferrule_palette",
            "description": "Generate an 11-step OKLCH ramp from a seed colour, with per-hue gamut clamping. Read-only.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "seed": {"type": "string"},
                    "chroma": {"type": "number", "minimum": 0.0, "maximum": 0.4},
                },
                "required": ["seed"],
                "additionalProperties": False,
            },
        },
        {
            "name": "ferrule_recommend_direction",
            "description": "Rank visual directions for a brief and audience, with reasons. Read-only.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "brief": {"type": "string"},
                    "audience": {"type": "string"},
                    "top": {"type": "integer", "minimum": 1, "maximum": 10, "default": 3},
                },
                "required": ["brief"],
                "additionalProperties": False,
            },
        },
        {
            "name": "ferrule_create_proof",
            "description": "Run verification and write a design proof passport under .ferrule/proofs. WRITES FILES; requires confirm: true.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "confirm": {"type": "boolean", "description": "Must be true; the server refuses otherwise."},
                },
                "required": ["confirm"],
                "additionalProperties": False,
            },
        },
        {
            "name": "ferrule_plan",
            "description": "Turn a brief into a page plan: kind, what leads, visual budget, screen order, gates. Read-only.",
            "inputSchema": {
                "type": "object",
                "properties": {"brief": {"type": "string"}},
                "required": ["brief"],
                "additionalProperties": False,
            },
        },
        {
            "name": "ferrule_lookup",
            "description": "Search the design catalogue: 89 styles, 194 products, 194 colour systems, 74 type pairings, 141 UX guidelines. Read-only.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "domain": {"type": "string"},
                    "query": {"type": "string"},
                    "top": {"type": "integer", "minimum": 1, "maximum": 10, "default": 5},
                },
                "required": ["domain", "query"],
                "additionalProperties": False,
            },
        },
        {
            "name": "ferrule_lint",
            "description": "Static checks for the defects a linter can find: literal colours, transition: all, missing focus, no reduced-motion path. Read-only.",
            "inputSchema": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "additionalProperties": False,
            },
        },
        {
            "name": "ferrule_browser",
            "description": "Inspect a directory in a real browser at five viewports: overflow, keyboard focus, axe violations, rendered contrast. Read-only.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "axe": {"type": "boolean", "default": True},
                },
                "additionalProperties": False,
            },
        },
        {
            "name": "ferrule_performance",
            "description": "Run Lighthouse and return Core Web Vitals, category scores and the largest opportunities. Read-only.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "form_factor": {"type": "string", "enum": ["mobile", "desktop"], "default": "mobile"},
                    "timeout_ms": {"type": "integer", "minimum": 5000, "maximum": 120000, "default": 25000},
                },
                "additionalProperties": False,
            },
        },
        {
            "name": "ferrule_list_proofs",
            "description": "List existing design proofs with status and staleness against the current intent. Read-only.",
            "inputSchema": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "additionalProperties": False,
            },
        },
    ]


def _root(params: dict) -> str:
    return os.path.abspath(params.get("path") or os.getcwd())


def call_tool(name: str, params: dict) -> dict:
    """Dispatch. Imported lazily so a host that only lists tools starts fast."""
    from ferrule.engine import intent as intent_mod
    from ferrule.engine import discovery, rules, proof, contrast as C, route

    if name == "ferrule_discover_project":
        ds = discovery.discover(_root(params))
        return {"summary": ds.summary(), "design_system": ds.as_dict()}

    if name == "ferrule_get_design_intent":
        root = _root(params)
        p = intent_mod.find(root)
        if not p:
            return {"found": False, "message": "no .ferrule/intent.yaml found"}
        i = intent_mod.load(p)
        return {"found": True, "path": p, "fingerprint": i.fingerprint(),
                "issues": [x.as_dict() for x in intent_mod.validate(i)],
                "intent": i.data}

    if name == "ferrule_validate_intent":
        data = params.get("intent")
        if not isinstance(data, dict):
            raise ToolError("intent must be an object")
        issues = intent_mod.validate(intent_mod.Intent(data))
        return {"valid": not intent_mod.errors(issues),
                "issues": [x.as_dict() for x in issues]}

    if name == "ferrule_verify":
        root = _root(params)
        result = _verify(root, bool(params.get("include_manual", True)))
        return result

    if name == "ferrule_contrast":
        pairs = params.get("pairs") or []
        if not isinstance(pairs, list):
            raise ToolError("pairs must be an array")
        out = []
        for pair in pairs:
            if not isinstance(pair, list) or len(pair) != 2:
                raise ToolError("each pair must be [foreground, background]")
            fg, bg = pair
            try:
                f = C.parse_hex(fg)
                b = C.parse_hex(bg)
            except ValueError as exc:
                raise ToolError(str(exc))
            r = C.wcag_ratio(f, b)
            out.append({"fg": fg, "bg": bg, "wcag": round(r, 2),
                        "apca": round(C.apca(f, b), 1),
                        "verdict": "AA-text" if r >= 4.5 else ("AA-large" if r >= 3 else "fail")})
        return {"pairs": out}

    if name == "ferrule_palette":
        seed = params.get("seed")
        if not seed:
            raise ToolError("seed is required")
        L, Cc, H = C.hex_to_oklch(seed)
        peak = params.get("chroma") or max(0.08, min(0.16, Cc * 1.25))
        ramp = C.build_ramp(H, peak)
        rows = []
        for step, (l, c, h) in ramp.items():
            c2 = C.clamp_chroma(l, c, h)
            rows.append({"step": step, "oklch": C.fmt_oklch(l, c2, h),
                         "hex": C.oklch_to_hex(l, c2, h),
                         "gamut_capped": abs(c2 - c) > 1e-6})
        return {"seed_oklch": C.fmt_oklch(L, Cc, H), "peak_chroma": round(peak, 3), "ramp": rows}

    if name == "ferrule_recommend_direction":
        return route.recommend(params.get("brief", ""), params.get("audience", ""),
                               int(params.get("top", 3)))

    if name == "ferrule_create_proof":
        if params.get("confirm") is not True:
            raise ToolError("ferrule_create_proof writes files; pass confirm: true to proceed")
        root = _root(params)
        result = _verify(root, include_manual=True)
        i, ip = _intent_for(root)
        results = [proof.RuleResult(**r) for r in result["results"]]
        p = proof.create(root, i.data, i.fingerprint(), results,
                         _version(), notes=["created over MCP"])
        out = proof.save(root, p)
        return {"status": p.status, "proof_id": p.proof_id, "path": out,
                "counts": p.counts()}

    if name == "ferrule_plan":
        from ferrule.engine import planner
        brief = params.get("brief") or ""
        if not brief:
            raise ToolError("brief is required")
        return planner.plan(brief).as_dict()

    if name == "ferrule_lookup":
        from ferrule.engine import lookup as L
        domain = params.get("domain") or ""
        query = params.get("query") or ""
        if not domain or not query:
            raise ToolError("domain and query are required")
        return {"domain": domain, "query": query,
                "results": L.lookup(domain, query, top=int(params.get("top", 5)))}

    if name == "ferrule_lint":
        from ferrule.engine import lint as L
        findings = L.lint_path(_root(params))
        return {"counts": L.counts(findings),
                "findings": [f.as_dict() for f in findings]}

    if name == "ferrule_browser":
        from ferrule.engine import browser as B
        root = _root(params)
        res = B.full_report(root)
        res.pop("report", None)
        return res

    if name == "ferrule_performance":
        from ferrule.engine import browser as B
        root = _root(params)
        httpd, base = B.serve(root)
        try:
            entry = "index.html" if os.path.exists(os.path.join(root, "index.html")) else ""
            # Lighthouse on a cold cache can run a minute. A host will give up long
            # before that, so cap it and report the cap instead of hanging.
            saving = params.get("timeout_ms", 25000)
            res = B.performance(base + entry,
                                form_factor=params.get("form_factor", "mobile"),
                                timeout_ms=int(saving))
            if not res.get("available") and "timed out" in str(res.get("reason", "")):
                res["hint"] = ("Lighthouse exceeded the tool budget; run "
                               "`ferrule perf` locally for a full pass")
            return res
        finally:
            httpd.shutdown()

    if name == "ferrule_list_proofs":
        root = _root(params)
        i, ip = _intent_for(root)
        items = proof.list_proofs(root)
        for it in items:
            it["stale"] = it.get("intent_fingerprint") != i.fingerprint()
        return {"proofs": items, "intent_fingerprint": i.fingerprint()}

    raise ToolError(f"unknown tool: {name}", METHOD_NOT_FOUND)


def _version() -> str:
    try:
        from ferrule import __version__
        return __version__
    except Exception:
        return "unknown"


def _intent_for(root: str):
    from ferrule.engine import intent as intent_mod
    p = intent_mod.find(root)
    if p:
        return intent_mod.load(p), p
    return intent_mod.Intent(intent_mod.default()), None


def _verify(root: str, include_manual: bool) -> dict:
    from ferrule.engine import intent as intent_mod
    from ferrule.engine import discovery, rules
    i, ip = _intent_for(root)
    ds = discovery.discover(root)
    pages = []
    sheets = []
    for base, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in
                   ("node_modules", ".git", "dist", "build", ".next", ".ferrule", "__pycache__")]
        for n in names:
            p = os.path.join(base, n)
            if n.endswith(".html"):
                pages.append(rules.Page(p, open(p, encoding="utf-8", errors="replace").read()))
            elif n.endswith(".css"):
                sheets.append((p, open(p, encoding="utf-8", errors="replace").read()))
    ctx = rules.Context(root=root, intent=i, design_system=ds, pages=pages, stylesheets=sheets)
    res = rules.run_all(ctx, include_manual=include_manual)
    return {
        "intent_fingerprint": i.fingerprint(),
        "intent_path": ip,
        "pages": len(pages),
        "stylesheets": len(sheets),
        "results": [r.as_dict() for r in res],
        "summary": _summarise(res),
    }


def _summarise(results) -> dict:
    counts = {}
    for r in results:
        counts[r.status] = counts.get(r.status, 0) + 1
    fails = [r.id for r in results if r.status == "FAIL"]
    return {"counts": counts, "failing": fails}


# --------------------------------------------------------------------------- transport


def _declared_version(msg: dict) -> str | None:
    meta = ((msg.get("params") or {}).get("_meta") or {})
    v = meta.get("io.modelcontextprotocol/protocolVersion") or meta.get("protocolVersion")
    return v if isinstance(v, str) else None


def handle(msg: dict) -> dict | None:
    method = msg.get("method")
    mid = msg.get("id")
    params = msg.get("params") or {}

    # In the stateless revision every request except server/discover must declare a
    # version and client capabilities. A missing required field is -32602.
    version = _declared_version(msg)
    if version is not None:
        if version not in SUPPORTED_VERSIONS:
            return {"jsonrpc": "2.0", "id": mid,
                    "error": {"code": -32022, "message": "Unsupported protocol version",
                              "data": {"supported": list(SUPPORTED_VERSIONS),
                                       "requested": version}}}
        meta = params.get("_meta") or {}
        if method != "server/discover" and "io.modelcontextprotocol/clientCapabilities" not in meta:
            return {"jsonrpc": "2.0", "id": mid,
                    "error": {"code": INVALID_PARAMS,
                              "message": "missing _meta.io.modelcontextprotocol/clientCapabilities"}}

    if method == "initialize":
        requested = params.get("protocolVersion")
        version = requested if requested in SUPPORTED_VERSIONS else LATEST
        return _ok(mid, {
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "ferrule", "version": _version()},
            "instructions": INSTRUCTIONS,
        })

    if method == "server/discover":
        # 2026-07-28 replaces initialize with a stateless discovery call.
        return _ok(mid, {
            "resultType": "complete",
            "supportedVersions": list(SUPPORTED_VERSIONS),
            "capabilities": {"tools": {}},
            "instructions": INSTRUCTIONS,
            "ttlMs": 300000,
            "cacheScope": "public",
            "_meta": {"io.modelcontextprotocol/serverInfo": {
                "name": "ferrule", "version": _version()}},
        })
    if method == "notifications/initialized":
        return None
    if method == "ping":
        return _ok(mid, {})
    if method == "tools/list":
        return _ok(mid, {"resultType": "complete", "tools": tool_specs(),
                         "ttlMs": 300000, "cacheScope": "public"})
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        try:
            result = call_tool(name, args)
        except (ToolError, FileNotFoundError, ValueError) as exc:
            return _ok(mid, {"resultType": "complete", "isError": True,
                             "content": [{"type": "text", "text": json.dumps({"error": str(exc)})}]})
        return _ok(mid, {"resultType": "complete", "isError": False,
                         "content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}],
                         "structuredContent": result})
    if method in ("shutdown",):
        return _ok(mid, {})
    if mid is None:
        return None
    return {"jsonrpc": "2.0", "id": mid,
            "error": {"code": METHOD_NOT_FOUND, "message": f"method not found: {method}"}}


def _ok(mid, result):
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def serve_http(host: str = "127.0.0.1", port: int = 8765, token: str | None = None,
               allow_remote: bool = False) -> int:
    """Serve the same JSON-RPC handler over HTTP.

    Security posture:
      - binds to loopback unless allow_remote is set explicitly
      - refuses to start without a token when it is not loopback
      - requires `Authorization: Bearer <token>` on every request when a token is set
      - one JSON-RPC object per request body, one response per request
      - no CORS headers, so a browser page cannot reach it cross-origin
      - rate limited per client address

    TLS is deliberately left to a reverse proxy: shipping a self-signed HTTPS server
    would teach users to click through certificate warnings.
    """
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    import threading
    import time as _time

    loopback = host in ("127.0.0.1", "::1", "localhost")
    if not loopback and not allow_remote:
        print("Error: refusing to bind a non-loopback address without --allow-remote", file=sys.stderr)
        return 2
    if not loopback and not token:
        print("Error: a non-loopback bind requires --token", file=sys.stderr)
        return 2

    hits: dict[str, list[float]] = {}
    lock = threading.Lock()
    WINDOW, LIMIT = 60.0, 120

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def _deny(self, code, message):
            body = json.dumps({"jsonrpc": "2.0", "id": None,
                               "error": {"code": -32000, "message": message}}).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _limited(self) -> bool:
            addr = self.client_address[0]
            now = _time.time()
            with lock:
                recent = [t for t in hits.get(addr, []) if now - t < WINDOW]
                recent.append(now)
                hits[addr] = recent
                return len(recent) > LIMIT

        def do_GET(self):
            if self.path.rstrip("/") in ("/health", "/healthz"):
                payload = json.dumps({"ok": True, "server": "ferrule",
                                      "version": _version()}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return
            self._deny(404, "POST JSON-RPC to /mcp")

        def do_POST(self):
            if self.path.rstrip("/") not in ("/mcp", ""):
                return self._deny(404, "unknown endpoint")
            if token:
                auth = self.headers.get("Authorization", "")
                if not auth.startswith("Bearer ") or auth[7:] != token:
                    return self._deny(401, "missing or invalid bearer token")
            if self._limited():
                return self._deny(429, "rate limit exceeded")
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                return self._deny(400, "bad Content-Length")
            if length <= 0 or length > 1_000_000:
                return self._deny(413, "body must be 1 byte to 1 MB")
            try:
                msg = json.loads(self.rfile.read(length))
            except json.JSONDecodeError:
                return self._deny(400, "invalid JSON")
            try:
                reply = handle(msg) if isinstance(msg, dict) else None
            except Exception as exc:
                reply = {"jsonrpc": "2.0", "id": msg.get("id") if isinstance(msg, dict) else None,
                         "error": {"code": INTERNAL_ERROR, "message": str(exc)}}
            body = json.dumps(reply if reply is not None else {}, default=str).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    httpd = ThreadingHTTPServer((host, port), Handler)
    scheme = "http"
    print(f"ferrule mcp listening on {scheme}://{host}:{port}/mcp", file=sys.stderr)
    if not token:
        print("note: no token set; loopback only", file=sys.stderr)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0


def serve(stdin=None, stdout=None) -> int:
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as exc:
            stdout.write(json.dumps({"jsonrpc": "2.0", "id": None,
                                     "error": {"code": PROTOCOL_ERROR,
                                               "message": f"invalid JSON: {exc.msg}"}}) + "\n")
            stdout.flush()
            continue
        if not isinstance(msg, dict):
            continue
        try:
            reply = handle(msg)
        except Exception as exc:  # never drop the connection on one bad call
            reply = {"jsonrpc": "2.0", "id": msg.get("id"),
                     "error": {"code": INTERNAL_ERROR,
                               "message": f"{type(exc).__name__}: {exc}"}}
        if reply is not None:
            stdout.write(json.dumps(reply, default=str) + "\n")
            stdout.flush()
    return 0
