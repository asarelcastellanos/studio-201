# PR body

Write the body to `.studio/pr/<slug>.md`, then run `studio.py prcheck --title "<title>" --body <file>`. Keep it under 40 lines and the title at 50 characters or fewer, since the title becomes the squash subject. Use these headings in this order and drop empty ones:

```
## Why
## Root cause    (fix only)
## What changed
## Claims        (medium; large links the spec)
## Not doing
## QA
```

## Fix, small

The proof is the command output.

```
## Why
Fixes #42. Checkout with an empty cart returns 500.

## Root cause
`cartTotal()` divides by `items.length`, which is 0 for an empty cart, so the
total is NaN and the handler throws. Introduced in 3f2a1c9 "Add average item
price" (found by git bisect, no PR).

## What changed
`cartTotal()` returns 0 for an empty cart. The handler returns 400 "cart empty".

## QA
repro:  node --test test/empty-cart.test.js
before: 1 failed   after: 1 passed
suite:  12 passed (was 11)
```

## Fix, medium

Claims carry a proof and quote the owner's grill answers as "I said".

```
## Why
Fixes #57. Cart totals show float noise, such as 0.30000000000000004.

## Root cause
Prices are dollars as floats and `total()` sums them, so binary rounding
leaks into the response.

## What changed
Prices are stored and summed as integer cents. The API adds `total_cents`
and keeps `total` as a 2-decimal string.

## Claims
### C1. Totals have no float noise
I said: "keep total for old clients, add cents"
Proof:  node --test test/float-total.test.js
Needs:  test

## Not doing
Currency other than USD.

## QA
(the table `studio.py qa` prints)
```

## Feature, small

```
## Why
Riders want the stop list sorted by delay.

## What changed
`/api/stops?sort=delay` sorts stops by delay, worst first.

## QA
proof:  node --test test/stops-sort.test.js
before: 1 failed   after: 1 passed
suite:  14 passed (was 13)
```

## Feature, medium

```
## Why
Fixes #61. Buyers want to save a cart and come back to it.

## What changed
`POST /api/carts/:id/save` stores the cart for 30 days. `GET` restores it.

## Claims
### C1. A saved cart comes back
I said: "30 days is enough"
Proof:  node --test test/save-cart.test.js
Needs:  test

## Not doing
Sharing a saved cart.

## QA
(the tables `studio.py qa --id C1` prints)
```

## Feature, large slice

The claims live in the spec. The PR names which ones this slice proves.

```
## Why
Fixes #14. Part of #11, slice 1 of 3.

## What changed
Checkout rejects an empty cart with 400 "cart empty".

## Claims
C1 from docs/specs/cart-checkout.md
Proof:  node --test test/checkout-empty.test.js

## Not doing
Total display (#15).

## QA
(the table `studio.py qa --id C1` prints)
```

## Rules

- `Fixes #N` goes in `## Why` when the run started from issue N. GitHub closes the issue on merge.
- Fix: name the commit or PR that bisect found in `## Root cause`.
- Fix: state the winning hypothesis in `## Root cause`. The others stay in `state.json`.
- Feature: a PR has no `## Root cause`. A slice PR says which slice it is and which issue it closes.
- Text evidence goes inline, so the PR reads without opening files.
