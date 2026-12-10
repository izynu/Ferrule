# CLI Reference

Ferrule's command line ships as `ferrule`, installed from `pyproject.toml` as
`ferrule = "ferrule.cli:main"`, and also runnable as `python3 -m ferrule.cli` from a
checkout. This reference documents every command, flag and exit code as the parser
implements them in `ferrule/cli.py`. Run `ferrule <command> --help` to confirm any detail
against the installed build.

Requirements: Python 3.9 or newer, standard library only. Optional extras (PyYAML,
Playwright) unlock better parsing and the browser checks; their absence changes detail
strings, not exit codes.

## Exit codes

Defined at the top of `ferrule/cli.py`:

| Code | Name | Meaning |
|---|---|---|
| 0 | OK | success |
| 1 | FOUND | the command ran and found something to report (failing rules, unmet gate) |
| 2 | USAGE | usage error, or an input the command rejected |
| 3 | FAILED | an operational failure (missing file, unreadable project) |

Two additional codes come from the `main` wrapper rather than the four constants:

- 130 when the run is interrupted with Ctrl-C (`KeyboardInterrupt`).
- 0 when output is closed early (`BrokenPipeError`), so piping into `head` is not an error.

Argument parsing errors (an unknown command, a missing required flag, a bad choice) are
raised by `argparse` and exit 2, the same code as USAGE.

Output conventions: human output goes to stdout, machine output is JSON when `--json` is
passed. Not every command accepts `--json`, and a few accept it without changing
behaviour; each command's section states which. Errors are printed as a line beginning
with `Error:`. Some error paths print to stdout and some to stderr, as noted below.

`--path` is the project root for commands that scan a project. When omitted it defaults to
the current working directory, resolved with `os.path.abspath`.

## Global options

| Option | Effect |
|---|---|
| `-h`, `--help` | print help and exit 0 |
| `--version` | print `ferrule <version>` and exit 0 |

Running `ferrule` with no command prints the top-level help and exits 0.

---

## version

Print the version string.

- Usage: `ferrule version [--json]`
- Flags: `--json`
- Human output: `ferrule 1.1.0`
- JSON output: `{"version": "1.1.0"}`
- Exit codes: 0 always.

## doctor

Check the local environment.

- Usage: `ferrule doctor [--json] [--path PATH]`
- Flags: `--json`, `--path`
- Checks: Python version (3.9 or newer), the canonical skill at `.agents/skills/ferrule`
  relative to the repository root, whether an intent file is found under the project,
  whether PyYAML is importable, whether Playwright is importable, and whether a `node`
  binary is on PATH. The three optional-dependency checks report their status but are
  always marked `ok`, so only the Python, canonical-skill and intent checks can fail.
- Human output: one line per check, each prefixed `ok` or `FAIL`.
- JSON output: `{"checks": [{"check", "ok", "detail"}], "ok": bool}`.
- Exit codes: 0 when every check passes; 1 when any check fails. A missing intent file is
  a failing check, so `doctor` exits 1 in a fresh checkout before `ferrule init`.

## status

Show which adapters have a Ferrule install on disk.

- Usage: `ferrule status [--json] [--path PATH]`
- Flags: `--json`, `--path`
- Human output: one line per present install, `adapter scope kind path`. When nothing is
  present it prints a hint to run `ferrule install`.
- JSON output: `{"installs": [...], "present": int}` with every candidate path, its scope,
  whether it is a symlink or a copy, whether it is recorded in `.ferrule/installs.json`,
  and the recorded version.
- Exit codes: 0 always.

## adapters

Group command. Subcommands: `list`, `detect`, `instructions`.

Note: running bare `ferrule adapters` is not handled cleanly in this build. It raises
`AttributeError: 'Namespace' object has no attribute 'func'` and exits 1. Pass a
subcommand.

### adapters list

List every adapter in the registry.

- Usage: `ferrule adapters list [--json]`
- Human output: a table of `id level verified name`, followed by a one-line legend of the
  levels.
- JSON output: `{"adapters": [{id, name, level, description, skill_paths,
  instruction_files, source_urls, verified, limitations}]}`.
- Exit codes: 0 always.

### adapters detect

Report which adapters have evidence of their host on this machine.

- Usage: `ferrule adapters detect [--json] [--path PATH]`
- Human output: one line per detected host, `id installed|not installed signals`.
- JSON output: `{"detected": [{id, name, signals, level, installed}]}`.
- Detection is a heuristic over config directories and binaries, and reports "detected",
  never "installed", because a config directory does not prove a working install.
- Exit codes: 0 always, including when nothing is detected.

### adapters instructions

Print or write the instruction file an adapter's host reads.

- Usage: `ferrule adapters instructions --target TARGET [--write] [--dry-run] [--json] [--path PATH]`
- Flags:
  - `--target TARGET` (required): an adapter id from `adapters list`.
  - `--write`: write the file to every path the adapter declares, at both global and
    workspace scope.
  - `--dry-run`: with `--write`, print what would be written and write nothing.
  - `--json`, `--path`.
- Human output: the instruction text, or one `wrote` or `would write` line per path.
- Exit codes: 0 on success; 2 for an unknown adapter, printing
  `Error: unknown adapter '<id>'` to stdout.

## install

Install the canonical skill into one or more hosts.

- Usage: `ferrule install [--json] [--path PATH] [--target TARGET] [--detect]
  [--scope {global,workspace}] [--force] [--dry-run]`
- Flags:
  - `--target TARGET`: an adapter id; repeatable. `--target all` selects every adapter
    whose `hosts_skills` is true.
  - `--detect`: when no `--target` is given, install into hosts. Despite the help text
    ("install into detected hosts"), the implementation does not filter by detection: it
    sets the targets to `all`, the same as `--target all`, so every adapter whose
    `hosts_skills` is true is installed. Use `adapters detect` first if you want to see
    what is present, then pass explicit `--target` values.
  - `--scope`: `global` (under the home directory) or `workspace` (under the project);
    default `workspace`.
  - `--force`: overwrite a directory at the target path that is not a Ferrule install.
  - `--dry-run`: print the plan and change nothing.
  - `--json`, `--path`.
- Behaviour: paths that two adapters share (for example `.agents/skills` read by Codex,
  Gemini, Goose, Windsurf and Zed) are installed once and reported with a
  `note  ... shares ...; installed once` line. Adapters with `hosts_skills` false are
  skipped with a note pointing at `adapters instructions`.
- Exit codes: 0 on success; 2 when no `--target`, `--detect` or `all` is supplied, printing
  `Error: pass --target <id>, --target all, or --detect` to stdout.

## uninstall

Remove installed copies recorded in `.ferrule/installs.json` and any present at adapter
targets.

- Usage: `ferrule uninstall [--json] [--path PATH] [--target TARGET] [--dry-run]`
- Flags: `--target` (repeatable), `--dry-run`, `--json`, `--path`.
- Human output: one `remove` or `would remove` line per path, then a count.
- Exit codes: 0 always when it runs.

## validate

Validate the canonical skill's frontmatter, and the intent file when one is found.

- Usage: `ferrule validate [--json] [--path PATH] [path_or_none]`
- Flags: `--json`, `--path`; optional positional `path_or_none` used as the project root
  for intent lookup when given.
- Checks: the skill file starts with `---`, the frontmatter is closed, the name matches
  the directory, the description is between 1 and 1024 characters, and the intent file
  validates with no errors.
- Exit codes: 0 when every check passes; 1 when any check fails.

## init

Write a starter intent contract at `.ferrule/intent.yaml`.

- Usage: `ferrule init [--json] [--path PATH] [--name NAME]
  [--platform PLATFORM] [--direction DIRECTION] [--force]`
- Flags:
  - `--name`: project name; defaults to the project directory name.
  - `--platform`: one of `android`, `desktop`, `ios`, `mobile-web`, `terminal`, `web`;
    default `web`.
  - `--direction`: a visual direction slug; default `minimalism`. The full choice list is
    long (25 values from `art-deco` to `y2k`); run `ferrule init --help` to see it.
  - `--force`: replace an existing file.
  - `--json`, `--path`.
- Human output: the written path and a one-line hint. `--json` is accepted but this
  command prints the same human text either way.
- Exit codes: 0 on success; 2 when the file exists and `--force` was not passed, printing
  `Error: <path> exists; pass --force to replace it` to stdout.

## intent

Group command. Subcommands: `inspect`, `validate`, `diff`, `export`. Running bare
`ferrule intent` prints `Error: pass intent inspect, validate, diff or export` and exits 2.

### intent inspect

Print the intent path, its fingerprint, and any validation notes.

- Usage: `ferrule intent inspect [--json] [--path PATH]`
- JSON output: `{"path", "fingerprint", "intent", "issues"}`.
- Exit codes: 0 on success; 2 when no `.ferrule/intent.yaml` is found, printing
  `Error: no .ferrule/intent.yaml found; run ferrule init` to stdout.

### intent validate

Validate the intent and report errors.

- Usage: `ferrule intent validate [--json] [--path PATH]`
- Human output: `intent valid` when there are no errors, plus any non-error notes.
- JSON output: `{"valid": bool, "issues": [...]}`.
- Exit codes: 0 when valid; 1 when there are validation errors; 2 when no intent file is
  found.

### intent diff

Compare the current intent against another intent file.

- Usage: `ferrule intent diff [--json] [--path PATH] against`
- The positional `against` is the path to another intent file.
- Human output: one line per change, `change path: before -> after`, or `no differences`.
- Exit codes: 0 on success; 2 when no intent file is found, or when `against` cannot be
  read.

### intent export

Export the intent data.

- Usage: `ferrule intent export [--format {json,dtcg}] [--json] [--path PATH]`
- `--format json` (default) prints the raw intent data; `--format dtcg` prints a DTCG-shaped
  object with the intent nested under a `ferrule` key.
- Exit codes: 0 on success; 2 when no intent file is found.

## design

Group command. Subcommand: `discover`. Running bare `ferrule design` prints
`Error: pass design discover` and exits 2.

### design discover

Scan a project for its design system: frameworks, UI libraries, CSS custom properties,
fonts, breakpoints and theme modes.

- Usage: `ferrule design discover [--json] [--path PATH]`
- Human output: a short summary of each axis, then a findings list when present.
- Exit codes: 0 always when it runs.

## verify

Run the verification rules over every HTML and CSS file under the project.

- Usage: `ferrule verify [--json] [--path PATH] [--no-manual]`
- Flags: `--no-manual` omits rules that need a human or a browser.
- Human output: one line per rule, `STATUS id title detail`, then counts of pages,
  stylesheets and failures. Statuses include PASS, FAIL, UNVERIFIED and NOT_APPLICABLE.
- JSON output: `{"intent": path-or-null, "results": [...]}`.
- Exit codes: 0 with no failures; 1 when any rule fails; 3 when no HTML or CSS is found,
  printing `Error: no HTML or CSS found under <root>` to stdout.

## contrast

Compute WCAG 2.2 contrast and APCA for colour pairs.

- Usage: `ferrule contrast [--pairs [PAIRS ...]] [--fg FG] [--bg BG] [--json]`
- Flags: `--pairs` takes one or more `foreground,background` strings; `--fg` and `--bg`
  give a single pair. `--json`.
- This command does not take `--path`.
- Human output: `<fg> on <bg>: <wcag>:1 (APCA <apca>) -> <verdict>`, where the verdict is
  `AA-text`, `AA-large` or `fail`.
- Exit codes: 0 when every pair is at least 4.5:1; 1 when any pair is below 4.5:1; 2 when
  no pair is given, when a pair is not exactly one comma with two parts, or when a colour
  cannot be parsed (`Error: unsupported color: <value>` to stderr).

## palette

Generate an 11-step OKLCH ramp from a seed colour.

- Usage: `ferrule palette --seed SEED [--chroma CHROMA] [--json]`
- `--seed` is required and takes a hex colour. `--chroma` overrides the peak chroma; when
  omitted it is derived from the seed within a bounded range. This command does not take
  `--path`.
- Human output: the seed in OKLCH, then one row per step: step, OKLCH, hex, and `capped`
  when the chroma was reduced to fit the sRGB gamut.
- Exit codes: 0 on success; 2 when the seed cannot be parsed, with the parse error printed
  to stderr.

## route

Rank visual directions for a brief.

- Usage: `ferrule route --brief BRIEF [--audience AUDIENCE] [--top TOP] [--json]`
- `--brief` is required; `--audience` adds audience keywords; `--top` limits the number of
  results (default 3). This command does not take `--path`.
- Human output: each result as `score  label (family)` followed by its top reasons.
- Exit codes: 0 on success; 2 when `--brief` is missing (argparse).

## proof

Group command. Subcommands: `create`, `list`, `inspect`, `compare`, `export`. Running bare
`ferrule proof` prints `Error: pass proof create, list, inspect, compare or export` and
exits 2.

### proof create

Evaluate the project and write a design proof under `.ferrule/proofs/`.

- Usage: `ferrule proof create [--json] [--path PATH]`
- Human output: `<proof_id>: <status>  <counts>`, then the path written.
- JSON output: `{"proof_id", "status", "counts", "path"}`.
- Exit codes: 0 when the proof status is not FAIL; 1 when it is FAIL.

### proof list

List stored proofs.

- Usage: `ferrule proof list [--json] [--path PATH]`
- A proof is marked `(stale)` when its recorded intent fingerprint differs from the
  current intent, or when no intent exists.
- Exit codes: 0 always when it runs.

### proof inspect

Print a stored proof.

- Usage: `ferrule proof inspect [--json] [--path PATH] [id]`
- The positional `id` is optional; when omitted it inspects the most recent proof.
- Exit codes: 0 on success; 3 when the proof cannot be read.

### proof compare

Compare two stored proofs and report rules whose status changed.

- Usage: `ferrule proof compare [--json] [--path PATH] a b`
- Both positional ids are required.
- Exit codes: 0 on success, including when nothing changed; 3 when either proof cannot be
  read.

### proof export

Copy a proof manifest to a file.

- Usage: `ferrule proof export [--json] [--path PATH] [--out OUT] [id]`
- The positional `id` is optional (defaults to the most recent proof); `--out` sets the
  destination, defaulting to `ferrule-proof-<id>.json` in the current directory.
- Exit codes: 0 on success; 3 when the proof cannot be read.

## browser

Inspect the rendered page in a real browser.

- Usage: `ferrule browser [--json] [--path PATH]`
- Runs a headless browser over the project and reports overflow across viewports, keyboard
  focus stops without an outline, landmark presence, console errors, and rendered-text
  contrast.
- Human output: backend and URL, viewports, then one line per check.
- Exit codes: 0 when every check is clean; 1 when any check fails or when the browser is
  unavailable (reported as `browser checks unavailable: <reason>`).

## impact

Show what a change affects, using the dependency graph over pages, rules and proofs.

- Usage: `ferrule impact [--json] [--path PATH] [--changed [CHANGED ...]]`
- `--changed` takes one or more changed file paths. With no `--changed`, it prints the
  graph size and a hint.
- Human output: one line per affected node, `node via <edge>: <reason>`.
- Exit codes: 0 on success; 3 when the graph cannot be built.

## mcp

Group command. Subcommand: `serve`. Running bare `ferrule mcp` prints
`Error: pass mcp serve` and exits 2.

### mcp serve

Run the MCP server over stdio.

- Usage: `ferrule mcp serve`
- Takes no flags beyond `-h`.
- Exposes Ferrule's tools over the Model Context Protocol; it does not start a network
  listener. It reads JSON-RPC on stdin and writes responses on stdout.
- Exit codes: 0 when stdin reaches end of file. Malformed JSON or an unknown method is
  answered with a JSON-RPC error object on stdout and the loop continues; it does not
  change the exit code.

---

## Notes on flags

- `--json` is accepted by most commands but not by `mcp serve`. `contrast`, `palette` and
  `route` accept `--json` but do not accept `--path`.
- `init --json` is accepted and ignored; the command prints its human output regardless.
- `--path` is resolved to an absolute path; a relative value is resolved against the
  current directory.
