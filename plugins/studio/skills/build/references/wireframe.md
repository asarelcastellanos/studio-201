# Wireframe

The wireframe turns the journeys in `product.md` into screens. On the handoff path the plain build follows it, so it settles structure, content and states. It does not settle the look.

## Shape

```
wireframe/
  index.html            every journey and screen, in journey order
  wire.css              the one stylesheet
  j1-check-delay.html   one page per journey screen
  j2-plan-commute.html
```

| Rule | Checked by |
| --- | --- |
| `index.html` links every page | `studio.py wirecheck` |
| Each screen page has `data-journey="J<n>"` on `<body>` and one `<h1>` | `wirecheck` |
| Each screen has four sections: `data-state="empty"`, `"loading"`, `"error"`, `"full"` | `wirecheck` |
| Black, white and grays only. One system font. No images, icons or video | `wirecheck` |
| Every link resolves inside `wireframe/`. Links follow the journey order | `wirecheck` |
| Real copy from `product.md`. A placeholder is marked `[placeholder]`. No lorem ipsum, no invented numbers or names | `wirecheck` for lorem ipsum, you for the rest |
| Real headings, labels, buttons and tab order | `/ui` web checks (axe) |
| Works at each saved width. Native apps use device width | `/ui` web checks |

## Starter

```css
/* wireframe/wire.css */
:root { color-scheme: light; }
body { font-family: system-ui, sans-serif; color: #000; background: #fff;
       margin: 0 auto; max-width: 1280px; padding: 16px; line-height: 1.4; }
.box { border: 1px solid #000; padding: 12px; margin: 8px 0; }
[data-state] { border: 1px dashed #666; padding: 12px; margin: 16px 0; }
[data-state]::before { content: "state: " attr(data-state); display: block;
                       font-size: 12px; color: #555; }
a:focus-visible, button:focus-visible, input:focus-visible, select:focus-visible
  { outline: 2px solid #000; outline-offset: 2px; }
@media (max-width: 767px) { body { padding: 8px; } }
```

```html
<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>J1 Check how late my bus is</title><link rel="stylesheet" href="wire.css"></head>
<body data-journey="J1">
<header class="box"><a href="index.html">howlate.la</a></header>
<h1>How late is my bus?</h1>
<section data-state="empty">
  <label for="line">Line</label> <select id="line"><option>Pick a line</option></select>
</section>
<section data-state="loading"><p>Loading today's delays...</p></section>
<section data-state="error"><p>The Metro feed is down. Try again in a few minutes.</p></section>
<section data-state="full">
  <table><tr><th>Stop</th><th>Now</th><th>Usual</th></tr>
  <tr><td>[placeholder] Wilshire / Vermont</td><td>+6m</td><td>+4m</td></tr></table>
  <a href="j2-plan-commute.html">Plan a commute</a>
</section>
</body></html>
```

## Checks

1. `studio.py wirecheck` until it passes.
2. Serve the folder: `python3 -m http.server <port> -d wireframe`. Run `node <ui>/scripts/web_check.mjs --url http://localhost:<port>/<page> --out .ui-run/wireframe/<page> --widths <saved widths>` for each page. Fix every axe violation. Read every screenshot. In the Codex sandbox Chromium can't start, so report this step as not run, with the command.
3. Open `wireframe/index.html` in the owner's browser with `open`. Never put it through Playwright for the owner's review. The owner walks each journey and approves once for all journeys.

The wireframe is frozen once a design comes back. The design becomes the reference.
