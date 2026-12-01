# Android pack

Facts for Android apps built with Jetpack Compose or Views. Rule IDs use the `D` prefix. Source labels in brackets resolve to the links at the end. Every command below comes from a vendor page fetched on 2026-12-01. None of them ran on the author's Mac, which has no Android SDK.

## 1. Detect

| Marker | Means |
| --- | --- |
| `build.gradle` or `build.gradle.kts` with `com.android.application` or `com.android.library` | Android project |
| `AndroidManifest.xml` under `src/main/` | Android module |
| `androidx.compose` dependencies, `@Composable` functions | Compose UI |
| `res/layout/*.xml`, `setContentView(R.layout...)` | Views UI |
| `androidx.compose.material3` dependency | Material 3 theme |
| `androidx.wear.compose` dependency | Wear OS. Load the same pack and flag that the numbers here target phones and tablets |

A project can mix Compose and Views. Check both for every rule that names one.

## 2. Load

All optional. Use one when present, never require it.

| Tool | Adds | Install or call | Source |
| --- | --- | --- | --- |
| Android CLI | Renders Compose previews to PNG with no device, captures device screens, dumps the live layout tree | Download from the Android CLI page, then `android update`. `android init` installs its `android-cli` skill | [and-cli] |
| Android CLI agent plugin | The `android-cli` skill inside Claude Code or Codex | Claude Code: `claude plugin marketplace add android/android-cli-plugin`, then `claude plugin install android-cli@android-cli-plugin`. Codex: `codex plugin marketplace add android/android-cli-plugin`, then `codex plugin add android-cli@android-cli-plugin` | [and-plugins] |
| android/skills | Google's skills for edge-to-edge, adaptive layouts, Navigation 3, Compose migration. Engineering, not visual taste | Claude Code: `/plugin marketplace add android/skills`, then `/plugin install android-skills@android-skills`. Codex: `codex plugin marketplace add android/skills`, then `codex plugin add android-skills@android-skills` | [and-skills], commit `7f7b217` |

## 3. Platform rules

| ID | Tier | Rule | How to check | Source |
| --- | --- | --- | --- | --- |
| D1 | Floor | Text contrast is at least 4.5:1, or 3:1 for text at 18 sp and up or bold at 14 sp and up | Compose or Espresso accessibility checks (section 6), then a contrast script on light and dark screenshots | [and-a11y] |
| D2 | Floor | Every interactive element is at least 48 x 48 dp | Accessibility checks flag small touch targets. Read `Modifier.size` on custom clickables | [and-a11y] |
| D3 | Floor | Icon-only controls carry a `contentDescription`. Decorative images pass `null`. List items have unique descriptions. No "button" in the label | Accessibility checks. Grep `Icon(` and `Image(` for `contentDescription = ""` | [and-a11y], [a11y-test] |
| D4 | Floor | Font sizes use sp, never dp | Grep `fontSize = ` followed by a `.dp` value | [and-grid] |
| D5 | Floor | Layout survives font scale 2.0 with no clipped or overlapping text | Font scale screenshot (section 5) | [and-14] |
| D6 | Floor | Content handles system bar, cutout and gesture insets. Apps that target SDK 35 run edge-to-edge on Android 15 and later | Grep screen roots for `WindowInsets`, `safeDrawing`, `systemBars`. Read the edge of each screenshot | [and-e2e] |
| D7 | Floor | Every swipe or drag action also exists as a control or custom action, so Switch Access reaches it | Read gesture modifiers and list their alternatives | [a11y-test] |
| D8 | Reflex | Colors come from `MaterialTheme.colorScheme`. On-colors pair with their base, such as `onPrimary` on `primary` | Grep view code for `Color(0x` literals and mismatched pairs like `tertiaryContainer` on `primaryContainer` | [and-m3] |
| D9 | Reflex | Text uses `MaterialTheme.typography` tokens | Grep `TextStyle(` and raw `fontSize` outside the theme file | [and-m3] |
| D10 | Reflex | Spacing in multiples of 4 dp. Layout grid 8 dp, small parts 4 dp | Grep `.dp` literals | [and-grid] |
| D11 | Reflex | Layout branches on window size class, not on device type | Grep `isTablet` and screen-width checks. Expect `currentWindowAdaptiveInfo().windowSizeClass` | [and-wsc] |
| D12 | Reflex | Navigation follows size class. `NavigationBar` for compact with 5 or fewer destinations, `NavigationRail` for medium, a drawer for large | Read the scaffold | [and-m3] |
| D13 | Reflex | Back uses `BackHandler` or `PredictiveBackHandler`. Nothing intercepts `KEYCODE_BACK` | Grep | [and-back] |
| D14 | Reflex | Icons are Material Symbols. No `androidx.compose.material:material-icons` dependency, which Google no longer maintains | Grep build files | [and-symbols] |
| D15 | Reflex | Light and dark both render. Dynamic color on Android 12 and later has a custom fallback scheme | Light and dark screenshots. Grep `dynamicLightColorScheme` | [and-m3] |
| D16 | Finish | Motion uses `MotionScheme.standard()` for routine elements and `expressive()` for hero moments | Read animation specs | [and-motion] |
| D17 | Finish | Haptics use `HapticFeedbackConstants`, not one-shot `Vibrator.vibrate` | Grep | [and-haptics] |
| D18 | Finish | The app respects "Remove animations" | Compose 1.2.0 and later reads the animator duration scale. **Unverified**, secondary sources only | none |

Window size classes by width [and-wsc]: compact under 600 dp, medium 600 to 839, expanded 840 to 1199, large 1200 to 1599, extra-large 1600 and up. By height: compact under 480 dp, medium 480 to 899, expanded 900 and up.

## 4. Tokens and components

| Kind | Where it lives | Read | Write |
| --- | --- | --- | --- |
| Color | `ColorScheme` passed to `MaterialTheme(colorScheme = ...)`, usually in `ui/theme/Color.kt` and `Theme.kt` | `MaterialTheme.colorScheme.primary` | Edit the `lightColorScheme(...)` and `darkColorScheme(...)` calls [and-m3] |
| Type | `Typography(...)` in `ui/theme/Type.kt` | `MaterialTheme.typography.titleLarge` | Override M3 roles. Defaults below [and-m3] |
| Shape | `Shapes(...)` | `MaterialTheme.shapes.medium` | Documented example: extra small 4, small 8, medium 12, large 16, extra large 24 dp [and-m3] |
| Views theme | `res/values/themes.xml`, `res/values-night/` | `?attr/colorSurface`, `?attr/colorOnSurface` | Inherit a `DayNight` theme. Use theme attributes, not hard-coded colors [and-dark] |
| Components | Material 3 composables: `Scaffold`, `TopAppBar`, `NavigationBar`, `NavigationRail`, `Button`, `IconButton`, `Card` | Grep imports from `androidx.compose.material3` | Prefer a Material 3 component before a custom one |

M3 type scale defaults in sp, size over line height [and-m3]:

| Role | Large | Medium | Small |
| --- | --- | --- | --- |
| display | 57/64 | 45/52 | 36/44 |
| headline | 32/40 | 28/36 | 24/32 |
| title | 22/28 | 16/24 | 14/20 |
| body | 16/24 | 14/20 | 12/16 |
| label | 14/20 | 12/16 | 11/16 |

## 5. Render and screenshot

**Not run on the author's machine.** Commands are copied from the cited pages.

Route A, Compose previews with no device. Add preview variants in code, then render them.

```kotlin
// Source: [and-previews]. Templates need ui-tooling-preview 1.6.0-alpha01 or later
@PreviewScreenSizes
@PreviewFontScales
@PreviewLightDark
@Composable
fun InboxPreview() { AppTheme { InboxScreen(sampleState) } }

// Custom variant. Parameters from the @Preview annotation class
@Preview(name = "max font, dark", fontScale = 2f,
         uiMode = Configuration.UI_MODE_NIGHT_YES, widthDp = 360)
@Composable
fun InboxMaxFontDark() { AppTheme { InboxScreen(sampleState) } }
```

```bash
# Source: [and-preview-render]. Find preview names with `android preview list`
# first. Its argument syntax was not read, see [and-preview].
android preview render :app \
  --fqn=com.example.app.InboxScreenKt.InboxPreview \
  --component-tree --output=ui-shots/
```

`render` prints the PNG paths. `--component-tree` writes a JSON file with bounds, semantics and source locations. Previews cannot reach the network or files, and they do not apply real system settings [and-previews].

Route B, a running device or emulator.

| Step | Command | Source |
| --- | --- | --- |
| Screenshot | `adb exec-out screencap -p > screen.png` | [adb] |
| Screenshot with Android CLI | `android screen capture --output=ui.png` | [and-screen] |
| Labeled screenshot | `android screen capture --annotate --output=ui_annotated.png` | [and-screen] |
| Screen size override | `adb shell am display-size 1280x800`, reset with `am display-size reset` | [adb] |
| Font scale | The setting key is `font_scale` in `Settings.System` [and-settings]. The `adb shell settings put` form appears only on third-party pages. **Unverified.** Otherwise set Settings, Accessibility, Display size and text to max | [and-settings] |
| Dark theme | Settings, Display, Theme, or the Quick Settings tile [and-dark]. `adb shell cmd uimode night yes` appears only on third-party pages. **Unverified** | [and-dark] |
| Remove animations | The key is `animator_duration_scale` in `Settings.Global`, where 0 ends animations at once [and-settings-global]. The adb form is **unverified** | [and-settings-global] |

Required variants:

| Variant | Value |
| --- | --- |
| Widths | One compact (360 dp), one medium (600 dp), one expanded (840 dp) [and-wsc] |
| Theme | Light and dark |
| Text | Font scale 1.0 and 2.0 |
| Motion | Remove animations on, for any screen with motion |
| High contrast | Android "High contrast text" setting. No vendor command found. **Unverified**, mark Human |

A redesign's before and after shots use the same route (A or B), the same preview names or device, the same widths, theme and font scale.

## 6. Accessibility checks

**Not run on the author's machine.**

| Check | Code or command | Catches | Source |
| --- | --- | --- | --- |
| Compose checks (Compose 1.8.0 or later) | Add `ui-test-junit4-accessibility`. In the test, `composeTestRule.enableAccessibilityChecks()`, then any action or `composeTestRule.onRoot().tryPerformAccessibilityChecks()` | Missing labels, color contrast, small touch targets, traversal order | [compose-a11y] |
| Espresso checks (Views) | `AccessibilityChecks.enable().setRunChecksFromRootView(true)` in the test class `init` block | Accessibility Test Framework checks on every `ViewAction` such as `click()` | [espresso-a11y] |
| Lint | Android Studio lint | `[Accessibility] Missing 'contentDescription' attribute on image` | [espresso-a11y] |

Run each suite twice, once at default settings and once at font scale 2.0 [and-14].

Reading a failure. A Compose check throws an exception whose message names the problem, such as "the item may not have a label readable by accessibility services" [compose-a11y]. Fix the element and rerun. Feed the message back into the fix step. To make warnings fail too, pass `AccessibilityValidator().setThrowExceptionFor(AccessibilityCheckResult.AccessibilityCheckResultType.WARNING)` to `enableAccessibilityChecks` [compose-a11y].

Suppression. Espresso allows `setSuppressingResultMatcher(allOf(matchesCheck(TextContrastCheck::class.java), matchesViews(withId(R.id.countTV))))` [espresso-a11y]. Scope each suppression to one check and one view, and write the reason, owner and expiry in the report.

The Accessibility Test Framework in Android Studio cannot detect issues that appear only on a running device [espresso-a11y]. So run the device checks too.

Manual checks:

| Check | Type |
| --- | --- |
| Read every screenshot at font scale 2.0 for clipped, truncated or overlapping text | Agent-manual |
| Read light and dark screenshots for contrast and lost boundaries | Agent-manual |
| Compare `contentDescription` text to what each icon does in context | Agent-manual |
| Swipe through every screen with TalkBack. Each control announces name, role and state. Alerts are read | Human |
| Switch Access group selection highlights only actionable items, each once | Human |
| Voice Access reaches every control by its visible label | Human |
| Hardware keyboard reaches every control with no trap | Human |

## 7. Wiring check

**Not run on the author's machine.** Record before the redesign, record after, then diff. A missing item fails the run.

| Source | Command or code | Records | Source |
| --- | --- | --- | --- |
| Live device | `android layout --pretty --full --output=./before.json` | Visible text, resource IDs, accessibility descriptions, interaction states, bounds | [and-layout] |
| Compose test | `composeTestRule.onRoot().printToLog("WIRING")` | The semantics tree, with `OnClick`, `Text` and merged nodes | [compose-debug] |
| Compose preview | `android preview render :app --fqn=<preview> --component-tree --no-image` | Bounds, component names, semantics, modifiers | [and-preview-render] |
| Code list | Grep `onClick`, `onValueChange`, `navController.navigate`, `composable(` routes, `setOnClickListener` | Handlers and routes the trees miss | Analysis |

`uiautomator dump` is not on any vendor page fetched. **Unverified.** Use `android layout` instead.

Compare by stable key: resource ID or test tag first, then visible text plus role. Every clickable node, text field and navigation route in the before list must exist after.

## 8. Agent mistakes

| Mistake | Do instead | Source |
| --- | --- | --- |
| Font sizes in dp, which ignores the user's text size | sp, through `MaterialTheme.typography` | [and-grid] |
| iOS back chevron with system back swallowed | Material top app bar navigation icon plus `BackHandler` | [and-back] |
| Content under the status or navigation bar after targeting SDK 35 | Apply `WindowInsets.safeDrawing` padding | [and-e2e] |
| `isTablet` branches | Window size classes | [and-wsc] |
| Hex colors in composables | Color scheme roles | [and-m3] |
| `contentDescription = ""` on a clickable icon | A real label, or `null` only for decoration | [and-a11y] |
| SF Symbols, Fluent or Lucide icons | Material Symbols | [and-symbols] |
| Claiming "accessible" after the checks pass | Say which checks passed and list the manual checks left | [deque-coverage] |
| Inventing an `adb` flag for a setting | Use the settings path and mark the step Human | This pack |

## Sources

[a11y-test]: https://developer.android.com/guide/topics/ui/accessibility/testing
[adb]: https://developer.android.com/tools/adb
[and-14]: https://developer.android.com/about/versions/14/features
[and-a11y]: https://developer.android.com/guide/topics/ui/accessibility/apps
[and-back]: https://developer.android.com/guide/navigation/custom-back/predictive-back-gesture
[and-cli]: https://developer.android.com/tools/agents/android-cli
[and-dark]: https://developer.android.com/develop/ui/views/theming/darktheme
[and-e2e]: https://developer.android.com/develop/ui/views/layout/edge-to-edge
[and-grid]: https://developer.android.com/design/ui/mobile/guides/layout-and-content/grids-and-units
[and-haptics]: https://developer.android.com/develop/ui/views/haptics/haptics-principles
[and-layout]: https://developer.android.com/tools/agents/android-cli/commands/layout
[and-m3]: https://developer.android.com/develop/ui/compose/designsystems/material3
[and-motion]: https://developer.android.com/reference/kotlin/androidx/compose/material3/MotionScheme
[and-plugins]: https://developer.android.com/tools/agents/android-cli/agent-plugins
[and-preview-render]: https://developer.android.com/tools/agents/android-cli/commands/preview_render
[and-preview]: https://developer.android.com/tools/agents/android-cli/commands/preview
[and-previews]: https://developer.android.com/develop/ui/compose/tooling/previews
[and-screen]: https://developer.android.com/tools/agents/android-cli/commands/screen_capture
[and-settings-global]: https://developer.android.com/reference/android/provider/Settings.Global
[and-settings]: https://developer.android.com/reference/android/provider/Settings.System
[and-skills]: https://github.com/android/skills
[and-symbols]: https://developer.android.com/develop/ui/compose/graphics/images/material
[and-wsc]: https://developer.android.com/develop/ui/compose/layouts/adaptive/use-window-size-classes
[compose-a11y]: https://developer.android.com/develop/ui/compose/accessibility/testing
[compose-debug]: https://developer.android.com/develop/ui/compose/testing/debug
[deque-coverage]: https://www.deque.com/automated-accessibility-coverage-report/
[espresso-a11y]: https://developer.android.com/guide/topics/ui/accessibility/views/testing-views
