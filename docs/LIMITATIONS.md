# Limitations

What Ferrule does not do, and why. Each entry says what is missing, what exists instead,
and what it would take to close the gap.

## Not implemented

### Native and mobile verification

Ferrule verifies web interfaces only. The engine has a platform-neutral rule layer and a
`platform` field in the intent contract, but there are no adapters that drive a simulator,
emulator, or device.

- **Exists instead:** web verification through Chromium, and platform guidance in
  `references/` for React Native, Flutter, SwiftUI, Jetpack Compose, and terminal UIs.
- **Would take:** per-platform drivers (XCUITest, Espresso, Flutter driver), a rule subset
  each platform can answer, and a proof format that records which platform was exercised.

### axe and Lighthouse are heuristics, not audits

`ferrule browser` runs axe-core when it is installed and reports its violations.
`ferrule perf` runs Lighthouse when it is installed.

Automated findings are a floor. They miss focus order, reading order, whether an
alternative is *useful*, and whether a label *describes* the control. A clean axe run means
"no automatable rule fired", not "accessible". Ferrule says this in its output rather than
printing a compliance claim.

### A design proof is evidence, not certification

A proof records what ran, against which intent, in which environment. It does not prove
the interface is good, only that the rules Ferrule can check were checked. The `UNVERIFIED`
status exists precisely so a missing check is never counted as a pass.

## Environment-specific notes

### Python Playwright

Some Linux distributions ship `python3-playwright` without its `driver/` directory, so the
binding imports and cannot launch anything. Ferrule probes rather than assumes: it tries
the running interpreter, `FERRULE_PYTHON`, `~/.ferrule/venv`, then the bundled Node probe,
and prints which backend produced the numbers.

It can also build its own backend. `ferrule browser --provision` creates
`~/.ferrule/venv` and installs Playwright there, once; after that the Python path works
without Node. Set `FERRULE_AUTO_VENV=1` to allow the same on demand. Nothing is installed
unless you ask.

```bash
ferrule browser --provision
ferrule doctor          # shows which backend is in use
```

### Browser dependencies

The Node probe needs `playwright-core`; axe needs `axe-core`; performance needs
`lighthouse`. All are pinned in `integrations/playwright/package.json`. Without them the
corresponding checks return `available: false` with a reason.

## Deliberate scope decisions

### No telemetry, ever

There is no opt-in either. The engine makes no network calls at runtime.

### MCP over HTTP is loopback by default

A non-loopback bind requires both `--allow-remote` and a token. TLS is left to a proxy on
purpose: a self-signed certificate trains people to click through warnings, which is worse
than a documented proxy step.

### No plugin execution

Adapters are declarative. Ferrule does not load arbitrary Python from a project, so a
malicious repository cannot execute code by looking like a Ferrule plugin.

## Measurement caveats

- Lighthouse scores vary with host load. Two consecutive mobile runs of this site scored 73
  and 74; treat a single number as a sample, not a grade.
- Rendered contrast is measured on the colour Chromium reports, including `oklab()`. Text
  over an image or gradient is reported as unmeasurable rather than guessed.
- The trigger eval scores the skill description with a lexical proxy, not a model.

## Reporting a gap

Open an issue at `https://github.com/izynu/Ferrule/issues` with the version, the command,
and the output. A limitation you hit that is not on this page is a bug in this page.
