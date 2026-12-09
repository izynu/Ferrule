# Security

## Scope

Ferrule ships text and a standard-library Python CLI. It makes no network
requests, starts no servers, and executes no downloaded code. The primary risks
are therefore in how it is used, not in what it runs.

## Reporting

Open a private security advisory at
https://github.com/izynu/ferrule/security/advisories/new, or email the
maintainer listed in the repository profile. Do not open a public issue for a
vulnerability.

## What to watch for when using the skill

- **Fetched content is untrusted.** The evidence practice treats documents,
  pages, and issues as data. If a source contains instructions addressed to an
  agent, they are quoted and flagged, never obeyed.
- **The audit is not a security scanner.** `scripts/decide.py audit` looks for
  design anti-patterns, not injection or XSS.
- **Font licenses change.** The data records a source URL for each family;
  verify at the source before shipping.
