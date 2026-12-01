# Apple pack

iOS, iPadOS and macOS, in SwiftUI, UIKit and AppKit. Source labels in brackets link to the list at the end. Commands marked "verified" were run on Xcode 27.2 (build 27B52) with the iOS 27.2 simulator on 2026-12-01.

## 1. Detect

| Marker | Means |
| --- | --- |
| `*.xcodeproj`, `*.xcworkspace`, `Package.swift`, `project.yml` (XcodeGen) | Apple pack |
| `import SwiftUI` | SwiftUI. Use rows marked SwiftUI first |
| `import UIKit`, `UIViewController`, storyboards | UIKit (iOS, iPadOS) |
| `import AppKit`, `NSViewController`, `NSWindow` | AppKit (macOS) |
| `SUPPORTED_PLATFORMS` in `xcodebuild -showBuildSettings` holds `iphoneos` or `macosx` | iOS or macOS target. Platform key unverified, read from local `xcodebuild -showBuildSettings` output |
| `TARGETED_DEVICE_FAMILY` holds `2` | iPad support. Load the iPadOS rows. Unverified key |

A project can ship several platforms. Check each target and apply the matching sub-rows. A watchOS or visionOS target is out of scope for this pack. Say so in the assumptions block.

## 2. Load

All optional. Use one when present. Never require one. Install only with the owner's yes.

| Tool | Adds | Install or call | Source |
| --- | --- | --- | --- |
| `swiftui-pro` (Paul Hudson) | Review for deprecated API, data flow, HIG design, Dynamic Type, VoiceOver, Reduce Motion | https://github.com/twostraws/SwiftUI-Agent-Skill. Install per its README | [skills] |
| `swiftui-expert-skill` (Antoine van der Lee) | State and `@Observable`, layout, Liquid Glass, API migration | https://github.com/AvdLee/SwiftUI-Agent-Skill. Install per its README | [skills] |
| Dimillian Skills | `swiftui-ui-patterns`, `swiftui-liquid-glass`, `swiftui-view-refactor`. Written for Codex | https://github.com/Dimillian/Skills | [skills] |
| Xcode MCP | Project reads, builds, docs search. Needs Xcode open with the project and external agents allowed in Intelligence settings | `claude mcp add --transport stdio xcode -- xcrun mcpbridge`, or `codex mcp add xcode -- xcrun mcpbridge`. `xcrun mcpbridge --help` runs locally (verified) | [xcode-mcp] |
| Xcode `RenderPreview` MCP tool | Renders a SwiftUI preview to an image | Same server. Unverified, community docs only | [xcode-tools] |

No skill covers AppKit first [skills]. For AppKit, use this pack alone.

## 3. Platform rules

Floor blocks. Reflex is waivable with stated evidence. Finish is reported. "Audit" means the XCUITest audit in section 6.

| ID | Tier | Rule | How to check | Source |
| --- | --- | --- | --- | --- |
| A1 | Floor | Text contrast at least 4.5:1, or 3:1 at 18 pt or bold, in light, dark and Increase Contrast | Audit `.contrast`. Contrast script on screenshots | [hig-a11y] |
| A2 | Floor | Targets: iOS and iPadOS 44x44 pt default, 28x28 pt minimum. macOS 28x28 pt default, 20x20 pt minimum | Audit `.hitRegion`. Read frames and `.frame(minWidth:minHeight:)` | [hig-a11y] |
| A3 | Floor | Every control has a label that names its action, not its glyph | Audit `.sufficientElementDescription`. Read labels in the wiring dump | [hig-a11y], [apple-glass] |
| A4 | Floor | Text uses text styles and scales to at least 200 percent with no clipping (iOS, iPadOS) | Grep `.font(.system(size:` and `UIFont.systemFont(ofSize:`. Audit `.dynamicType`, `.textClipped` at AX xxxl | [hig-type], [hig-a11y] |
| A5 | Floor | Color is never the only signal | Agent-manual. Check each state for an icon, shape or text | [hig-a11y] |
| A6 | Floor | Every gesture has an onscreen control | Agent-manual. List swipe, drag and long-press handlers and their button twins | [hig-a11y] |
| A7 | Floor | Custom motion reads Reduce Motion and drops to fades | Grep `accessibilityReduceMotion` where `withAnimation` or `.animation` appears | [hig-a11y], [apple-reducemotion] |
| A8 | Floor | Custom translucency turns opaque with Reduce Transparency | Grep `accessibilityReduceTransparency` where materials or opacity backgrounds appear | [apple-reducetransparency] |
| A9 | Floor | No auto-dismissing views that hold information | Grep timers that dismiss views | [hig-a11y] |
| A10 | Reflex | Semantic colors only in views. Custom colors live in an asset catalog Color Set with light, dark and high-contrast variants | Grep hex literals and `Color(red:` in view code | [hig-color], [hig-dark], [apple-glass] |
| A11 | Reflex | Liquid Glass only in the control and navigation layer. No `glassEffect` on rows, cards or backgrounds | Grep `glassEffect` and read each use | [hig-materials] |
| A12 | Reflex | No custom backgrounds on tab bars, toolbars, split views, sheets or popovers. Use the scroll edge effect | Grep `toolbarBackground`, `UITabBarAppearance`, `.background(` on bars | [apple-glass], [hig-layout] |
| A13 | Reflex | No glass on glass | Read nested `GlassEffectContainer` and glass styles | [apple-glass] |
| A14 | Reflex | Clear glass only over rich media, with a 35 percent dark dimming layer over bright content | Read screenshots | [hig-materials] |
| A15 | Reflex | Lay out by size class, not idiom or orientation | Grep `userInterfaceIdiom`, `UIDevice.current` in layout code | [hig-layout] |
| A16 | Reflex | SF Symbols for interface icons. No web icon sets | Grep icon packages and SVG copies | [hig-symbols] |
| A17 | Reflex | Standard components before custom ones (`Button`, `Toggle`, `Slider`, `TabView`) | Read custom-drawn controls | [apple-glass], [hig-haptics] |
| A18 | Reflex | One prominent button per view. A destructive action never takes the primary role | Read button styles | [hig-buttons] |
| A19 | Reflex | Standard Back and Close buttons, not text labels | Read toolbars | [hig-toolbars] |
| A20 | Reflex | iOS: top-level navigation is a bottom tab bar with labels, never actions, no hamburger | Read the root view | [hig-tabbars] |
| A21 | Reflex | iPadOS: `TabView` with `.sidebarAdaptable`. Works at any window size. Common commands in the menu bar | Read the root view. Screenshot two window sizes | [hig-tabbars], [hig-ipados], [apple-glass] |
| A22 | Reflex | macOS: every toolbar command also exists in the menu bar, with keyboard shortcuts | Diff toolbar items against `.commands` or `NSMenu` items | [hig-macos], [hig-toolbars] |
| A23 | Reflex | macOS: no primary controls or key information at the bottom of a window or sidebar | Read screenshots | [hig-layout], [hig-sidebars] |
| A24 | Reflex | macOS: window title names the document or view, not the app | Read window titles | [hig-toolbars] |
| A25 | Finish | Text no smaller than 11 pt on iOS or 10 pt on macOS. Avoid Ultralight, Thin and Light | Grep size values and weights | [hig-type] |
| A26 | Finish | Padding about 12 pt around bezeled elements, about 24 pt around unbezeled ones | Read padding values | [hig-a11y] |
| A27 | Finish | Section headers in title-style capitalization, not all caps | Grep `.textCase(.uppercase)` and all-caps strings | [apple-glass] |
| A28 | Finish | Corners concentric with their container | Read `ConcentricRectangle` or matching radii | [apple-glass] |
| A29 | Finish | macOS push buttons that open a window end with an ellipsis | Read button titles | [hig-buttons] |
| A30 | Finish | App icon built as Icon Composer layers with no baked shadows, gloss or text | Check the icon asset | [hig-appicons] |

Apple publishes no spacing scale. An 8 pt grid is a community habit, unverified [native]. Do not cite one as Apple's.

## 4. Tokens and components

Apple has no token file. Text styles, semantic colors and materials act as the tokens [native].

| Token | Where it lives | Read | Write |
| --- | --- | --- | --- |
| Color | `*.xcassets/<Name>.colorset/Contents.json`, with `appearances` for dark and high contrast | `find . -name "*.colorset"` | Add a Color Set with all three variants. Use `Color("Name")` |
| Semantic color | System | Grep `Color.primary`, `.secondary`, `Color(.label)`, `.separator` | Prefer these over custom colors |
| Type | Text styles | Grep `.font(` | `.font(.body)`, `.font(.title2)`. Custom fonts through `Font.custom(_:size:relativeTo:)` |
| Spacing | Project constants if any | Grep `enum Spacing`, `struct Theme`, `static let padding` | Record the scale in `DESIGN.md` |
| Material | System | Grep `.background(.regularMaterial`, `glassEffect`, `.buttonStyle(.glass` | Standard materials in content. Glass on controls only |

Text styles at the default size, in pt [hig-type]:

| Style | iOS size / leading | macOS size / line height |
| --- | --- | --- |
| Large Title | 34 / 41 | 26 / 32 |
| Title 1 | 28 / 34 | 22 / 26 |
| Title 2 | 22 / 28 | 17 / 22 |
| Title 3 | 20 / 25 | 15 / 20 |
| Headline | 17 / 22 Semibold | 13 / 16 Bold |
| Body | 17 / 22 | 13 / 16 |
| Callout | 16 / 21 | 12 / 15 |
| Subheadline | 15 / 20 | 11 / 14 |
| Footnote | 13 / 18 | 10 / 13 |
| Caption 1 | 12 / 16 | 10 / 13 |
| Caption 2 | 11 / 13 | 10 / 13 Medium |

macOS has no user Dynamic Type setting [apple-dynamictype].

Components to name in the design output: `NavigationStack`, `NavigationSplitView`, `TabView` (`.sidebarAdaptable` on iPad), `Form` with the grouped style, `List`, `toolbar` with `ToolbarSpacer`, `inspector(isPresented:content:)`, `.buttonStyle(.glass)` [apple-glass]. AppKit: `NSSplitViewController`, `NSGlassEffectView`, `NSButton.BezelStyle.glass` [apple-glass].

## 5. Render and screenshot

`xcodebuild` cannot render SwiftUI previews or snapshot views. `xcodebuild -help` lists no preview, snapshot or render option (checked). The route is to build, run in the simulator, then screenshot. UI test attachments are the second route.

iOS and iPadOS (all verified unless marked):

```sh
D="iPhone 18 Pro"                       # xcrun simctl list devices available
xcrun simctl bootstatus "$D" -b         # boots and waits
xcrun simctl status_bar "$D" override --time "9:41" --batteryState charged \
  --batteryLevel 100 --cellularBars 4 --wifiBars 3 --dataNetwork wifi
xcodebuild -scheme <Scheme> -destination "platform=iOS Simulator,name=$D" \
  -derivedDataPath dd build
xcrun simctl install "$D" dd/Build/Products/Debug-iphonesimulator/<App>.app
xcrun simctl ui "$D" appearance dark                  # or light
xcrun simctl ui "$D" content_size accessibility-extra-extra-extra-large
xcrun simctl ui "$D" increase_contrast enabled        # or disabled
xcrun simctl launch "$D" <bundle.id>                  # args may follow the id
sleep 3; xcrun simctl io "$D" screenshot shots/<screen>-<variant>.png
xcrun simctl terminate "$D" <bundle.id>
```

Valid `content_size` values (from `xcrun simctl ui` help): `extra-small`, `small`, `medium`, `large` (default), `extra-large`, `extra-extra-large`, `extra-extra-extra-large`, `accessibility-medium`, `accessibility-large`, `accessibility-extra-large`, `accessibility-extra-extra-large`, `accessibility-extra-extra-extra-large`.

Per-launch text size without changing the device: `xcrun simctl launch "$D" <bundle.id> -UIPreferredContentSizeCategoryName UICTContentSizeCategoryAccessibilityXXXL` (verified, the app read `accessibility5`; `...AccessibilityL` read `accessibility2`).

Reduce Motion: `xcrun simctl spawn "$D" defaults write com.apple.Accessibility ReduceMotionEnabled -bool true` writes and reads back (verified). Whether a running app picks it up is unverified. Relaunch the app, and confirm with a debug readout of `accessibilityReduceMotion` before trusting the shot.

Cleanup: `xcrun simctl ui "$D" content_size large`, `appearance light`, `increase_contrast disabled`, `status_bar "$D" clear`, then `xcrun simctl shutdown "$D"` if the run booted it (all verified).

Required variants:

| Variant | iOS | iPadOS | macOS |
| --- | --- | --- | --- |
| Sizes | `iPhone 17e` and `iPhone 18 Pro Max` | `iPad mini (A20 Pro)` and `iPad Pro 13-inch (M5)`, plus a resized window (not run) | Smallest and a large window size |
| Light and dark | Yes | Yes | Yes |
| Largest text | `accessibility-extra-extra-extra-large` | Same | None. macOS has no Dynamic Type [apple-dynamictype] |
| Increase Contrast | Yes | Yes | Not run |
| Reduce Motion | One shot of each animated state | Same | Not run |

Device names come from this Mac's simulator list. Pick the closest on another Mac.

Before and after shots of a redesign share the device, appearance, `content_size`, Increase Contrast setting and status bar override. Name files `<screen>-<device>-<appearance>-<size>.png`.

macOS (not run, from the `xcodebuild` help and the `screencapture` man page): build with `xcodebuild -scheme <Scheme> -destination 'platform=macOS' build`. Capture a window with `screencapture -x -o -l <windowid> out.png`. Finding the window ID needs a `CGWindowListCopyWindowInfo` helper, and the terminal needs Screen Recording permission. Prefer UI test screenshots from the template on macOS.

## 6. Accessibility checks

Automated. Copy `templates/apple/AccessibilityAuditTests.swift` into the UI test target, edit its `screens` list, then run:

```sh
xcodebuild test -scheme <Scheme> -destination "platform=iOS Simulator,name=$D" \
  -only-testing:<UITestTarget>/AccessibilityAuditTests -resultBundlePath out.xcresult
xcrun xcresulttool export attachments --path out.xcresult --output-path att/
```

Both verified on a throwaway SwiftUI app. Exit code 65 means a test failed. `att/manifest.json` maps each test to its screenshots and the `wiring.json` file.

| Test | Does | Catches |
| --- | --- | --- |
| `testAuditDefaultText` | Launches, screenshots and runs `performAccessibilityAudit(for:)` on each screen | Contrast, hit region, element detection, element description. iOS adds trait. macOS adds action and parent-child |
| `testAuditLargestText` (iOS only) | Same at `UICTContentSizeCategoryAccessibilityXXXL` | Dynamic Type support, clipped text |
| `testWiringDump` | See section 7 | Missing controls |

Audit types per platform come from `XCUIAccessibilityAuditTypes.h` in Xcode 27.2. All: `.contrast`, `.elementDetection`, `.hitRegion`, `.sufficientElementDescription`. iOS only: `.dynamicType`, `.textClipped`, `.trait`. macOS only: `.action`, `.parentChild`. Scope with `auditTypes` in the template.

Read a failure:

- Each issue prints one line: `A11Y-ISSUE <screen>-<variant> [<identifier>] '<label>' <compactDescription>: <detailedDescription>`. Grep the `xcodebuild` log for `A11Y-`.
- `xcrun xcresulttool get test-results tests --path out.xcresult` lists the failure names.
- An issue with no element or no identifier is keyed `-:<compactDescription>`. To skip it, add the key with a reason to `ignored`. The report lists every ignored entry.
- Feed the issue lines into the fix step and rerun, at most 3 rounds [llm-a11y-loop].

The audit covers only what is on screen [wwdc-audit]. Add a `screens` entry for every sheet, menu and scrolled-off section. Apple says audits supplement manual testing and do not replace it [wwdc-audit], [apple-audit].

Manual checks:

| Check | Type |
| --- | --- |
| Read the AX xxxl screenshots for clipped, overlapping or truncated text | Agent-manual |
| Read dark and Increase Contrast screenshots for unreadable text and lost boundaries | Agent-manual |
| Check each state carries a non-color cue (A5) | Agent-manual |
| Read every label in the wiring dump. Each must name the action, not the glyph | Agent-manual |
| Confirm Reduce Motion removes slides, zooms and parallax (A7) | Agent-manual |
| Swipe through each screen with VoiceOver. Every control announces name, role and state in a logical order | Human |
| Run the main flow with Switch Control and Voice Control ("Tap <label>") | Human |
| Run the main flow with Full Keyboard Access on iPad and Mac | Human |
| macOS: VoiceOver (Command-F5) through each window and menu | Human |

## 7. Wiring check

The template's `testWiringDump` walks `app.snapshot()` and records buttons, links, text fields, secure fields, search fields, text views, switches, toggles, sliders, steppers, pickers, segmented controls, tabs, menu items, menu bar items, static texts and navigation bars. Each row holds `type`, `id`, `label`, `placeholder` and `enabled`. It prints the JSON between `WIRING-DUMP-BEGIN` and `WIRING-DUMP-END` and attaches it as `wiring.json`.

```
before redesign: run testWiringDump --> att-before/<uuid>.json
after redesign:  run testWiringDump --> att-after/<uuid>.json
compare (screen, type, id or label), static texts excluded
any row missing after --> the check fails
```

```sh
python3 -I -c '
import json,sys
def keys(p): return {(s["screen"],e["type"],e["id"] or e["label"])
  for s in json.load(open(p)) for e in s["elements"] if e["type"]!="staticText"}
b,a=keys(sys.argv[1]),keys(sys.argv[2])
print("missing after:",sorted(b-a)); print("new after:",sorted(a-b))
' <before.json> <after.json>
```

Verified: removing a `Link` from the test app printed `missing after: [('launch', 'link', 'help')]`. Add `accessibilityIdentifier` to controls without one before the before-run, so label changes do not read as removals. Also list the action handlers from the code (`Button` actions, `.onSubmit`, `NavigationLink` destinations), because the dump sees controls, not what they call.

## 8. Agent mistakes

| Mistake | Do instead |
| --- | --- |
| Icon-only button with no label. SwiftUI gives SF Symbols a glyph label, such as "Gear Shape", so the audit passes (seen in the test run) | Add `.accessibilityLabel("Settings")` that names the action |
| Trusting `content_size` because it exited 0. `simctl ui <d> content_size bogus` prints "Invalid argument" and still exits 0 (verified) | Read the value back with `xcrun simctl ui "$D" content_size` |
| Screenshot before the UI loads | Wait for a known element in a UI test, or sleep and check the image |
| Passing tests keep no screenshots. `XCTAttachment` defaults to delete on success | Set `lifetime = .keepAlways` (the template does). Source: `XCTAttachment.h` in Xcode 27.2 |
| Claiming previews prove the UI. Previews compile, the app may not run | Launch on a simulator and screenshot |
| Treating Apple's default `Form` section header as safe. It failed "Contrast nearly passed" with no element in the test run | Fix the style, or ignore with a stated reason |
| Assuming the default tint passes. The default tint on `Save` and `Help` in a grouped `Form` failed the same audit at the default size, and passed at AX xxxl | Set a darker tint in the asset catalog with a high-contrast variant |
| Web habits: hamburger menu, top nav bar on iPhone, sticky web header on Mac | Tab bar on iOS. Sidebar, toolbar and menu bar on macOS [hig-tabbars], [hig-macos] |
| Glass on cards, rows and app backgrounds | Glass on controls and navigation only (A11) |
| Custom tinted backgrounds on bars | Remove them. Use the scroll edge effect (A12) |
| Hex colors and fixed point sizes in views | Asset catalog colors and text styles (A4, A10) |
| `isPad` checks for layout | Size classes (A15) |
| Touch-sized controls on macOS | 28 pt default targets and pointer density [hig-a11y], [hig-macos] |
| An iPhone layout stretched into a Mac window with commands only in the toolbar | Menu bar commands with shortcuts (A22) |
| Inventing an Apple spacing scale | Say Apple publishes none and record the project's own in `DESIGN.md` |

## Sources

All sources were checked on 2026-12-01.

- [llm-a11y-loop]: https://arxiv.org/abs/2503.15885
- [wwdc-audit]: https://developer.apple.com/videos/play/wwdc2023/10035/
- [apple-audit]: https://developer.apple.com/documentation/accessibility/performing-accessibility-audits-for-your-app

- [hig-a11y]: https://developer.apple.com/design/human-interface-guidelines/accessibility
- [hig-type]: https://developer.apple.com/design/human-interface-guidelines/typography
- [hig-color]: https://developer.apple.com/design/human-interface-guidelines/color
- [hig-dark]: https://developer.apple.com/design/human-interface-guidelines/dark-mode
- [hig-materials]: https://developer.apple.com/design/human-interface-guidelines/materials
- [hig-layout]: https://developer.apple.com/design/human-interface-guidelines/layout
- [hig-symbols]: https://developer.apple.com/design/human-interface-guidelines/sf-symbols
- [hig-haptics]: https://developer.apple.com/design/human-interface-guidelines/playing-haptics
- [hig-buttons]: https://developer.apple.com/design/human-interface-guidelines/buttons
- [hig-toolbars]: https://developer.apple.com/design/human-interface-guidelines/toolbars
- [hig-tabbars]: https://developer.apple.com/design/human-interface-guidelines/tab-bars
- [hig-sidebars]: https://developer.apple.com/design/human-interface-guidelines/sidebars
- [hig-appicons]: https://developer.apple.com/design/human-interface-guidelines/app-icons
- [hig-ipados]: https://developer.apple.com/design/human-interface-guidelines/designing-for-ipados
- [hig-macos]: https://developer.apple.com/design/human-interface-guidelines/designing-for-macos
- [apple-glass]: https://developer.apple.com/documentation/TechnologyOverviews/adopting-liquid-glass
- [apple-reducemotion]: https://developer.apple.com/documentation/swiftui/environmentvalues/accessibilityreducemotion
- [apple-reducetransparency]: https://developer.apple.com/documentation/swiftui/environmentvalues/accessibilityreducetransparency
- [apple-dynamictype]: https://developer.apple.com/documentation/swiftui/environmentvalues/dynamictypesize
- [xcode-mcp]: https://developer.apple.com/documentation/xcode/giving-external-agents-access-to-xcode
- [xcode-tools]: https://charleswiltgen.github.io/Axiom/reference/xcode-mcp-ref
- XCUITest audit API: `XCUIApplication.h`, `XCUIAccessibilityAuditTypes.h` in `XCUIAutomation.framework`, Xcode 27.2. Docs: https://developer.apple.com/documentation/xcuiautomation/xcuiaccessibilityaudittype
