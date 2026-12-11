# Catalogue data

`catalogue-*.json` is a queryable subset of the
[ui-ux-pro-max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) catalogue:
visual styles, product archetypes, colour systems, type pairings, UX guidelines,
charts, motion, icons, landing sections and app components.

Each file records its `source`, the `source_file` it came from, and its `count`.
`catalogue-index.json` lists every domain, its columns, and the label column.

## What was kept

Only the columns Ferrule queries. Long prose columns were truncated or dropped to keep
the whole set under 320 KB, which matters because the package ships it.

| Domain | Rows | What it answers |
|---|---|---|
| style | 89 | Which visual direction fits this product |
| product | 194 | What a given kind of product usually needs |
| colour | 194 | A starting palette by product type |
| typography | 74 | A heading and body pairing by mood |
| ux | 141 | A specific usability rule for a specific issue |
| chart | 25 | Which chart answers which question, and when not to use it |
| motion | 20 | What to animate, and how much |
| icon | 105 | Which icon set suits which surface |
| landing | 34 | Section patterns and their order |
| app | 32 | Interface component conventions |
| reasoning | 194 | The decision rule behind a UI category |

## Licence

The upstream catalogue is someone else's work. Its repository licence applies; read it
before redistributing this subset. Ferrule's own code and prose are MIT. If the upstream
licence changes, this directory must be regenerated or removed.

## Regenerating

The extraction is not committed as a script, because it depends on the upstream repo
being present. The shape is recorded here: parse each CSV, take the label column and
the searchable columns, drop rows with an empty label, and write one JSON file per
domain with `source`, `source_file`, `count` and `rows`.

## What this is not

A catalogue is a starting point, not an answer. A row tells you that a "Financial
Dashboard" style exists and what it suits; it does not know your product, your users, or
whether the style fits the brand. The plan command and the gates still have to agree.
