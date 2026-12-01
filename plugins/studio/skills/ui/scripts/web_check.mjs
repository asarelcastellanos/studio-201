#!/usr/bin/env node
// Render a web page and check it for /ui: screenshots, axe-core accessibility,
// focus and target-size checks, slop heuristics and a wiring record.
//
// Usage:
//   node web_check.mjs --url <url> --out <dir> [--widths 375,768,1280] [--before <dir>/wiring.json]
//
// Writes into <dir>:
//   shots/<width>-light.png, shots/<width>-dark.png, shots/1280-zoom200.png,
//   shots/reflow-320.png, shots/reduced-motion.png, shots/forced-colors.png
//   axe.json      axe-core violations and incomplete (needs review) results
//   checks.json   focus visibility, target size, reflow, motion findings
//   slop.json     DOM heuristics: fonts, sizes, gradient text, emoji icons
//   wiring.json   links, fields, buttons, headings, landmarks
//   kept.json     with --before: what went missing (exit code 2 if anything did)
//
// Needs playwright and @axe-core/playwright. It uses the project's own copies
// when present, else installs them once into ~/.cache/studio-ui.

import { createRequire } from "node:module";
import { execSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const args = Object.fromEntries(
  process.argv.slice(2).reduce((acc, a, i, all) => {
    if (a.startsWith("--")) acc.push([a.slice(2), all[i + 1] && !all[i + 1].startsWith("--") ? all[i + 1] : true]);
    return acc;
  }, [])
);
if (!args.url || !args.out) {
  console.error("usage: node web_check.mjs --url <url> --out <dir> [--widths 375,768,1280] [--before wiring.json]");
  process.exit(1);
}
const widths = String(args.widths || "375,768,1280").split(",").map(Number).filter(Boolean);
const out = path.resolve(args.out);
fs.mkdirSync(path.join(out, "shots"), { recursive: true });

function load(name) {
  const tries = [path.join(process.cwd(), "package.json"), path.join(CACHE, "package.json")];
  for (const t of tries) {
    try { return createRequire(t)(name); } catch {}
  }
  return null;
}
const CACHE = path.join(os.homedir(), ".cache", "studio-ui");
let pw = load("playwright"), axeMod = load("@axe-core/playwright");
if (!pw || !axeMod) {
  console.error(`installing playwright and @axe-core/playwright into ${CACHE} (first run only)`);
  fs.mkdirSync(CACHE, { recursive: true });
  if (!fs.existsSync(path.join(CACHE, "package.json"))) fs.writeFileSync(path.join(CACHE, "package.json"), '{"private":true}');
  execSync("npm install --no-audit --no-fund --silent playwright@1 @axe-core/playwright@4", { cwd: CACHE, stdio: "inherit" });
  pw = load("playwright"); axeMod = load("@axe-core/playwright");
}
const { chromium } = pw;
const AxeBuilder = axeMod.default || axeMod.AxeBuilder || axeMod;

async function launch() {
  try { return await chromium.launch(); } catch (e) {
    try { return await chromium.launch({ channel: "chrome" }); } catch {
      console.error("no browser: run `npx playwright install chromium` or install Google Chrome");
      throw e;
    }
  }
}

async function open(browser, opts) {
  const ctx = await browser.newContext({ viewport: { width: opts.width, height: opts.height || 900 },
    deviceScaleFactor: opts.scale || 1, colorScheme: opts.scheme || "light",
    reducedMotion: opts.motion || "no-preference", forcedColors: opts.forced || "none" });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  await page.goto(args.url, { waitUntil: "networkidle", timeout: 45000 }).catch(async () => {
    await page.goto(args.url, { waitUntil: "load", timeout: 45000 });
  });
  await page.waitForTimeout(300);
  return { ctx, page, errors };
}

const shot = (page, name) => page.screenshot({ path: path.join(out, "shots", `${name}.png`), fullPage: true, animations: "disabled" });

const AXE_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];
async function axe(page, label) {
  const r = await new AxeBuilder({ page }).withTags(AXE_TAGS).analyze();
  const pick = (list) => list.map((v) => ({ id: v.id, impact: v.impact, help: v.help, url: v.helpUrl, where: label,
    nodes: v.nodes.slice(0, 8).map((n) => ({ target: n.target.join(" "), summary: (n.failureSummary || "").slice(0, 300) })),
    count: v.nodes.length }));
  return { violations: pick(r.violations), incomplete: pick(r.incomplete) };
}

function mergeAxe(runs) {
  const merged = { violations: {}, incomplete: {} };
  for (const run of runs) for (const kind of ["violations", "incomplete"]) for (const v of run[kind]) {
    const cur = merged[kind][v.id];
    if (!cur) merged[kind][v.id] = { ...v, where: [v.where] };
    else { cur.where.push(v.where); cur.count = Math.max(cur.count, v.count); }
  }
  return { violations: Object.values(merged.violations), incomplete: Object.values(merged.incomplete) };
}

// Runs in the page. Returns wiring, slop heuristics, target sizes and reflow.
function inspect() {
  const vis = (el) => { const s = getComputedStyle(el); const r = el.getBoundingClientRect();
    return s.visibility !== "hidden" && s.display !== "none" && r.width > 0 && r.height > 0; };
  const name = (el) => (el.getAttribute("aria-label") || (el.getAttribute("aria-labelledby") &&
    el.getAttribute("aria-labelledby").split(/\s+/).map((id) => document.getElementById(id)?.textContent || "").join(" ")) ||
    (el.labels && el.labels[0]?.textContent) || el.getAttribute("title") || el.getAttribute("placeholder") ||
    el.textContent || el.getAttribute("value") || el.getAttribute("alt") || "").replace(/\s+/g, " ").trim().slice(0, 80);
  const all = [...document.querySelectorAll("body *")].filter(vis);

  const wiring = {
    links: [...document.querySelectorAll("a[href]")].map((a) => ({ href: a.getAttribute("href"), name: name(a) })),
    fields: [...document.querySelectorAll("input, select, textarea")].filter((f) => f.type !== "hidden")
      .map((f) => ({ key: f.name || f.id || name(f), type: f.type || f.tagName.toLowerCase(), label: name(f), required: f.required })),
    buttons: [...document.querySelectorAll("button, [role=button], input[type=submit], input[type=button]")]
      .map((b) => ({ name: name(b), type: b.getAttribute("type") || "" })),
    forms: [...document.querySelectorAll("form")].map((f) => ({ action: f.getAttribute("action") || "", method: f.method })),
    headings: [...document.querySelectorAll("h1,h2,h3,h4,h5,h6")].map((h) => ({ level: +h.tagName[1], text: name(h) })),
    landmarks: [...document.querySelectorAll("header,nav,main,aside,footer,[role=banner],[role=navigation],[role=main],[role=contentinfo],[role=search]")]
      .map((l) => l.getAttribute("role") || l.tagName.toLowerCase()),
  };

  const families = new Set(), sizes = new Set();
  const textEls = all.filter((el) => [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim()));
  for (const el of textEls) { const s = getComputedStyle(el);
    families.add(s.fontFamily.split(",")[0].replace(/["']/g, "").trim()); sizes.add(s.fontSize); }
  const gradientText = all.filter((el) => { const s = getComputedStyle(el);
    return (s.backgroundClip === "text" || s.webkitBackgroundClip === "text") && s.backgroundImage.includes("gradient"); }).length;
  const emoji = /\p{Extended_Pictographic}/u;
  const emojiIcons = [...document.querySelectorAll("button, a, h1, h2, h3, li, [class*=icon]")].filter(vis)
    .filter((el) => emoji.test(el.textContent || "")).slice(0, 20).map((el) => name(el));
  const purpleGradients = all.filter((el) => { const bg = getComputedStyle(el).backgroundImage;
    if (!bg.includes("gradient")) return false;
    const hues = [...bg.matchAll(/rgba?\((\d+),\s*(\d+),\s*(\d+)/g)].map(([, r, g, b]) => {
      r /= 255; g /= 255; b /= 255; const mx = Math.max(r, g, b), mn = Math.min(r, g, b); if (mx === mn) return -1;
      let h = mx === r ? (g - b) / (mx - mn) : mx === g ? 2 + (b - r) / (mx - mn) : 4 + (r - g) / (mx - mn);
      return ((h * 60) + 360) % 360; });
    return hues.some((h) => h >= 250 && h <= 300); }).length;
  const card = (el) => { const s = getComputedStyle(el);
    return parseFloat(s.borderTopLeftRadius) >= 6 && (s.boxShadow !== "none" || parseFloat(s.borderTopWidth) > 0) &&
      el.getBoundingClientRect().width > 120; };
  let nestedCards = 0;
  for (const el of all) if (card(el)) { let p = el.parentElement;
    while (p && p !== document.body) { if (card(p)) { nestedCards++; break; } p = p.parentElement; } }
  const uppercaseEyebrows = all.filter((el) => { const s = getComputedStyle(el); const next = el.nextElementSibling;
    return s.textTransform === "uppercase" && parseFloat(s.fontSize) <= 14 && next && /^H[1-3]$/.test(next.tagName); }).length;
  const centered = textEls.filter((el) => getComputedStyle(el).textAlign === "center" && (el.textContent || "").length > 120).length;

  const interactive = [...document.querySelectorAll("a[href], button, input:not([type=hidden]), select, textarea, [role=button], [tabindex]:not([tabindex='-1'])")].filter(vis);
  const small = interactive.filter((el) => { const r = el.getBoundingClientRect();
    const inline = el.tagName === "A" && getComputedStyle(el).display === "inline";
    return !inline && (r.width < 24 || r.height < 24); })
    .slice(0, 20).map((el) => { const r = el.getBoundingClientRect(); return { name: name(el) || el.tagName.toLowerCase(), w: Math.round(r.width), h: Math.round(r.height) }; });

  const nativeInteractive = "a[href],button,input,select,textarea,summary,label,[role=button],[role=link],[role=tab],[role=menuitem],[role=checkbox],[role=switch]";
  const clickableNonControls = all.filter((el) => !el.matches(nativeInteractive) && !el.closest(nativeInteractive) &&
    (el.hasAttribute("onclick") || (getComputedStyle(el).cursor === "pointer" && !el.parentElement?.closest("[onclick]") &&
      getComputedStyle(el.parentElement || el).cursor !== "pointer")))
    .slice(0, 20).map((el) => ({ tag: el.tagName.toLowerCase(), text: name(el), focusable: el.tabIndex >= 0 }));

  return { clickableNonControls, wiring, slop: { fontFamilies: [...families].filter(Boolean), fontSizes: [...sizes].sort((a, b) => parseFloat(a) - parseFloat(b)),
      gradientText, purpleGradients, emojiIcons, nestedCards, uppercaseEyebrows, longCenteredText: centered },
    smallTargets: small, overflowX: document.documentElement.scrollWidth > window.innerWidth + 1,
    focusables: interactive.length };
}

// Tab through the page and compare each focused element's style before and after focus.
async function focusCheck(page, limit = 25) {
  const missing = [], order = [];
  await page.evaluate(() => document.activeElement?.blur());
  for (let i = 0; i < limit; i++) {
    await page.keyboard.press("Tab");
    const r = await page.evaluate(() => {
      const el = document.activeElement; if (!el || el === document.body) return null;
      const s = getComputedStyle(el);
      const focused = [s.outlineStyle, s.outlineWidth, s.outlineColor, s.boxShadow, s.borderColor, s.backgroundColor, s.textDecorationLine].join("|");
      const label = (el.getAttribute("aria-label") || el.textContent || el.getAttribute("name") || el.tagName).replace(/\s+/g, " ").trim().slice(0, 60);
      el.setAttribute("data-ui-check", "1"); el.blur();
      const u = getComputedStyle(el);
      const unfocused = [u.outlineStyle, u.outlineWidth, u.outlineColor, u.boxShadow, u.borderColor, u.backgroundColor, u.textDecorationLine].join("|");
      el.focus({ focusVisible: true }); el.removeAttribute("data-ui-check");
      const visible = focused !== unfocused && !(s.outlineStyle === "none" && focused.split("|").slice(3).join() === unfocused.split("|").slice(3).join());
      return { label, visible };
    });
    if (!r) break;
    if (order.length && order[0] === r.label && order.length > 2) break;
    order.push(r.label);
    if (!r.visible) missing.push(r.label);
  }
  return { tabStops: order.length, order, noVisibleFocus: missing };
}

async function motionCheck(page) {
  return page.evaluate(() => document.getAnimations().filter((a) => a.playState === "running")
    .map((a) => ({ name: a.animationName || a.constructor.name, iterations: a.effect?.getTiming?.().iterations }))
    .filter((a) => a.iterations === Infinity || a.iterations > 1).slice(0, 10));
}

function kept(before, after) {
  const key = { links: (l) => l.href, fields: (f) => f.key, buttons: (b) => b.name, forms: (f) => f.action + f.method,
    headings: (h) => `${h.level}:${h.text}`, landmarks: (l) => l };
  const result = {};
  for (const k of Object.keys(key)) {
    const now = new Set((after[k] || []).map(key[k]));
    const lost = (before[k] || []).filter((x) => !now.has(key[k](x)));
    result[k] = { before: (before[k] || []).length, after: (after[k] || []).length, missing: lost };
  }
  return result;
}

const browser = await launch();
const axeRuns = [], findings = { widths: {}, consoleErrors: [] };
let wiring, slop;
try {
  for (const width of widths) {
    for (const scheme of ["light", "dark"]) {
      const { ctx, page, errors } = await open(browser, { width, scheme });
      await shot(page, `${width}-${scheme}`);
      if (scheme === "light" || width === Math.max(...widths)) axeRuns.push(await axe(page, `${width}-${scheme}`));
      if (scheme === "light") {
        const r = await page.evaluate(inspect);
        findings.widths[width] = { smallTargets: r.smallTargets, overflowX: r.overflowX, focusables: r.focusables };
        if (width === Math.max(...widths)) findings.clickableNonControls = r.clickableNonControls;
        if (width === Math.max(...widths)) {
          wiring = r.wiring; slop = r.slop;
          findings.focus = await focusCheck(page);
        }
      }
      findings.consoleErrors.push(...errors);
      await ctx.close();
    }
  }
  { const { ctx, page } = await open(browser, { width: 640, height: 450, scale: 2 });
    await shot(page, "1280-zoom200"); findings.zoom200 = { overflowX: (await page.evaluate(inspect)).overflowX }; await ctx.close(); }
  { const { ctx, page } = await open(browser, { width: 320, height: 640 });
    await shot(page, "reflow-320"); findings.reflow320 = { overflowX: (await page.evaluate(inspect)).overflowX }; await ctx.close(); }
  { const { ctx, page } = await open(browser, { width: 1280, motion: "reduce" });
    await shot(page, "reduced-motion"); findings.reducedMotion = { runningLoops: await motionCheck(page) }; await ctx.close(); }
  { const { ctx, page } = await open(browser, { width: 1280, forced: "active" });
    await shot(page, "forced-colors"); axeRuns.push(await axe(page, "1280-forced-colors")); await ctx.close(); }
} finally {
  await browser.close();
}

const axeAll = mergeAxe(axeRuns);
findings.consoleErrors = [...new Set(findings.consoleErrors)].slice(0, 20);
fs.writeFileSync(path.join(out, "axe.json"), JSON.stringify(axeAll, null, 2));
fs.writeFileSync(path.join(out, "checks.json"), JSON.stringify(findings, null, 2));
fs.writeFileSync(path.join(out, "slop.json"), JSON.stringify(slop, null, 2));
fs.writeFileSync(path.join(out, "wiring.json"), JSON.stringify(wiring, null, 2));

let lostCount = 0;
if (args.before) {
  const k = kept(JSON.parse(fs.readFileSync(args.before, "utf8")), wiring);
  fs.writeFileSync(path.join(out, "kept.json"), JSON.stringify(k, null, 2));
  lostCount = ["links", "fields", "buttons", "forms"].reduce((n, x) => n + k[x].missing.length, 0);
}

const small = Object.entries(findings.widths).map(([w, f]) => `${w}px ${f.smallTargets.length}`).join(", ");
const lines = [
  `Page        ${args.url}`,
  `Shots       ${fs.readdirSync(path.join(out, "shots")).length} in ${path.join(out, "shots")}`,
  `axe         ${axeAll.violations.length} rules violated (${axeAll.violations.reduce((n, v) => n + v.count, 0)} nodes), ${axeAll.incomplete.length} need manual review`,
  ...axeAll.violations.map((v) => `  - ${v.impact} ${v.id}: ${v.help} (${v.count}, ${v.where.join(" ")})`),
  `Focus       ${findings.focus.tabStops} tab stops, ${findings.focus.noVisibleFocus.length} with no visible focus${findings.focus.noVisibleFocus.length ? ": " + findings.focus.noVisibleFocus.slice(0, 5).join("; ") : ""}`,
  `Targets<24  ${small}`,
  `Fake controls ${findings.clickableNonControls.length ? `FAIL ${findings.clickableNonControls.length} clickable non-controls: ${findings.clickableNonControls.slice(0, 5).map((c) => `<${c.tag}> ${c.text}`).join("; ")}` : "pass"}`,
  `Reflow 320  ${findings.reflow320.overflowX ? "FAIL horizontal scroll" : "pass"}   Zoom 200%  ${findings.zoom200.overflowX ? "FAIL horizontal scroll" : "pass"}`,
  `Motion      ${findings.reducedMotion.runningLoops.length ? `FAIL ${findings.reducedMotion.runningLoops.length} looping animations under reduced motion` : "pass"}`,
  `Slop        fonts ${slop.fontFamilies.length} (${slop.fontFamilies.join(", ")}), sizes ${slop.fontSizes.length}, gradient text ${slop.gradientText}, purple gradients ${slop.purpleGradients}, nested cards ${slop.nestedCards}, emoji icons ${slop.emojiIcons.length}, eyebrows ${slop.uppercaseEyebrows}`,
  `Wiring      ${wiring.links.length} links, ${wiring.fields.length} fields, ${wiring.buttons.length} buttons, ${wiring.headings.length} headings`,
  `Console     ${findings.consoleErrors.length} errors`,
];
if (args.before) lines.push(`Kept        ${lostCount ? `FAIL ${lostCount} missing, see kept.json` : "pass, nothing missing"}`);
console.log(lines.join("\n"));
process.exit(lostCount ? 2 : 0);
