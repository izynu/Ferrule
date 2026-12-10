# Security and privacy

Ferrule runs locally and treats every project it reads as untrusted input. This page
states what it does, what it deliberately does not do, and where the boundaries are.

## Data handling

- **No network access at runtime.** The engine, the CLI, the MCP server and the installer
  make no outbound requests. Browser verification loads only `127.0.0.1`.
- **No telemetry.** Nothing is counted, reported, or phoned home. There is no opt-in
  switch because there is nothing to switch on.
- **No secrets are read.** Ferrule reads HTML, CSS, JSON and Markdown. It does not read
  `.env`, credentials, or environment variables other than the ones a shell already
  provides.
- **Proofs stay local.** A proof is written under `.ferrule/proofs/` in the project. It
  records intent, rule results, and environment. It does not record your source files,
  only paths relative to the project root.

## Untrusted input

Project files are data, not instructions.

- The intent parser accepts a strict YAML subset and raises on anything outside it
  rather than guessing.
- The discovery scanner never executes project code. It reads text and matches patterns.
- A file named to look like a Ferrule config cannot cause Ferrule to run a command.
- Browser inspection evaluates a fixed probe script over the page's DOM. It does not
  evaluate strings found in the page.

## Filesystem safety

- Every write goes through an explicit path that the caller supplied.
- The installer refuses to overwrite a directory that is not a Ferrule install unless
  `--force` is passed, and it records every path it created in
  `.ferrule/installs.json`.
- Uninstall removes only paths that are in that record or that contain a `SKILL.md`.
- Symlinks are used only when the source and destination share a filesystem; otherwise
  the installer copies.
- The MCP server's only writing tool, `ferrule_create_proof`, refuses unless the caller
  passes `confirm: true`. Everything else is read-only.

## The MCP server

- **stdio only.** The server speaks JSON-RPC over standard input and output. There is no
  socket, no port, and no way to reach it from another machine.
- **No request forgery surface.** In the stateless revision every request declares its
  protocol version, which is checked before dispatch.
- **Bounded output.** Errors are returned as data. A crashing tool never takes the
  connection down, and a malformed line is answered with a JSON-RPC error rather than a
  traceback.
- **No project data leaves the machine.** Tool results are written to the same stdout
  the host already reads.

If you expose MCP over HTTP yourself, authentication, TLS and rate limiting are yours to
add. Ferrule does not ship an HTTP transport for exactly that reason.

## Supply chain

- The Python package has **zero runtime dependencies**. PyYAML, Playwright and axe are
  optional extras that the code detects and degrades around.
- The optional Node probe depends on `playwright-core`, pinned in
  `integrations/playwright/package.json`. It never runs with elevated privileges.
- CI installs only from `pyproject.toml`, builds a wheel, and does not publish.

## Reporting a vulnerability

Open a private advisory at
`https://github.com/izynu/Ferrule/security/advisories/new`. Do not open a public issue for
a vulnerability. Include the version, the command, and a minimal reproduction.

## What Ferrule is not

Ferrule is not a security scanner and not a compliance certification. Its rules cover
design and accessibility. A clean proof means the design rules it can check passed; it
says nothing about whether the application is secure.
