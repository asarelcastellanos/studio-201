# Accessibility floor

This file is the accessibility floor for every `/ui` run on every platform. The platform pack (`platforms/<pack>.md`) holds the exact commands, test code and platform numbers. This file holds the target, the design-time checks, the loop, the report rule and the human scripts.

Source labels (S1 to S57) match the list at the end. **Unverified** marks a claim no primary page confirmed.

## 1. Target

- The target is WCAG 2.2 Level AA on every platform, including native apps and games (S1).
- Every check in this file is a **Floor** rule. A Floor failure blocks "done". The two house rules at the end of this section are the only exceptions.
- Contrast passes or fails on WCAG 2 ratios only. Do not use APCA as the pass rule. The WCAG 3 draft dropped it, and the April 2026 editor's draft says the WCAG 3 contrast algorithm "is yet to be determined" (S5). APCA may appear as a second, advisory number.
- Do not design to WCAG 3 scoring. W3C says WCAG 3 "will not supersede WCAG 2" and is "a few more years" from a standard (S4).
- Two AAA criteria are house rules at Reflex tier: 2.4.13 Focus Appearance (S2) and 2.3.3 Animation from Interactions (S1). Apple already asks every app to respond to Reduce Motion (S19).

## 2. Design-time checks

Run these on the design spec, the tokens and `DESIGN.md` before writing screens, then again on the built UI in step 4 (check).

| Type | Meaning |
| --- | --- |
| Auto | The agent runs a script or checker and reads pass or fail |
| Agent-manual | The agent checks it by driving the app or reading screenshots, with judgment |
| Human | A person with a screen reader or the real device setting |

The platform pack gives the per-platform number where a row says "pack".

| ID | Check | Threshold | How to check | Type |
| --- | --- | --- | --- | --- |
| X1 | Text contrast | Normal text 4.5:1 against its background (1.4.3, S1) | `contrast.py` on every text and background token pair, in every theme and state (hover, pressed, disabled is exempt) | Auto |
| X2 | Large text contrast | 3:1 for large text. WCAG large is 18pt, or 14pt bold (S1). Apple: 18pt and up, or bold (S19). Android: 18sp and up, or 14sp bold and up (S24) | `contrast.py`, read the large-text column. Use it only when the token is really that size | Auto |
| X3 | Non-text contrast | 3:1 against adjacent colors for input borders, toggle and checkbox states, icons that carry meaning, chart lines (1.4.11, S1) | `contrast.py` on each border, icon and state color against its neighbor | Auto |
| X4 | Focus indicator | Solid outline of 2px or more, 3:1 against adjacent colors (1.4.11) and a 3:1 change from unfocused (2.4.13, S2). It can pass one and fail the other (S2) | `contrast.py` twice. Focus color against the page, and focused against unfocused | Auto |
| X5 | Visible focus and focus not hidden | Every focusable element shows focus (2.4.7). Sticky headers, toolbars and banners never fully cover it (2.4.11, S1) | Tab through every screen. Screenshot each stop. Check the outline is drawn and not covered | Agent-manual |
| X6 | Focus order | Order preserves meaning and matches reading order (2.4.3, S1). No keyboard trap (2.1.1, S1) | Number the focus order in the spec. Record the real order with the pack's keyboard pass and compare | Agent-manual |
| X7 | Target size | Web 24x24 CSS px (2.5.8, S1). iOS and iPadOS 44x44pt, macOS 28x28pt default and 20x20pt minimum, visionOS 60x60pt (S19). Android 48x48dp (S24). Windows 40x40 epx (S31) | Read component sizes from the spec and the rendered bounding boxes | Auto |
| X8 | Text scaling | Text survives 200% with no loss (1.4.4, S1). Apple Dynamic Type at least 200%, 140% on watchOS (S19). Android 200% since Android 14, text in sp, never sp for padding (S28). Games 200% of the default (S36) | Type uses scaling units (rem, Dynamic Type styles, sp). Screenshot at the largest size. No clipped or overlapping text | Agent-manual |
| X9 | Reflow and text spacing | No two-way scroll at 320 CSS px wide or 256 tall (1.4.10). Content survives line height 1.5, paragraph spacing 2, letter 0.12, word 0.16 times the font size (1.4.12, S1) | Web: render at 320 px and with the spacing override, check scroll width. Native: smallest window or device | Agent-manual |
| X10 | Color not alone | Every state, error, link, chart series or team shown by color also has an icon, text, shape or pattern (1.4.1, S1, S19) | List every color-coded state in the spec and name its second cue. Check a grayscale screenshot | Agent-manual |
| X11 | Motion and reduced motion | Every animation has a reduced-motion path. Slides, zooms, parallax and blur become fades or nothing (S16, S19). Auto-moving content over 5 seconds has a pause control (2.2.2, S1). No information depends on motion alone | Render with reduced motion on (pack command). Compare frames. Find every carousel, ticker and autoplay | Agent-manual |
| X12 | Flashing | No more than 3 flashes per second, or flash area under 341x256 CSS px at 1024x768 (2.3.1, S1, S3) | Review effects, loaders and video. For video and games, run PEAT or the Harding FPA on a capture (S3) | Agent-manual |
| X13 | Labels and names | Every control has a name. Icon-only controls have a written name in the spec. The spoken name starts with the visible label (2.5.3, S1). Decorative images are hidden, informative ones have a real description | Checker output for missing names. Read every name and alt text for meaning, since checkers pass blank alt on informative images (S53) | Auto for presence, Human for accuracy |
| X14 | Forms and errors | Every input has a visible, programmatically tied label. A placeholder is never the label (S1, S15). Errors name the field and the fix in text, not only a red border (3.3.1, 3.3.3, S1). Data already entered is not asked again (3.3.7, S1) | Read each form in the spec and the built UI. Submit empty and invalid values, read each message | Agent-manual |
| X15 | Authentication | Paste and password managers work. A non-memory option exists, such as passkeys or email links. No puzzle without an alternative (3.3.8, S1, S12) | Read the login spec. Try paste into each field | Agent-manual |
| X16 | Gestures and drag | Every swipe, drag, pinch or multi-finger action has a single-tap or button alternative (2.5.7, S1, S19) | List gestures in the spec and name each alternative | Agent-manual |
| X17 | Headings and structure | Visual structure is exposed in code: headings, lists, tables, landmarks or platform containers (1.3.1, S1). Web uses native elements before ARIA (S13, S14). Help appears in the same place on every screen (3.2.6, S1) | Read the heading outline and landmarks from the accessibility tree. Compare to the visual hierarchy | Agent-manual |
| X18 | Dark and high-contrast modes | X1 to X4 pass in light, dark and every theme (S19). Colors map to system colors in Windows contrast themes and web forced colors (S17, S30). Apple Increase Contrast variant is defined (S19). No meaning carried by `box-shadow` or background images in forced colors (S17) | Render each mode (pack command), screenshot, rerun `contrast.py` on the mode's tokens | Agent-manual |
| X19 | Captions and audio | Recorded video with speech has captions (1.2.2, A). Live video has captions and recorded video has audio description (1.2.4, 1.2.5, AA, S1). Sound cues have a visual or haptic pair (S19). Games: subtitles on by default, speaker named, lines under 40 characters, 2 lines at most, size to 200% (S37) | List every media item and sound cue and name its text or visual pair | Agent-manual |
| X20 | Plain language | Common words, no jargon, needed terms defined. One primary action per screen or step. Controls and content do not move unexpectedly. Form state is saved and timeouts warn first (S12) | Read every label, error and heading in the build. Flag jargon and screens with two primary actions | Agent-manual |
| X21 | Localization and right-to-left | Page or app language is set (3.1.1, S1). Web: `<html lang>` is missing on 13.5% of home pages (S52). RTL: `dir="rtl"` on `html`, `dir="auto"` on user text, logical properties (start and end, not left and right), direction in markup, not CSS (S18). Directional icons are marked for mirroring | Render in an RTL locale. Check the layout mirrors and numbers and user text keep their direction | Agent-manual |
| X22 | Games extras | Default text console 26px at 1080p, PC 18px at 1080p (S36). Controls can be remapped. Separate volume for effects, speech and music. Menus use the gameplay input method (S38) | Measure text height from a 1080p screenshot with the XAG 101 method (S36). Read the settings screens | Agent-manual |

## 3. Contrast

Run the bundled script for every color pair. Do not estimate contrast by eye.

```
python3 -I scripts/contrast.py <fg> <bg>
```

- It takes two hex colors and prints the WCAG ratio and the AA and AAA pass for normal and large text.
- Run it on tokens before build (X1 to X4) and on the rendered colors of every theme after build (X18).
- Text on an image or gradient: run it on the lightest and darkest background color under the text.
- Check values from the same formula: `9ca3af` on white is 2.54:1 and fails. `6b7280` on white is 4.83:1. `767676` on white is 4.54:1 and passes barely (S1 formula, computed on 2026-12-01).

## 4. Verification loop

Prompt rules alone do not hold. Suh et al. found plain prompting strategies gave limited gains, while a feedback loop that fed checker results back to the model did much better (S54). CodeA11y found developers did not ask for accessibility and skipped manual steps (S53). So `/ui` runs the checks itself and asks for nothing.

```
 build
   |
   v
 run the pack's automated checks  <--------------+
   |                                             |
   +-- violations --> paste the checker output   |
   |                  into the fix step, fix ----+
   |                  (at most 3 rounds)
   v
 needs-review results --> manual list, never a pass
   |
   v
 report (section 5)
```

1. Run every automated check in the pack's "Accessibility checks" section, on every screen and key state (menu open, modal open, error state, empty state).
2. Feed the raw checker output, with rule IDs and element selectors, into the fix step. Fix the cause, not the checker.
3. Rerun the same checks. Stop after 3 rounds and report what still fails.
4. Treat axe `incomplete` results as manual tasks, never as passes (S44). The same applies to IBM `potentialviolation`, Lighthouse manual audits, and any "needs review" or "warning" result in another tool.
5. A suppressed or ignored finding needs a written reason, an owner and an expiry date (S32).
6. Any automated failure left after round 3 blocks "done". Report it with the output.
7. A Lighthouse score of 100 proves only that the automated audits passed (S48).

## 5. Reporting rule

Never write "accessible", "fully accessible", "WCAG compliant" or "meets WCAG". Automated tools cannot prove any of those. WebAIM says "Absence of detected errors does not indicate that a page is accessible or conformant" (S52).

Every report has these parts:

| Part | Content |
| --- | --- |
| Automated checks passed | Tool, version, command, scope (screens and states) and result, with the output |
| Coverage note | "Automated tools catch about 57% of accessibility issues by count (Deque, 57.38% across 13,000+ pages, S50). The rest needs the manual checks below." |
| Agent-manual checks | Each D-row the agent checked by driving the app, with result and screenshot |
| Agent-manual left | D-rows and needs-review results the agent did not finish |
| Human checks left | The screen reader script for the platform (section 6), alt text and label accuracy, and any Human row |

Coverage numbers to quote correctly:

- The 57% is by issue count. Contrast alone is 30.08% of all issues. Automation caught 83.11% of contrast issues but 45.17% of 1.3.1 Info and Relationships issues (S50).
- The axe-core README says "on average 57% of WCAG issues" (S43).
- On a page with 143 known barriers, the best single tool found 41% and all tools combined found 71% (S51, 2017).

## 6. Human screen reader scripts

Give the matching script to the owner in the report. Each step passes or fails. The screen reader and browser pairs are common practice, **unverified** against a single source.

### Web

1. Use NVDA with Firefox or Chrome on Windows, or VoiceOver with Safari on macOS (Command-F5 toggles VoiceOver, S23).
2. Press Tab from the top. Every interactive element is reached, in reading order, with a visible focus ring.
3. Each control speaks a name, a role and a state, such as "Subscribe, button" or "Email, edit text, required".
4. Jump by headings and landmarks. The outline matches the page's visual structure.
5. Submit the main form with an error. The error is announced and names the field and the fix.
6. Open and close a menu or modal. Focus moves in, stays inside, and returns to the trigger on close.
7. Finish the main task without a mouse or screen.

### Apple (iOS, iPadOS, macOS)

1. Turn on VoiceOver. On Mac, press Command-F5 (S23).
2. Swipe right through every element on each screen. Every control speaks a name and a trait. Decorative images are skipped (S19).
3. The reading order matches the visual order.
4. Double-tap each control. It does what its name says.
5. Errors, toasts and loading states are announced.
6. Set the largest Dynamic Type size and repeat step 2. Nothing is clipped or lost (S19).
7. With Voice Control, say "Tap" and a visible label. The control activates (S19).
8. Finish the main flow with VoiceOver only.

### Android

1. Turn on TalkBack.
2. Swipe right through every element. Icons and images speak a description. Decorative images are skipped (S24, S25).
3. Labels do not repeat the role, such as "Send button, button" (S24).
4. Items in a list have unique labels.
5. Alerts and errors are read when they appear (S25).
6. Set font size to the maximum (200% on Android 14 and later, S28) and repeat step 2.
7. With Switch Access group selection, only actionable items highlight, each once (S25).
8. Finish the main flow with TalkBack only.

### Windows

1. Start Narrator with Windows + Ctrl + Enter (S32).
2. Use Tab, the arrow keys and Caps Lock + arrows through the app. Every control speaks a name, a control type and a state (S32).
3. Press Caps Lock + Shift + Enter to list controls. The list matches what is on screen (S32).
4. Tab order is logical. Arrow keys move inside composite controls. Enter or Space activates (S32).
5. Turn on Narrator developer mode (Ctrl + Caps Lock + F12). Only intended elements are exposed (S32).
6. Toggle a contrast theme with Left Alt + Left Shift + Print Screen and test all four built-in themes. Text and borders stay visible (S30).
7. Finish the main flow with Narrator and keyboard only.

### Games

1. Play the first 10 minutes with sound off. No story beat or cue is missed (S37).
2. Turn on the largest subtitle size. Subtitles name the speaker and do not cover key UI (S37).
3. Remap the controls. The remap works in menus and gameplay (S38).
4. Navigate every menu with the gameplay input method only (S38).
5. If the engine exposes a screen reader bridge, turn on the platform screen reader and move through the main menu. Every item speaks a name. Unity has an Accessibility module that reports to TalkBack, VoiceOver and Narrator (S41, **unverified**).
6. If the game has player chat, a deaf player and a blind player can each use it. US CVAA rules apply to in-game chat (S39, S40, **unverified**).

## 7. Mistakes AI-generated UI makes

The peer-reviewed studies measure LLM web code in lab tasks. The specific lists come from practitioner posts with no data (S55, S56). The web rows have a native equivalent in each pack.

| Mistake | Fix | Evidence |
| --- | --- | --- |
| Low-contrast gray text | Run `contrast.py` on every text token, 4.5:1 | On 83.9% of home pages (S52). Copilot missed hover-state contrast (S53) |
| Missing alt text, or placeholder alt left in | A real description, or empty alt only for decoration | On 53.1% of home pages (S52). Developers accepted `alt = "" // Add your text here` (S53) |
| Input with no label, or placeholder as label | A visible label tied to the input | 51% of home pages lack labels (S52). Placeholder is not a label (S15) |
| Icon-only button with no name | A name that matches the icon's meaning | Empty buttons on 30.6%, empty links on 46.3% of home pages (S52) |
| Clickable `div` or `span` | Native `<button>` or `<a>`, or the platform's button control | S55, S56. Breaks the first rule of ARIA (S13) |
| `outline: none` with no replacement | `:focus-visible` with a 2px outline at 3:1 | S55, S56. Fails 2.4.7 (S1) |
| Accessible name differs from visible text | Start the name with the visible label | S55. Fails 2.5.3 (S1) |
| Color as the only state signal | Add an icon or text | S56. Fails 1.4.1 (S1) |
| Animation with no reduced-motion path | A reduced-motion variant for every animation | S56. Apple asks every app to respond to Reduce Motion (S19) |
| Wrong or extra ARIA | Native elements first | LLMs "struggle" with ARIA (S54). Pages with ARIA average 59.1 errors against 42 without, not proven causal (S52) |
| Missing page language | `<html lang>` or the platform locale setting | On 13.5% of home pages (S52) |
| Calling the result "accessible" | Use the section 5 report | WebAIM (S52), Playwright (S42) |

## 8. Legal context

Secondary. It changes only which version and dates to name to the owner. WCAG 2.2 AA covers every row.

- European Accessibility Act applies since 28 June 2025 to e-commerce, banking, e-books, transport and devices sold to EU consumers (S7, S8, secondary).
- EN 301 549 v4.1.1 (WCAG 2.2 AA) was published 2 September 2026. Official Journal citation expected 22 January 2027 (S6, secondary).
- US ADA Title II requires WCAG 2.1 AA for state and local government web and apps by 26 April 2027 (50,000 or more people) or 26 April 2028 (smaller) (S9, secondary).
- Games with player chat fall under US CVAA rules since 1 January 2019 (S39, S40, **unverified**).

## Sources

| ID | Source |
| --- | --- |
| S1 | WCAG 2.2, https://www.w3.org/TR/WCAG22/ |
| S2 | Understanding 2.4.13, https://www.w3.org/WAI/WCAG22/Understanding/focus-appearance.html |
| S3 | Understanding 2.3.1, https://www.w3.org/WAI/WCAG22/Understanding/three-flashes-or-below-threshold.html |
| S4 | WCAG 3 intro, https://www.w3.org/WAI/standards-guidelines/wcag/wcag3-intro/ |
| S5 | Roselli, WCAG3 contrast, https://adrianroselli.com/2026/04/wcag3-contrast-as-of-april-2026.html (secondary) |
| S6 | Deque, EN 301 549 v4.1.1, https://www.deque.com/blog/en-301-549-v4-1-1-is-final-what-changed-what-it-means-and-what-you-should-do/ (secondary) |
| S7 | Siteimprove, EAA, https://www.siteimprove.com/blog/european-accessibility-act-what-june-2025-deadline-means/ (secondary) |
| S8 | European Commission, EAA, https://commission.europa.eu/strategy-and-policy/policies/justice-and-fundamental-rights/disability/union-equality-strategy-rights-persons-disabilities-2021-2030/european-accessibility-act_en |
| S9 | Seyfarth, ADA Title II dates, https://www.adatitleiii.com/2026/04/doj-extends-ada-title-ii-website-accessibility-deadlines-for-governmental-entities-but-litigation-and-compliance-risks-remain/ (secondary) |
| S12 | W3C COGA, https://www.w3.org/TR/coga-usable/ |
| S13 | Using ARIA, https://www.w3.org/TR/using-aria/ |
| S14 | ARIA APG, https://www.w3.org/WAI/ARIA/apg/practices/read-me-first/ |
| S15 | W3C forms tutorial, https://www.w3.org/WAI/tutorials/forms/instructions/ |
| S16 | MDN prefers-reduced-motion, https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion |
| S17 | MDN forced-colors, https://developer.mozilla.org/en-US/docs/Web/CSS/@media/forced-colors |
| S18 | W3C i18n RTL, https://www.w3.org/International/questions/qa-html-dir |
| S19 | Apple HIG Accessibility, https://developer.apple.com/design/human-interface-guidelines/accessibility |
| S23 | Apple VoiceOver on Mac, https://support.apple.com/guide/voiceover/turn-voiceover-on-or-off-vo2682/mac |
| S24 | Android accessible apps, https://developer.android.com/guide/topics/ui/accessibility/apps |
| S25 | Android testing, https://developer.android.com/guide/topics/ui/accessibility/testing |
| S28 | Android 14 features, https://developer.android.com/about/versions/14/features |
| S30 | Windows contrast themes, https://learn.microsoft.com/en-us/windows/apps/design/accessibility/high-contrast-themes |
| S31 | Windows targeting, https://learn.microsoft.com/en-us/windows/apps/design/input/guidelines-for-targeting |
| S32 | Windows accessibility testing, https://learn.microsoft.com/en-us/windows/apps/design/accessibility/accessibility-testing |
| S36 | XAG 101, https://learn.microsoft.com/en-us/gaming/accessibility/xbox-accessibility-guidelines/101 |
| S37 | XAG 104, https://learn.microsoft.com/en-us/gaming/accessibility/xbox-accessibility-guidelines/104 |
| S38 | Game Accessibility Guidelines, https://gameaccessibilityguidelines.com/full-list/ |
| S39 | FCC games, https://www.fcc.gov/consumers/guides/accessibility-communications-video-games (**unverified**) |
| S40 | Perkins Coie, https://perkinscoie.com/insights/update/new-accessibility-requirements-effect-video-game-software (secondary) |
| S41 | Unity accessibility, https://docs.unity3d.com/Manual/accessibility/module-intro.html (**unverified**) |
| S42 | Playwright accessibility, https://playwright.dev/docs/accessibility-testing |
| S43 | axe-core README, https://github.com/dequelabs/axe-core |
| S44 | axe-core API, https://github.com/dequelabs/axe-core/blob/develop/doc/API.md |
| S48 | Lighthouse scoring, https://developer.chrome.com/docs/lighthouse/accessibility/scoring |
| S50 | Deque coverage report, https://www.deque.com/automated-accessibility-coverage-report/ |
| S51 | UK GDS tools test, https://accessibility.blog.gov.uk/2017/02/24/what-we-found-when-we-tested-tools-on-the-worlds-least-accessible-webpage/ |
| S52 | WebAIM Million 2026, https://webaim.org/projects/million/ |
| S53 | CodeA11y, https://arxiv.org/abs/2502.10884 |
| S54 | Suh et al., https://arxiv.org/abs/2503.15885 |
| S55 | Patil, https://dev.to/giriprasad_patil_c2719c67/4-accessibility-mistakes-ai-coding-assistants-make-and-how-to-catch-them-19n (practitioner) |
| S56 | Aljunaidy, https://uxskill.laithjunaidy.com/blog/ai-generated-ui-accessibility.html (practitioner) |
| S57 | Playwright page.emulateMedia, https://playwright.dev/docs/api/class-page#page-emulate-media |
