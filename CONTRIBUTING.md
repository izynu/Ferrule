# Contributing

Small, reviewable changes. Every change must leave the repository passing its
own audit.

## Before you open a pull request

```bash
python3 scripts/build_site.py
python3 scripts/audit.py
python3 scripts/check_contrast.py
```

All three must pass. If you changed a page, render it at 360px and at 1280px
and confirm there is no horizontal scroll.

## Rules for content

- No claim without a source, or an explicit "unverified" label. This applies to
  prose, examples, and the site.
- No fabricated metrics, testimonials, or customer logos, ever, including in
  examples.
- Prose is plain and specific. No em dashes in interface copy; use a comma, a
  colon, or a period.
- No emoji in markup or interface text.
- Changes to a style direction must update both the routing table and
  `data/routes.json`, so the tool and the prose cannot drift.

## Rules for data

- Font records keep an https source URL. Unverifiable fields are `null`, never
  guessed.
- Pairings reference slugs that exist in `data/fonts.json`; no self-pairings.
- Routes keep both `use_when` and `avoid_when`. A direction with no avoid
  condition is not finished.

## Commit messages

One line, imperative, stating the reason. Example: `tighten the muted token to
pass 4.5:1 on surface`.

## License

By contributing you agree to license your work under the MIT License.
