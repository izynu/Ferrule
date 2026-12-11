# Catalogue data

The CSV files here are a trimmed copy of the
[UI UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) catalogue,
read by `ferrule/engine/lookup.py`. They exist so a query such as `ferrule lookup
--domain style --query "fintech dashboard"` returns rows instead of prose.

Source repository: https://github.com/nextlevelbuilder/ui-ux-pro-max-skill
Source directory: `cli/assets/data/`, commit `95b29e8`.
Licence: MIT, Copyright (c) 2024 Next Level Builder. The upstream `LICENSE` applies to
these files; Ferrule's own code and prose remain MIT. Read the upstream licence before
redistributing this subset.

## Files

| File | Domain | Rows | Key column |
|---|---|---|---|
| `styles.csv` | style | 89 | Style Category |
| `products.csv` | product | 194 | Product Type |
| `colors.csv` | colour | 194 | Product Type |
| `typography.csv` | typography | 74 | Font Pairing Name |
| `ui-reasoning.csv` | reasoning | 194 | UI_Category |
| `charts.csv` | chart | 25 | Data Type |
| `motion.csv` | motion | 20 | Category |
| `ux-guidelines.csv` | ux | 141 | Issue |
| `icons.csv` | icon | 105 | Icon Name |
| `landing.csv` | landing | 34 | Pattern Name |
| `app-interface.csv` | app | 32 | Issue |

Row counts match the upstream files. Total size is about 515 KB.

## What was kept

Only columns the lookup queries, plus the columns a reader needs after a hit. Prose
columns with no search value (implementation checklists, GSAP snippets, font Tailwind
configs, the deprecated accessibility grade) were dropped. Some columns that are not
searched are retained so a result is useful on its own, for example `Primary Colors` in
`styles.csv` and `Accessibility Notes` in `charts.csv`.

Dropped in particular: `styles.csv` `Design System Variables`, `Implementation
Checklist`, `Do Not Use For` and `rtl_level`; `ui-reasoning.csv` `Confidence`;
`icons.csv` `Allowed Contexts`; and every `No` row counter.

If a query needs a dropped column, recopy that file from the source directory rather
than editing here.

## Regenerating

There is no committed extraction script, because it depends on the upstream checkout
being present. The shape is: read each CSV with the csv module, select the header list
recorded in the `Domain` definitions in `ferrule/engine/lookup.py`, and write it back
with `lineterminator="\n"`. Keep the upstream row order. The lookup sorts ties on the
key column, so row order does not affect results, but it does keep diffs readable.

## What this is not

A catalogue is a starting point. A row tells you that a "Financial Dashboard" style
exists and what it suits; it does not know your product, your users, or whether the
style fits the brand. The plan command and the gates still have to agree.

`routes.json` in this directory is Ferrule's own data and is not part of this subset.
