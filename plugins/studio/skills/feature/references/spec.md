# Spec, ADRs, slices and issues

Formats for large features. `studio.py docscheck` and `studio.py ghcheck` enforce the caps and shapes.

## Doc caps

| File | When it exists | Cap |
| --- | --- | --- |
| `docs/specs/<feature>.md` | Large features only | 80 lines. Over that, split the feature |
| `docs/adr/NNNN-<slug>.md` | Hard to reverse, surprising without context and a real trade-off | 3 sentences |
| `docs/glossary.md` | A term with a project-specific meaning | 1 line per term |

- Any other file in `docs/` needs the owner's yes, saved under `docs_allow` in `.studio/config.json`.
- One fact lives in one place. A spec links to an ADR or the glossary and never restates it.
- A done spec is frozen. `docscheck --base <branch>` fails when one changes.
- README files stay at 150 lines or fewer. There is no hand-kept changelog.

## Spec

```markdown
# Cart checkout
Status: building
Issue: #11

## Goal
Signed-in buyers pay for the cart in one page.

## Claims
### C1. Empty cart can't check out
I said: "don't let people pay for nothing"
Proof:  node --test test/checkout-empty.test.js
Needs:  test

### C2. Buyer sees the total before paying
I said: "show the total first"
Proof:  open /checkout with 2 items, expect "Total $40.00"
Needs:  live

## Not doing
Coupons. Guest checkout.

## Decisions
Prices come from the server, never the client (ADR-0003).

## Open questions
none
```

- Every claim has a `Proof:` line and a `Needs:` grade.
- Open questions must say "none" before building starts. `docscheck --ready <file>` checks it.
- When the last slice merges, the status becomes `done in v0.3.0 (#12, #14, #15)`.

## ADR

```markdown
# 0003. Prices come from the server

Status: accepted 2026-12-04
Clients can be edited, and the cart once trusted a client price.
We compute every total on the server from the price table.
This costs one extra request per checkout and closes the tampering path.
```

A superseded ADR gets one line, `Superseded by: 0007`, and no rewrite.

## Slice plan

Show the owner this table before creating any issue:

```
Feature: cart checkout (large)          spec: docs/specs/cart-checkout.md

#  Slice                         Kind       Claims  About   Blocked by
1  Move pricing into price.js    prefactor  none    60      -
2  Empty cart guard              feature    C1      80      1
3  Total on /checkout            feature    C2      110     2
```

- A prefactor slice changes structure only. Its proof is the suite staying green.
- Each feature slice is vertical, from the entry point to storage, and proves at least one claim.
- Slices are about 100 changed lines. Over that, split the slice.

## Issues

Labels are only `feature`, `bug` and `prefactor`. Bodies are 25 lines at most. Titles are 50 characters or fewer.

Parent:

```markdown
Spec: docs/specs/cart-checkout.md

Buyers pay for the cart in one page. Slices are the sub-issues, in order.
```

Slice:

```markdown
Part of #11. Spec: docs/specs/cart-checkout.md

## Slice
After this, a buyer with an empty cart gets a clear error instead of a 500.

## Claims
C1. Empty cart can't check out

## Proof
node --test test/checkout-empty.test.js
Fails at base, passes at head.

## Not doing
Total display (#15).
```

Create them in order with `gh issue create`. `gh` 2.105.0 supports `--parent`, `--blocked-by`, `--label` and `--milestone` (from `gh issue create --help`).
