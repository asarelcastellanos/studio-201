# Taste rules

`/ui` loads this file in every run, on every platform. It holds the taste and anti-slop rules. Platform facts live in `platforms/<pack>.md`. Accessibility lives in `accessibility.md`. Read this file once at the start of a run and apply it at the direction, build and check steps.

## 1. Tiers

Every rule has one tier. The tier decides what a finding does to the run.

| Tier | Effect | Can it be waived |
| --- | --- | --- |
| Floor | Blocks the run. The report cannot say done while one Floor finding is open | Never. A waiver that names a Floor rule is void and the finding stays open |
| Reflex | A default that models fall into. Fix it, or waive it with stated evidence | Yes. The waiver names the rule ID, the evidence that the exception holds on this screen, and a reason that mentions this screen's content. The report lists every waiver |
| Finish | Craft detail. Reported, never blocking | Not needed. Fix it when cheap, or list it in the report |

A waiver with a boilerplate reason, such as "design choice" or "intentional", is void. Never report a check as passed without its output. A pass you did not run counts as a Floor failure.

## 2. Modes by surface

The mode sets how much expression a screen gets. Pick it from the surface being built, not from the product. A developer tool's pricing page is persuade. A fashion brand's help center is read.

| Mode | Surfaces | Density | Motion | Decoration | Type scale |
| --- | --- | --- | --- | --- | --- |
| Persuade | Landing, pricing, campaign, onboarding splash, store page | Low. One idea per screen | One authored moment per page, such as the hero entrance | Allowed in one or two content moments. Chrome stays quiet | Widest. A display size for the hero, large steps |
| Operate | App screens, dashboards, editors, settings, admin, forms, tools, game menus and HUDs | High. Scan and act fast | Feedback only. State changes, under 250ms. No entrances | None beyond the product's own data. Brand lives in small details | Narrow. 4 to 5 sizes, small steps, tabular numbers |
| Read | Docs, articles, guides, changelogs, help | Medium. Long text at a set measure | Almost none | None. Typography carries it | Medium. Clear heading levels, body tuned for long reading |
| Experience | Portfolio, gallery, demo reel, game title screen | Varies. The work leads | Free, if it serves the work and has a reduced-motion path | The work is the decoration. Interface recedes | Free, set by the work |

How to pick:

1. Name the surface: "the billing settings screen", not "the app".
2. Ask what success looks like for the visitor. Deciding is persuade. Finishing a task is operate. Understanding is read. Looking at the work is experience.
3. A page with two surfaces, such as a landing page with a live demo, takes the mode of the surface that fills the first screen. The embedded part keeps its own mode's rules.
4. State the mode in the assumptions block. If two modes fit, ask the owner, with a pick.

## 3. Product kind and facts

Classify the product kind before choosing any style. Write it in the assumptions block and in `PRODUCT.md`.

| Kind | Examples | Effects allowed |
| --- | --- | --- |
| Software tool | SaaS, developer tool, productivity app | Product views and diagrams. No 3D, shaders or particle backgrounds |
| Consumer app | Social, fitness, finance, media app | Product views, photos of real use. Light motion |
| Game | Game, game launcher, game site | 3D, shaders, rich motion, in the game's art style |
| Tech demo | A product whose subject is graphics, AI output or hardware | 3D and shaders when they show the real thing |
| Physical product | Hardware, goods, a shop | Photos of the product. No 3D unless a real model exists |
| Service or place | Studio, agency, cafe, clinic, venue | Photos of the place, people and work. No shaders, no WebGL |
| Publication | Blog, docs, newsletter, magazine | Type and real images. No decorative effects |

The kind limits the effects. The mode sets how far to go within them.

Facts are never invented. A number, name, logo, quote, rating, customer count or testimonial that is not in the brief, `PRODUCT.md` or the existing code is left out. If the layout needs one, use a slot labeled as sample data in the code and ask the owner for the real value. Plausible sample rows in an operate screen are fine when the code marks them as sample data and the report says so.

## 4. Direction

Before any edit, write five lines and get the owner's yes.

```
Product    what it does and for whom, one plain sentence
Character  two or three concrete words for how it should feel to use
World      the place or material the product belongs to, which sets
           the neutral tint, the accent and the imagery
Moments    one or two spots that get rich color, material or detail,
           picked from what the product shows
Signature  one small detail only this product would have, used the
           same way everywhere
```

Rules for the five lines:

- Derive each line from the product, its users and its content. Never from a trend.
- Keep a real brand (logo, color, typeface) and build around it. A purple-to-blue gradient or sparkle in a logo is not brand unless the owner says it is.
- These adjectives are banned in the Character line, because they fit every template: clean, modern, sleek, minimal, premium, elegant, beautiful, stunning, intuitive, seamless, professional, polished, fresh, bold, simple, nice.
- Check the lines with `grep -niwE 'clean|modern|sleek|minimal|premium|elegant|beautiful|stunning|intuitive|seamless|professional|polished|fresh|bold|simple|nice'` on the direction text. Zero hits before asking.
- Each line passes the swap test. Put a competitor's name in the Product line. If the other four lines still fit, rewrite them.

## 5. Rules

"Applies to" is All (every platform), Web (browser code only) or App (operate surfaces on any platform). Platform packs add rules with their own prefixes. `accessibility.md` holds the accessibility floor, and every Floor rule in it binds here as R1.

"DOM" checks run in the rendered page through the browser tool or a Playwright script. "Screenshot" checks read the captures from the check step. Native packs say how to run the same check on their platform.

### Truth and wiring

| ID | Tier | Rule | How to check | Applies to |
| --- | --- | --- | --- | --- |
| R1 | Floor | Every Floor rule in `accessibility.md` passes | Run the checks that file lists for the platform. Attach their output | All |
| R2 | Floor | No invented facts. Every metric, logo, name, quote, rating and count has a source | List each one on the screen with its source (brief, `PRODUCT.md`, code). Any without a source fails | All |
| R3 | Floor | No filler text ships. No lorem ipsum, `[X]`, `John Doe`, `$123,456`, `TODO` in visible text | `grep -rniE 'lorem\|ipsum\|\[x\]\|john doe\|jane doe\|123,456\|TODO'` on changed UI files. Zero hits in rendered strings | All |
| R4 | Floor | A redesign keeps every link, field, action and heading, unless the owner approved dropping it | Compare the before and after wiring lists from the platform pack. Any missing item not on the approved drop list fails | All |

### System

| ID | Tier | Rule | How to check | Applies to |
| --- | --- | --- | --- | --- |
| R5 | Floor | Every color and font family comes from a token in the project's token store | Web: `grep -rnE '#[0-9a-fA-F]{3,8}\b\|rgba?\(\|hsla?\(\|oklch\(\|font-family'` outside the token file. Zero hits. Native: the pack's grep | All |
| R6 | Reflex | Spacing uses one scale (4px base unless `DESIGN.md` sets another) | Web: `grep -rnE '\[[0-9]+px\]'` for arbitrary Tailwind values, and list px margins, paddings and gaps not on the scale. Zero off-scale values | All |
| R7 | Reflex | One screen uses at most 6 font sizes in persuade and experience, at most 5 in operate and read | DOM: count distinct computed `font-size` values on visible text. Native: count text styles used in the screen's files | All |
| R8 | Reflex | At most two families, plus a mono only for code, data or measurements | Count distinct computed `font-family` values. Check each mono element holds code or numbers | All |
| R9 | Reflex | Heading levels step down visibly. Each level is at least 1.2 times the size of the next, or clearly heavier | DOM: read computed size and weight for h1 to h4 and body. Compare neighbors | All |
| R10 | Reflex | Headings are not set at weight 800 or 900 by habit. Hierarchy comes from size first | `grep -rnE 'font-(extrabold\|black)\|font-weight: ?(800\|900)'`. Each hit needs a display face drawn for it | All |
| R11 | Reflex | Body text runs 45 to 75 characters per line, at 16px or the platform's default body size | DOM: computed `max-width` of text blocks in `ch`, or count characters per line in the widest screenshot | All |
| R12 | Reflex | Radius scales with size. Cards and panels 8 to 16px. Full pills only on small controls | `grep -rn 'rounded-full\|border-radius: ?9999'`. Each hit is a chip, avatar, toggle or small button | All |
| R13 | Reflex | One elevation method per surface, border or shadow, not both | DOM: elements with both a visible border and a blurred shadow. Zero | All |

### Layout and spacing

| ID | Tier | Rule | How to check | Applies to |
| --- | --- | --- | --- | --- |
| R14 | Floor | No text clips, overlaps or overflows at any tested size or text scale | Screenshot every size from the pack. DOM: text elements with `scrollWidth > clientWidth`. Zero | All |
| R15 | Floor | No horizontal page scroll at the smallest tested width | DOM: `document.documentElement.scrollWidth > clientWidth` is false. Native: the pack's check | All |
| R16 | Reflex | Space inside a group is smaller than space between groups. A heading has more space above than below | DOM: for each h2 to h4, space above is at least 1.5 times space below | All |
| R17 | Reflex | Items in one column share an edge. Icons in a list sit in boxes of one width | DOM: left x of siblings in a stack differs by at most 1px | All |
| R18 | Reflex | Not everything is centered. Centered text is for short hero lines and single statements | DOM: share of text blocks with `text-align: center`. Over half of blocks below the first screen fails | All |
| R19 | Finish | Sibling cards, rows and list items share padding and height | DOM: compare padding and height of siblings. Report any that differ | All |
| R20 | Reflex | Wide screens cap the content container. Gutters grow, the measure and column count do not | Render at 1920 wide. Container has a `max-width`. Grid column count matches 1440 | Web |

### States

| ID | Tier | Rule | How to check | Applies to |
| --- | --- | --- | --- | --- |
| R21 | Floor | Every view that loads or filters data has loading, empty and error states | For each async call or list in the changed code, find the three branches. Screenshot each with mocked data | App |
| R22 | Reflex | Every control has hover (on pointer platforms), pressed and disabled styles. Focus is covered by R1 | Web: grep each control's styles for `:hover`, `:active`, `:disabled`. Screenshot each state of one primary and one secondary control | All |
| R23 | Reflex | An action that waits shows progress on its trigger and blocks a second submit | Read each submit handler. It sets a pending state that disables the trigger | App |
| R24 | Reflex | Errors say what went wrong and how to fix it. Buttons name their action | List button labels and error strings. "Submit", "OK", "Click here", "Something went wrong" each fail | All |

### Bans

| ID | Tier | Rule | How to check | Applies to |
| --- | --- | --- | --- | --- |
| R25 | Floor | No gradient text | `grep -rnE 'bg-clip-text\|background-clip: ?text\|text-fill-color: ?transparent'`. Native: the pack's grep for gradient masks on text. Zero | All |
| R26 | Floor | No default purple-to-blue or violet-to-pink gradient. A brand gradient already in `DESIGN.md` before this run is exempt | `grep -rnE 'from-(purple\|violet\|indigo\|fuchsia)\|linear-gradient'` and read each hue. Hues from 250 to 330 together fail | All |
| R27 | Floor | No card inside a card | DOM: an element with a border, shadow or raised fill inside another such element. Zero. Code: `Card` inside `Card` | All |
| R28 | Floor | No eyebrow label above a heading | DOM: a short text element directly before an h1 to h3, at a smaller size, often uppercase. Zero | All |
| R29 | Floor | No emoji or Unicode glyphs as icons, status marks or bullets | `grep -rnP '[\x{1F300}-\x{1FAFF}\x{2600}-\x{27BF}\x{2728}]'` on UI files. Zero outside user content | All |
| R30 | Reflex | Labels, table heads, nav links and tags use sentence case, not tracked capitals | `grep -rnE 'uppercase\|text-transform: ?uppercase\|tracking-(wide\|wider\|widest)\|letter-spacing: ?0\.[1-9]'` | All |
| R31 | Reflex | No generic hero. Fails on a headline that passes the swap test, a pill badge above it, blobs or orbs behind it, or centered text over a picture below with three or more buttons | Screenshot the first screen. Run the swap test on the headline. Count buttons. `grep -rnE 'blur-(2\|3)xl\|animate-(pulse\|ping)'` | All |
| R32 | Reflex | No fake dashboard. Charts, stat cards and product previews show real or labeled sample data. Not every stat gets a sparkline. No big-number hero template | Each chart binds to a data source. Count sparklines per screen, at most 1. Big number plus small label plus accent row in the hero fails | All |
| R33 | Reflex | No grid of three or more same-size cards, each an icon, a heading and a vague line, as the page's structure | DOM: sibling cards with equal size and that icon, heading, text pattern. 3 or more fails | All |
| R34 | Reflex | No glow, glass or blob decoration. Depth comes from surface steps and hairlines | `grep -rnE 'backdrop-blur\|backdrop-filter\|shadow-\[0_0\|drop-shadow\|blur-(2\|3)xl'`. Each hit needs a content reason | All |
| R35 | Reflex | No thick stripe down one side of a rounded box | `grep -rnE 'border-(l\|r\|s\|e)-[2-8]\|border-(left\|right)-width: ?[2-9]'` | All |
| R36 | Reflex | The accent marks the primary action and real status. At most three accent-filled elements per screen in persuade, read and experience | DOM or screenshot: count elements filled or bordered with the accent token | All |
| R37 | Reflex | No section numbers (01, 02, 03) unless the order carries meaning | `grep -rnE '>\s*0[1-9]\s*<\|0[1-9] /'` | All |
| R38 | Reflex | No hype words or greeting headlines. Say what the thing does | `grep -rniE 'supercharge\|seamless\|unlock\|revolutioni[sz]e\|magic\|effortless\|next-gen\|game-chang\|welcome back'` on UI strings | All |
| R39 | Reflex | At most one badge such as "New", "Pro" or "Beta" per screen, and only when true | Count badges per screen | All |
| R40 | Finish | No exclamation marks in UI text. A change value names its reference, such as "+12% vs last month" | `grep -rn '!'` on UI strings. Read each percentage for a comparison | All |
| R41 | Finish | A modal is used only when the task needs interruption or protected focus | List modals. Each has a stated reason | All |

### Motion

Reduced-motion paths are covered by R1.

| ID | Tier | Rule | How to check | Applies to |
| --- | --- | --- | --- | --- |
| R42 | Floor | No `transition: all`. No animation of width, height, top or left | `grep -rnE 'transition(-property)?: ?all\|transition-all\|transition: ?(width\|height\|top\|left)'`. Zero | Web |
| R43 | Reflex | Motion matches the mode in section 2. No pulse, ping or breathing on anything that is not live. No scroll parallax | `grep -rnE 'animate-(pulse\|ping\|bounce)\|parallax\|whileInView'`. Each hit is a live element or a persuade moment | All |
| R44 | Finish | One easing family, ease-out. No bounce or overshoot on plain UI | `grep -rnE 'spring\|bounce\|cubic-bezier\([^)]*1\.[0-9]'` | All |

### Finish details

| ID | Tier | Rule | How to check | Applies to |
| --- | --- | --- | --- | --- |
| R45 | Finish | Numbers in tables and stats use tabular figures and one format | `grep -rn 'tabular-nums\|font-variant-numeric'`. Compare formats in a screenshot | All |
| R46 | Finish | Browser surfaces carry the palette: selection, caret, scrollbars, focus ring color | `grep -rnE '::selection\|caret-color\|scrollbar-color\|accent-color'` | Web |
| R47 | Finish | Light or dark is chosen from where and when people use it, not from the product category | The direction or `DESIGN.md` states the use scene | All |
| R48 | Finish | The template test passes. Swap the product name and the screen no longer fits | Run the swap test on the final screenshot. Note the result | All |

## 6. Audit ranking

The audit and the check step rank every finding.

| Rank | Meaning | Action |
| --- | --- | --- |
| P0 | Blocks use (a task cannot finish, data is lost, a control does nothing) or fails a Floor rule here or in `accessibility.md` | Fix in this run, at every redesign depth. The report cannot say done while one is open |
| P1 | An unwaived Reflex finding, or a problem most users hit on the main path | Fix in this run or waive with evidence |
| P2 | A Finish finding, or a minor problem with an easy workaround | Fix when cheap. Otherwise list it |
| P3 | Polish or taste beyond the rules | List it. At most three, and only on a screen with no P0 to P2 |

A screen with no P0 or P1 findings is a valid result. Say so and stop.

## 7. Fix passes and redesign depth

Fix in this order. Finish one pass across the whole screen before the next. P0 findings go into the first batch, whatever pass they belong to.

1. Spacing. Scale, grouping, rhythm, alignment.
2. Color. Neutrals from the direction's world, one accent, remove decoration.
3. Icons. One set, one size, one stroke.
4. Copy. Real nouns, named actions, no hype.
5. Type. Sizes, weights, measure, case.
6. Layout. Structure, hero, card grids, centering.
7. Details. States, radius, elevation, numbers.
8. Visuals. Images and moments from the direction.
9. Motion. Last, and only what the mode allows.

The audit recommends a depth and the owner approves it.

| Depth | When | Passes run |
| --- | --- | --- |
| None | No P0 or P1 findings, and no wish for a new look | No passes. P0 accessibility fixes only, after a yes |
| Refine | The identity works and the execution does not | Passes 1 to 9 inside the current tokens |
| Replace | The look is wrong for the product or its kind | New direction and tokens first, then passes 1 to 9. Wiring stays |

Never polish a look you are about to discard. If replace is likely, do not run refine passes first. Pick one depth.

## 8. Check loop

One round is a check, one fix batch, then the next check.

```
check: render every size, run R-rules, pack rules, a11y checks
  |
  v
fix batch: every open finding in one batch
  |
  v
check again --> clean? report
  |
  +--> still open and round < 3 --> next round
  +--> round 3 done --> stop, report open findings as open
```

- At most 3 rounds per run. After round 3, stop editing. Report any open Floor finding as blocking and do not call the work done.
- Batch all fixes for a round together. Do not render after each single edit.
- Record each waiver in the report and append it to a `## Waivers` list in `DESIGN.md`, with the date, rule ID, evidence and reason.
- When one rule has more than three waivers in `DESIGN.md`, the exception is a house style. Propose a project rule in `DESIGN.md` that replaces the waivers, and ask the owner before writing it.

## 9. Credits

Every rule here is rewritten in this project's words. The ideas came from these sources.

- impeccable, Paul Bakaus, Apache-2.0. Modes by surface, P0 to P3 ranking, the craft floor bans. https://github.com/pbakaus/impeccable
- hallmark, Hallmark contributors, MIT. Floor, Reflex and Finish tiers, waivers with evidence, facts never inferred, wiring checks, budgeted checks. https://github.com/Nutlope/hallmark
- unslop, Damir Sokolovsky (heydamir), CC-BY-4.0, https://creativecommons.org/licenses/by/4.0/. Five-line direction, banned adjectives, ordered passes, the swap test, the signs list. Adapted and rewritten, not copied. https://github.com/heydamir/unslop
- taste-skill, Leonxlnx, MIT. Classify the product kind first, the three-round cap. https://github.com/Leonxlnx/taste-skill
