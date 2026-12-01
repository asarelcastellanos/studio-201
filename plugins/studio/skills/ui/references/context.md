# Context

How `/ui` learns what it is designing before it designs. Look facts up. Ask only for intent. State every inferred choice back and get a yes.

## 1. Assumptions block

Run `python3 -I <skill>/scripts/detect.py <project> --text` first. Then show this block and wait for a yes or a correction. Never start the next step on an unconfirmed assumption.

```
Assumptions, reply "yes" or correct by line
1 Job       redesign            src/app/checkout/page.tsx exists
2 Target    checkout page       from your request
3 Platform  web                 package.json: next, tailwindcss (detect.py)
4 Stack     Next.js 16, Tailwind v4, shadcn/ui
5 Run with  npm run dev, http://localhost:3000/checkout
6 Context   DESIGN.md found, PRODUCT.md missing (I'll draft it)
```

| Line | How it is found | Ask instead when |
| --- | --- | --- |
| Job | The target exists in the code or as a running screen: redesign. Nothing exists yet: create. `audit` in the request: audit only | The request names both, or the target is unclear |
| Target | The request, matched to a route, file, view or scene | Two or more matches |
| Platform | `.studio/config.json` `adapter`, else `detect.py` | `detect.py` reports more than one platform, or none |
| Stack | `detect.py` stack list, lockfile, framework config | Never ask. Say "unknown" and read more files |
| Run with | The platform pack, section 5 | The pack's command fails |
| Context | `DESIGN.md` and `PRODUCT.md` at the project root | Never ask |

## 2. Facts to look up, never ask

| Fact | Where |
| --- | --- |
| Tokens | `detect.py` `tokens` list, then the platform pack, section 4 |
| Fonts | Font files in the repo, font declarations in tokens or styles |
| Components | `detect.py` `components` list and the component folder |
| Brand assets | Logo, icon and app icon files |
| Real copy | README, existing screens, string tables, marketing pages |
| Current look | Screenshots from the platform pack's render command |
| Audience hints | README, landing copy, issue tracker titles |
| References already saved | `docs/design/references/` |

## 3. Intent questions

Ask one question at a time. Each has a recommended answer that "yes" accepts. Skip a question when a fact or an earlier answer settles it. Ask at most 7.

| # | Question | Recommended answer from | Skip when |
| --- | --- | --- | --- |
| 1 | What exactly are we designing: one screen, a flow, a component or a whole app? | The request | The request names one screen or component |
| 2 | Who uses it, in what situation, and what job are they doing? | `PRODUCT.md`, README, copy | `PRODUCT.md` answers it and you confirm it is current |
| 3 | What one action or outcome means it worked? | The primary action found in the code | `PRODUCT.md` names it |
| 4 | Keep the current look, extend it or replace it? | Keep when tokens exist, new when none do | Redesign. The audit answers it with a depth |
| 5 | Any references to match or avoid: screenshots, URLs, Figma or pen.dev links, apps? | The platform's own guidelines for native work | The owner already gave references |
| 6 | Which constraints bind: languages, right-to-left, devices, sizes, dark mode, brand rules? | WCAG 2.2 AA (always), dark mode on, the platform pack's default sizes | `PRODUCT.md` lists them |
| 7 | Is the content real, or may I use marked placeholders? | Real content from the repo | Real content exists |

WCAG 2.2 AA is never a question. It is always on.

Save each reference to `docs/design/references/` with a one-line note on what to take and what to avoid.

## 4. PRODUCT.md

Product truth. Written once, confirmed each run with "still right?". Draft it from the answers, show it, write it only after a yes.

```markdown
# Product

## Who and why
Parents planning the week's shopping on a phone, often one-handed.

## Job
Make a list and share it with the household in under a minute.

## Success
A shared list within 60 seconds of opening the app.

## Kind
Consumer utility (see rules.md, product kinds)

## Voice
Plain and warm. Sentence case. No exclamation marks.

## Constraints
- WCAG 2.2 AA
- English and Spanish
- iOS and web

## Facts we may state
- Free for up to 5 people (pricing page)
```

"Facts we may state" lists only claims with a source in the repo. Everything else is a marked placeholder.

## 5. DESIGN.md

The visual system, in Google's open DESIGN.md format, so other tools can read it. YAML front matter holds tokens found in code or approved by the owner. Never invent a token value that the code doesn't have unless the owner approved it in a direction.

Sections, in this order, each optional: Overview, Colors, Typography, Layout, Elevation and Depth, Shapes, Motion and Micro-interaction, Voice and Content Strategy, Components, Do's and Don'ts. `/ui` adds `## Waivers` at the end.

```markdown
---
name: Acme
platform: web
mode: operate
colors:
  primary: "#2f6f4f"
  text: "#1a1a1a"
  surface: "#ffffff"
typography:
  body:
    fontFamily: "system-ui, sans-serif"
    fontSize: "16px"
spacing: [4, 8, 12, 16, 24, 32, 48]
rounded:
  control: "6px"
---

## Overview
Calm, dense lists. Green marks the one action that matters on each screen.

## Colors
Primary on surface is 5.9:1 (contrast.py). Text on surface is 17.4:1.

## Do's and Don'ts
- Do keep one primary button per screen.
- Don't use gradients.

## Waivers
| Date | Rule | Screen | Evidence |
| --- | --- | --- | --- |
| 2026-12-01 | R33 | Pricing | Three plans need equal weight, owner approved |
```

Every color pair in Colors carries its contrast ratio from `contrast.py`.

## 6. Design apps as inputs

Code first is the default. When the owner gives a link, read it as a reference:

| Input | How | Source |
| --- | --- | --- |
| Figma link | Figma MCP, read tools only. Writing to Figma needs the owner's yes and a Full seat | [Figma MCP tools](https://developers.figma.com/docs/figma-mcp-server/tools-and-prompts/), [Figma seats](https://help.figma.com/hc/en-us/articles/32132100833559) |
| pen.dev `.pen` file | Read the JSON in the repo | same |
| Screenshot or URL | Read the image or open the URL in the browser tool and screenshot it | same |
| Claude Design export | Read the HTML export | same |

Never install a design app, sign in or spend money without the owner's yes.
