# Web pack

Facts for web apps and sites. Taste rules live in `../rules.md` and the cross-platform accessibility floor lives in `../accessibility.md`. This pack adds only what is specific to the browser.

Source labels (S1 to S32) match the list at the end. Items marked **(unverified)** are advisory and never block.

## 1. Detect

`scripts/detect.py` picks this pack. These markers select it and tell the stacks apart.

| Marker | Means |
| --- | --- |
| `package.json` with a UI framework in `dependencies` (`react`, `vue`, `svelte`, `next`, `nuxt`, `astro`, `@angular/core`, `solid-js`) | Web app |
| `index.html` at the root or in `public/`, with no `package.json` | Static site |
| `@import "tailwindcss"` in a CSS file, or `tailwindcss` 4.x in `package.json` | Tailwind v4. Tokens live in `@theme` (S3) |
| `tailwind.config.js` or `.ts` and `tailwindcss` 3.x | Tailwind v3. Tokens live in the config file (unverified) |
| `components.json` at the root | shadcn/ui. Component source sits in the repo (S4) |
| `@radix-ui/*` or a Base UI package in `package.json` | Headless primitives under shadcn/ui. Base UI is the shadcn default since July 2026 (S5). Base UI's package name is **(unverified)** |
| `electron` or `@tauri-apps/api` in `package.json` | Desktop shell around web UI. Use this pack and note the fixed browser engine |

Read the browser targets before picking CSS features. Look in `browserslist` in `package.json`, `.browserslistrc`, or the framework's build target. Where each framework stores targets varies **(unverified)**. If none is set, assume Baseline Widely available, which is the default modern-web-guidance assumes (its `SKILL.md`, "Interpreting Browser Support").

## 2. Load

Nothing here is required. Use each one when it is present or reachable, and say in the report which ones ran.

| Tool | Call | Adds | Source |
| --- | --- | --- | --- |
| modern-web-guidance | `npx -y modern-web-guidance@latest search "<2 to 5 word query>"`, then `npx -y modern-web-guidance@latest retrieve "<id>[,<id>]"` | Current guides for 277 web features (dialogs, popovers, forms, container queries, dark mode, Core Web Vitals) with fallbacks | https://github.com/GoogleChrome/modern-web-guidance `skills/modern-web-guidance/SKILL.md` at `9eb7c28` |
| modern-web-guidance legacy scan | `npx -y modern-web-guidance@latest legacy-scan <path> --json` | Old patterns with a `keepWhen` and `dropWhen` rubric per finding. Covers about 20% of the guides | Same `SKILL.md` |
| Live Baseline data | `node -e 'const id=process.argv[1];fetch("https://unpkg.com/web-features/data.json").then(r=>r.json()).then(d=>{const s=d.features[id].status;console.log(id,s.baseline,s.baseline_low_date,s.baseline_high_date??"")})' <feature-id>` | `high` is Widely available, `low` is Newly available, `false` is not Baseline. Run on 2026-12-01, `light-dark` printed `high 2024-05-13 2026-11-13` | S6, S7 |
| Project UI kit | Read `components.json`, `components/ui/`, the `@theme` block and the CSS that defines `--background`, `--primary` and friends | The real tokens and components to reuse | S3, S4 |
| Figma | Remote MCP at `https://mcp.figma.com/mcp`, only when the owner gives a Figma link | Design context, variables and screenshots of a frame. Write is beta | [Figma MCP tools](https://developers.figma.com/docs/figma-mcp-server/tools-and-prompts/) |
| pen.dev | Its MCP, when `*.pen` files are in the repo | A design canvas kept as JSON in the repo. Exports HTML and CSS | [pen.dev](https://www.pen.dev/) |

How to use modern-web-guidance:

- Search before building each UI pattern. Write the query as the user-visible capability, such as `"light dismiss dialog"`. Leave out framework names and app nouns. Split compound tasks into separate searches (its `SKILL.md` step 1).
- Retrieve the matching guide and check the code against it before calling the step done (step 3).
- Run `legacy-scan` only in a redesign audit of a whole app or folder. Its `SKILL.md` says not to run it for a single feature or component.
- Use `pnpx modern-web-guidance@latest ...` (no `-y`) when the project uses pnpm. The command needs network access. Ask for it before the first call, and set `NPM_CONFIG_CACHE=/tmp/npm-cache` if `~/.npm` is read-only (its `SKILL.md`, "Using npx / pnpx").
- Trust live Baseline data over any static table. Baseline dates move each month (S6).

## 3. Platform rules

| ID | Tier | Rule | How to check | Source |
| --- | --- | --- | --- | --- |
| W1 | Floor | Every CSS and HTML feature is Baseline Widely available, inside the project's browser targets, or behind `@supports` or a layout that works without it | List new features in the diff. Look each up with the live Baseline command | S6, S7 |
| W2 | Reflex | Colors, spacing, radii, fonts, shadows and durations come from CSS custom properties or the Tailwind `@theme`. No raw hex, `rgb()`, `oklch()` or px values in component code | `rg -n -e '#[0-9a-fA-F]{3,8}\b' -e '\b[0-9]+px\b' <component dirs>` returns only token files | S8, S3, S4 |
| W3 | Reflex | Theme colors use `color-scheme: light dark` on `:root` with `light-dark()` or a `.dark` override of the same tokens. Native controls and scrollbars follow the scheme | Read `:root`. Compare the light and dark shots from section 5 | S6, S4. `light-dark()` resolves only when `color-scheme` allows both (unverified) |
| W4 | Floor | Content reflows at 320 CSS px wide with no horizontal scroll, except maps and data tables | `document.documentElement.scrollWidth <= 320` at width 320 | S9 (WCAG 1.4.10) |
| W5 | Reflex | Components that sit in columns of different widths use container queries. Page layout uses viewport media queries. Full-height mobile panels use `dvh`, not `vh` | Read the CSS | S6. The split is general practice **(unverified)** |
| W6 | Floor | Fluid type with `clamp()` uses `rem` bounds, and max divided by min is 2.5 or less | Grep `clamp(` in font sizes and compute the ratio | S10 |
| W7 | Finish | Body text holds 45 to 90 characters per line at desktop width. `ch`-based `max-inline-size` sets it | Measure in the 1280 shot | S11 |
| W8 | Finish | Headings use `text-wrap: balance`. Body text may use `text-wrap: pretty`, which is not Baseline and falls back to normal wrapping | Read the CSS | S6 |
| W9 | Reflex | Fonts are WOFF2 only. Body text uses `font-display: optional`, display text uses `swap`. Only the most important fonts are preloaded. The fallback `@font-face` uses `size-adjust` | Read `@font-face` rules and `<link rel="preload">` | S12 |
| W10 | Reflex | The likely LCP image is in the initial HTML, has `fetchpriority="high"` and no `loading="lazy"`. At most one or two images get `fetchpriority="high"` | Read the hero markup | S13 |
| W11 | Reflex | Below-the-fold images use `loading="lazy"`. Every `<img>` has `width` and `height` so space is reserved | Grep `<img` | S6. Width and height for CLS **(unverified)** |
| W12 | Finish | Lab LCP is 2.5 s or less and CLS is 0.1 or less. INP is 200 ms or less in field data when it exists. Lab runs cannot measure INP | `npx lighthouse <url> --only-categories=performance --output=json --output-path=<run>/lh-perf.json`. The performance flag is **(unverified)**. S14 shows the same syntax with `accessibility` | S1 (75th percentile thresholds) |
| W13 | Floor | Focus styles use `:focus-visible` with a solid outline of 2px or more. No `outline: none` or `outline: 0` without a replacement on the same selector | `rg -n -e 'outline:\s*none' -e 'outline:\s*0'` and read each hit | S6, S15, S9, S16, S17 |
| W14 | Reflex | Sticky headers and banners never cover the focused element. Set `scroll-padding-top` to the header height | Keyboard walk in section 6 | WCAG 2.4.11 (S9). `scroll-padding` as the fix is **(unverified)** |
| W15 | Floor | Non-essential motion sits inside `@media (prefers-reduced-motion: no-preference)`, or `reduce` replaces it. Scaling and panning become opacity fades | Read the reduced-motion shot. Grep `@keyframes`, `transition`, `animate` | S18 |
| W16 | Reflex | Under `@media (forced-colors: active)` no meaning depends on `box-shadow` or background images. Borders and system colors such as `ButtonText` and `Canvas` carry it | Forced-colors shot in section 6 | S19 |
| W17 | Floor | Every form field is a native `<input>`, `<select>` or `<textarea>` with a visible `<label for>`. A placeholder is never the label. Paste and password managers work on login fields | `wiring.json` lists each field with its label | S20, S16, S17, WCAG 3.3.8 (S21) |
| W18 | Reflex | Fields use the matching `type` and `autocomplete` token (`email`, `tel`, `current-password`). Error text names the field and the fix, sits next to it and is linked with `aria-describedby`. Style errors with `:user-invalid` | Read the form markup | WCAG 3.3.1 and 3.3.3 (S9). `autocomplete` is WCAG 1.3.5, not in these sources **(unverified)**. `:user-invalid` is listed in the modern-web-guidance README |
| W19 | Reflex | Modals use `<dialog>` with `showModal()`. Menus and tooltips use `popover`. Content behind a modal is `inert`. No z-index stacks for overlays | Grep `z-index`, `role="dialog"` | S6 **(unverified)** |
| W20 | Floor | `<html lang>` is set. The viewport meta is `width=device-width, initial-scale=1` with no `user-scalable=no` and no `maximum-scale` below 5 | axe rules `html-has-lang` and `meta-viewport` in `axe.json` | S22 (missing lang on 13.5% of home pages). axe rule names **(unverified)** |

## 4. Tokens and components

Read what the project has first. Write tokens only where the project keeps them.

| Stack | Tokens live in | Write tokens as |
| --- | --- | --- |
| Tailwind v4 | An `@theme` block in the main CSS file. Each token becomes a custom property on `:root`. Spacing derives from `--spacing: 0.25rem` | `--color-*`, `--font-*`, `--radius-*` inside `@theme`. Do not create `tailwind.config.js` (S3) |
| shadcn/ui | `:root` and `.dark` blocks of the globals CSS, mapped with `@theme inline`, such as `--color-background: var(--background)`. Values are `oklch` | Surface and foreground pairs, such as `--primary` with `--primary-foreground`. `--radius` drives the radius scale (S4) |
| Plain CSS | Custom properties on `:root`, often in `tokens.css` or `variables.css` | Role names such as `--color-surface`, not `--blue-500` |
| CSS-in-JS or a theme object | The theme file the provider imports | Same role names, then expose them as CSS variables if the library allows |
| No tokens yet | Create `tokens.css` and record each value and reason in `DESIGN.md` | Optionally mirror them in a DTCG 2025.10 `.tokens.json` file (S8) |

DTCG 2025.10 in brief (S8, S23). Each token is an object with `$value` and an optional `$type`. Aliases use `"{group.token}"`. `dimension` allows only `px` or `rem`. Names must not start with `$` or contain `{`, `}` or `.`.

Components:

- shadcn/ui components live in `components/ui/` (path set in `components.json`). Edit the component source. Do not wrap it in a second component (S4).
- Reuse the project's Radix or Base UI primitives before writing a new popover, menu or dialog. Where none exist, use native `<dialog>` and `popover` (W19).
- Icons come from the one icon set the project already uses, such as Lucide or Iconify ([Lucide](https://github.com/lucide-icons/lucide), [Iconify](https://iconify.design/docs/api/)).
- Use `color-mix()` on a base token for hover, border and disabled tints (S6, Widely available).

## 5. Render and screenshot

Start the dev server with the project's own command.

| Lockfile | Runner |
| --- | --- |
| `pnpm-lock.yaml` | `pnpm` |
| `yarn.lock` | `yarn` |
| `bun.lock` or `bun.lockb` | `bun` |
| `package-lock.json` or none | `npm` |

1. Pick the first script in `package.json` that exists, in this order: `dev`, `start`, `serve`, `preview`. Run `<runner> run <script>` in the background.
2. Read the URL and port from its output. Wait until `curl -sf <url>` succeeds.
3. For a static site with no `package.json`, run `python3 -m http.server 4173` in the folder that holds `index.html`.
4. If a server already runs on the port, reuse it. Do not kill a server the agent did not start.

Then capture every variant in one call. `web_check.mjs` needs Playwright's Chromium (`npx playwright install chromium`).

```
node <skill>/scripts/web_check.mjs --url <url> --out <run>
```

| Variant | File in `<run>/shots/` | Why |
| --- | --- | --- |
| Each width, light and dark | `<width>-light.png`, `<width>-dark.png` (default widths 375, 768, 1280) | Layout and W3. The widths are common device classes **(unverified)** |
| Reflow | `reflow-320.png`, plus a horizontal scroll check | W4, WCAG 1.4.10 (S9) |
| 200% zoom | `1280-zoom200.png`, plus a horizontal scroll check | WCAG 1.4.4 text resize (S9) |
| Reduced motion | `reduced-motion.png`, plus a check for looping animations | W15 |
| Forced colors | `forced-colors.png`, plus an axe run in that mode | W16 |

The script also writes `checks.json`: the keyboard walk (tab stops and stops with no visible focus), targets under 24 px per width, clickable elements that are not controls, reflow and zoom overflow, looping animations under reduced motion, and console errors. It prints a one-screen summary.

Run it once per route the change touches, each with its own `<run>` folder. Open states, such as a menu, modal or error state, need a route or query string that renders them, or a manual Playwright step.

Before and after shots of a redesign share the widths, both themes, the zoom shot, the reduced-motion shot, the route and the data. Take both on the same machine and browser, because rendering varies by host (S24).

## 6. Accessibility checks

### Automated

| Check | Command | Catches | Read a failure |
| --- | --- | --- | --- |
| axe-core | `web_check.mjs` writes `<run>/axe.json` | Contrast, names, roles, labels, alt presence, ARIA misuse, target size (S25, S2) | Each `violations` entry is a Floor failure. Fix it and rerun. Copy each `incomplete` entry into the manual list. It is not a pass (S2) |
| Slop heuristics | `<run>/slop.json` | Font family and size counts, gradient text, purple gradients, nested cards, emoji as icons, uppercase eyebrows, long centered text | Judge each against `../rules.md` |
| Keyboard, targets, fake controls, reflow, motion | `<run>/checks.json` | Stops with no visible focus, targets under 24 px, clickable non-controls, horizontal scroll at 320 px and 200% zoom, loops under reduced motion | Each is a Floor failure except targets with enough spacing, which axe `target-size` settles |
| Pa11y, second engine, optional | `npx pa11y <url> --standard WCAG2AA --runner axe --runner htmlcs --reporter json` | HTML_CodeSniffer rules axe lacks | Exit code 2 means errors. Needs Node 22.13.0 or later (S26) |
| Forced colors | `forced-colors.png` and the forced-colors axe run in `axe.json` | W16 | Read the shot. Focus rings, borders and icons must stay visible (S27) |
| Keyboard order and cover | `checks.json` `focus.order` | W13, W14, focus order | Compare the order with reading order. A focused element under a sticky header is a W14 failure, checked by reading the shots |
| Text spacing | Inject `* { line-height: 1.5 !important; letter-spacing: 0.12em !important; word-spacing: 0.16em !important } p { margin-bottom: 2em !important }` and screenshot | WCAG 1.4.12 | No text clips or overlaps (S9) |

Automated tools find about 57% of issues by volume, per a Deque vendor study (S28, secondary). The report lists what passed and the manual checks left. It never says "accessible".

### Manual

| Check | Who |
| --- | --- |
| Read each shot at 320 px and at 200% zoom for clipped text, overlap and lost controls | Agent-manual |
| Read the reduced-motion shot and confirm nothing scales or pans | Agent-manual |
| Complete the main flow with the keyboard only. No trap, focus always visible | Agent-manual |
| Check that nothing flashes more than 3 times in one second (WCAG 2.3.1, S9) | Agent-manual |
| Switch to an RTL locale when the product has one. Layout mirrors and numbers keep their direction | Agent-manual |
| Run the main flow with VoiceOver on Safari and with NVDA on Firefox or Chrome | Human |
| Check that names, roles and live-region announcements make sense out loud | Human |

## 7. Wiring check

A redesign must keep every link, field and button. `web_check.mjs` records them from the rendered DOM in `wiring.json`.

```
# before any edit, on the current code
node <skill>/scripts/web_check.mjs --url <url> --out <run>/before

# after the redesign
node <skill>/scripts/web_check.mjs --url <url> --out <run>/after \
  --before <run>/before/wiring.json
```

- `wiring.json` holds links, form fields, buttons, headings and landmarks.
- With `--before`, the script writes `kept.json` and exits non-zero if a recorded link, field or button is missing.
- A non-zero exit blocks the step. Restore the item, or list it in the report with the owner's yes to drop it.
- Run the pair once per route, with the same widths. A control that renders only at one width is recorded only at that width.
- The DOM shows only what rendered. Also grep the changed files for handlers (`onClick`, `onSubmit`, `action=`, `href=`) and compare the counts before and after. Handlers that show only in open states are caught by this grep, not by `wiring.json`.
- Compare `headings` and `landmarks` by eye. A changed heading level is allowed when the outline still has one `<h1>` and no skipped levels (unverified).

## 8. Agent mistakes

| Mistake | Do instead | Source |
| --- | --- | --- |
| Writing from training data, which holds old patterns, such as a `div` modal with a z-index stack | Search modern-web-guidance first, then use `<dialog>` or `popover` | modern-web-guidance README, "Why?" |
| Trusting a Baseline table in a file, including this one | Query live web-features data for each new feature | S6 |
| Creating `tailwind.config.js` in a Tailwind v4 project | Add tokens to `@theme` in CSS | S3 |
| Keeping Tailwind's default indigo and the default font | Set the project's own tokens and record each choice in `DESIGN.md` | S29, S30 |
| Wrapping a shadcn/ui component to restyle it | Edit the component source in `components/ui/` | S4 |
| Raw hex and px values in components | Use tokens (W2) | S8, S4 |
| `outline: none` to remove the focus ring | Style `:focus-visible` (W13) | S9, S16, S17 |
| A placeholder used as the label | A visible `<label for>` (W17) | S20, S16, S17 |
| A clickable `div` or `span` | A `<button>` or `<a href>` | S31, S16, S17 |
| Extra ARIA on native elements | Native elements first. Pages with ARIA average 17 more errors | S22 |
| `100vh` on a mobile full-height panel | `100dvh` | S6 |
| Lazy-loading or CSS-only hero images | Follow W10 | S13 |
| Animation with no reduced-motion path | Follow W15 | S18, S32, S17 |
| Treating zero axe violations as done | Run the manual list. Copy `incomplete` items into it | S2, S22 |
| Killing or restarting the owner's dev server | Reuse it, or start one on a free port | Section 5 |
| Comparing before and after shots taken at different widths, themes or machines | Use the same variant set and host for both | S24 |

## Sources

All sources were checked on 2026-12-01.

| ID | Source |
| --- | --- |
| S1 | web.dev, Web Vitals, https://web.dev/articles/vitals |
| S2 | Deque, axe-core API.md, https://github.com/dequelabs/axe-core/blob/develop/doc/API.md |
| S3 | Tailwind CSS v4.0 release post, https://tailwindcss.com/blog/tailwindcss-v4 |
| S4 | shadcn/ui theming docs, https://ui.shadcn.com/docs/theming |
| S5 | shadcn/ui changelog, Base UI default (July 2026), https://ui.shadcn.com/docs/changelog/2026-07-base-ui-default |
| S6 | web-features 3.48.0 data (Baseline status per feature), https://unpkg.com/web-features@3.48.0/data.json |
| S7 | web.dev, Baseline definitions, https://web.dev/baseline |
| S8 | Design Tokens Community Group, Format 2025.10, https://www.designtokens.org/TR/2025.10/format/ |
| S9 | W3C, WCAG 2.2 Recommendation (12 Dec 2024 edition), https://www.w3.org/TR/WCAG22/ |
| S10 | Maxwell Barvian, fluid type and WCAG 1.4.4, Smashing Magazine, 2023-11-07, https://www.smashingmagazine.com/2023/11/addressing-accessibility-concerns-fluid-type/ |
| S11 | Matthew Butterick, Practical Typography, line length, https://practicaltypography.com/line-length.html |
| S12 | web.dev, Optimize web fonts, https://web.dev/articles/font-best-practices |
| S13 | web.dev, Optimize LCP, https://web.dev/articles/optimize-lcp |
| S14 | Lighthouse README, https://github.com/GoogleChrome/lighthouse |
| S15 | W3C, Understanding 2.4.13 Focus Appearance, https://www.w3.org/WAI/WCAG22/Understanding/focus-appearance.html |
| S16 | Patil, 4 accessibility mistakes AI coding assistants make, https://dev.to/giriprasad_patil_c2719c67/4-accessibility-mistakes-ai-coding-assistants-make-and-how-to-catch-them-19n |
| S17 | Aljunaidy, The accessibility holes in AI-generated UI, https://uxskill.laithjunaidy.com/blog/ai-generated-ui-accessibility.html |
| S18 | MDN, prefers-reduced-motion, https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion |
| S19 | MDN, forced-colors, https://developer.mozilla.org/en-US/docs/Web/CSS/@media/forced-colors |
| S20 | W3C, Forms tutorial, Instructions, https://www.w3.org/WAI/tutorials/forms/instructions/ |
| S21 | W3C WAI, What's new in WCAG 2.2, https://www.w3.org/WAI/standards-guidelines/wcag/new-in-22/ |
| S22 | WebAIM, The WebAIM Million 2026, https://webaim.org/projects/million/ |
| S23 | designtokens.org home (stable release notice), https://www.designtokens.org/ |
| S24 | Playwright, visual comparisons, https://playwright.dev/docs/test-snapshots |
| S25 | Playwright, Accessibility testing, https://playwright.dev/docs/accessibility-testing |
| S26 | Pa11y README, https://github.com/pa11y/pa11y |
| S27 | Playwright, page.emulateMedia API, https://playwright.dev/docs/api/class-page#page-emulate-media |
| S28 | Deque, automated testing finds 57% of issues, 2021-03-10, https://www.deque.com/blog/automated-testing-study-identifies-57-percent-of-digital-accessibility-issues |
| S29 | Anthropic, Improving frontend design through Skills, 2025-11-12, https://claude.com/blog/improving-frontend-design-through-skills |
| S30 | Alan West, Why every AI-built website looks the same, DEV, https://dev.to/alanwest/why-every-ai-built-website-looks-the-same-blame-tailwinds-indigo-500-3h2p |
| S31 | W3C, Using ARIA, https://www.w3.org/TR/using-aria/ |
| S32 | Apple HIG, Accessibility, https://developer.apple.com/design/human-interface-guidelines/accessibility |
