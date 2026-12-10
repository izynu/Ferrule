# MCP integration

Ferrule ships an optional Model Context Protocol server. It exposes the engine as tools
so a host that does not read Agent Skills can still reach Ferrule's verification.

The server is a **complement**, not a replacement. The skill in `.agents/skills/ferrule`
explains *when* to use Ferrule and *how* to reason about a design. The MCP server exposes
*what Ferrule can compute*. A host that installs only the server gets the tools without the
method, which is a weaker setup than installing both.

## Run it

```bash
ferrule mcp serve
```

The server speaks JSON-RPC over stdio: one message per line on stdin and stdout. It opens
no socket and listens on no port. Logging goes to stderr only.

## Protocol versions

| Revision | Mode | Notes |
|---|---|---|
| `2026-07-28` | stateless | Every request carries `_meta`, discovery via `server/discover`, results carry `resultType` |
| `2025-11-25` | handshake | `initialize`, then `tools/list` |
| `2025-06-18` | handshake | Same shape as above |
| `2025-03-26`, `2024-11-05` | handshake | Accepted for older clients |

The server negotiates: in the stateless revision it validates
`_meta.io.modelcontextprotocol/protocolVersion` and
`_meta.io.modelcontextprotocol/clientCapabilities` on every request, answers
`server/discover` with its supported versions, and replies with error `-32022` when the
client asks for a revision it does not serve. Older clients get the `initialize` handshake.

## Tools

| Tool | Writes | Purpose |
|---|---|---|
| `ferrule_discover_project` | no | Framework, token files, colours, type, breakpoints, theme modes |
| `ferrule_get_design_intent` | no | Read and validate `.ferrule/intent.yaml` |
| `ferrule_validate_intent` | no | Validate an intent document passed inline |
| `ferrule_verify` | no | Run every rule over the project's HTML and CSS |
| `ferrule_contrast` | no | WCAG 2.2 and APCA for colour pairs |
| `ferrule_palette` | no | An 11-step OKLCH ramp from a seed, with gamut clamping |
| `ferrule_recommend_direction` | no | Rank visual directions for a brief |
| `ferrule_create_proof` | **yes** | Run verification and write a proof under `.ferrule/proofs` |
| `ferrule_list_proofs` | no | List proofs with staleness against the current intent |

Every tool is read-only except `ferrule_create_proof`, which refuses unless the caller
passes `confirm: true`. Tool results are returned both as a text block, so a host that
shows only text still carries the whole result, and as `structuredContent` for hosts that
read it.

## Configure a host

### Claude Code

```bash
claude mcp add ferrule -- ferrule mcp serve
```

### Claude Desktop

Edit `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "ferrule": {
      "command": "ferrule",
      "args": ["mcp", "serve"]
    }
  }
}
```

If `ferrule` is not on `PATH`, use the absolute path to the console script, or:

```json
{
  "mcpServers": {
    "ferrule": {
      "command": "python3",
      "args": ["-m", "ferrule.cli", "mcp", "serve"],
      "env": { "PYTHONPATH": "/path/to/Ferrule" }
    }
  }
}
```

### Any MCP host

Any client that can launch a stdio server works: point it at `ferrule mcp serve`. The
server needs no arguments, no environment variables and no network.

## Try it by hand

```bash
printf '%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"cli","version":"1"}}}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"ferrule_contrast","arguments":{"pairs":[["#e9e7e2","#08090d"],["#4a4f5a","#0e1016"]]}}}' \
  | ferrule mcp serve
```

The second line returns both pairs with their ratios and a verdict; the second pair fails
AA at 2.32:1.

## Security

The server is stdio-only, runs with your privileges, and sends nothing off the machine.
Project files are parsed as data, never executed. No project data is included in tool
output beyond what a tool is explicitly asked to measure. See
[SECURITY.md](SECURITY.md) for the full posture.

## Limitations

- No HTTP transport. Adding one means solving authentication and TLS, which is out of
  scope for a local tool.
- The server does not stream partial results; each tool call returns one complete payload.
- Browser-based tools are not exposed over MCP in this release. Run `ferrule browser`
  directly when you need rendered measurements.
