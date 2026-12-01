# Grill with docs

The shared grill rules still hold: rounds of independent questions, a recommended answer for each, facts looked up instead of asked, and no code until the owner says go.

## Topics

Every topic closes before the wireframe starts. An open topic blocks the stage.

| Topic | Answer feeds |
| --- | --- |
| Problem and who has it | `product.md` |
| The MVP and what's not in it | `product.md`, then the first milestone |
| 3 to 5 core journeys | The wireframe screens |
| Platform: web, iOS, both. For web, responsive or desktop only | The adapter, `widths` |
| Stack | An ADR |
| Data, integrations and auth | ADRs when they pass the gate |
| Constraints: budget, hosting, deadline | `product.md` |
| How the MVP counts as done | `product.md` "Done when", the release stage |

## Scope

The first version is always the MVP (minimum viable product). The owner names it.

- For each item the owner wants in the MVP, ask whether a user could get the core value without it. If yes, it moves to Later.
- Later ideas are one line each in the tracker (`studio.py tracker later "<idea>"`). They get no issues until their version's grill.
- After the grill, a new idea goes to Later by default. It enters this version only with the owner's yes, and you say what it delays.

## Versioning walkthrough

Show this once and ask the owner to name the MVP.

```
0.1.0  MVP        the smallest thing that delivers the core value
0.1.1  patch      bug fixes only
0.2.0  minor      new features. Anything may still change
1.0.0  stable     you promise not to break users without a major bump
2.0.0  major      a breaking change
```

Recommend the MVP as `v0.1.0`, and `v1.0.0` as the first version the owner will stand behind publicly. Source: Semantic Versioning, semver.org. In 0.x anything may still change.

## Stack

Recommend what is best for the product, as a senior engineer and CTO would. Don't pick from the owner's past repos.

- Show 2 or 3 options in a table with exactly these columns: Option, Fits because, Cost/month, Scales to, You run, Your repos. Then recommend one, with the reason and the sources.
- Assume a solo developer. Monthly cost and how much there is to run count heavily.
- Assume the product should become a viable business. Each option shows what breaks first as users grow, what that costs and how hard the move to the next tier is. A cheap start that dead-ends at scale loses to one with a clear path.
- Note when an option doesn't match the owner's past repos, as information, not as a reason against it.
- Look up every price and limit, and cite the page and date.

```
| Option            | Fits because        | Cost/month | Scales to          | You run | Your repos |
|-------------------|---------------------|------------|--------------------|---------|------------|
| Astro + R2 + cron | static, daily data  | $0 to $5   | CDN, no ceiling    | 1 job   | new to you |
|                   |                     |            | for reads          |         |            |
| Next.js on Vercel | ...                 | ...        | ...                | ...     | used twice |
Recommended: Astro + R2. Reason ...
Sources: <page>, checked <date>
```

The chosen stack becomes an ADR.

## ADRs

Write one only when a choice is hard to reverse, surprising without context and the result of a real trade-off. All three must hold. 1 to 3 sentences. Format in `<skill>/../feature/references/spec.md`.

## `docs/product.md`

Written once at the end of the grill. 60 lines at most. `studio.py docscheck` checks the cap and the headings.

```markdown
# <product>
Status: v0.1.0 in progress

## Problem
LA riders can't tell how late their bus runs on a normal day.

## For
Daily Metro riders checking one or two routes.

## MVP (v0.1.0)
- A rider picks a line and sees today's delay by stop.

## Journeys
J1. Check how late my bus is right now
J2. Plan a commute around the usual delay

## Later
Rail. Alerts. Accounts.

## Constraints
Free hosting. Public Metro feeds only.

## Done when
J1 and J2 work live on the deployed site, and the checks pass.

## Decisions
Stack: Astro + R2 (ADR-0001).
```

Journey ids (J1, J2) carry into the wireframe pages, the specs and the design.
