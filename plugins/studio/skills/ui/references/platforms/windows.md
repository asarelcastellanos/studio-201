# Windows pack

Facts for Windows 11 apps built with WinUI 3, WPF or WinForms. Rule IDs use the `N` prefix. Source labels in brackets resolve to the links at the end. Every command below comes from a vendor page or repo read on 2026-12-01. None of them ran on the author's Mac, which has no Windows.

## 1. Detect

| Marker | Means |
| --- | --- |
| `*.csproj` with `Microsoft.WindowsAppSDK` and `<UseWinUI>true</UseWinUI>` | WinUI 3 |
| `*.csproj` with `<UseWPF>true</UseWPF>`, `App.xaml` with `xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation"` | WPF |
| `*.csproj` with `<UseWindowsForms>true</UseWindowsForms>`, `*.Designer.cs` | WinForms |
| `Package.appxmanifest` | Packaged (MSIX) app |

The detection markers are common convention. **Unverified** against one vendor page. Fluent rules in section 3 target WinUI 3. For WPF and WinForms apply the Floor rows and the text scaling and contrast theme rows. Flag the rest as advisory, since Microsoft's `winui-design` skill does not cover them [winui-design].

## 2. Load

All optional. Use one when present, never require it.

| Tool | Adds | Install or call | Source |
| --- | --- | --- | --- |
| Windows App Development CLI (`winapp`) | `winapp ui` inspects and drives any Windows app through UI Automation, and takes screenshots | `winget install Microsoft.winappcli --source winget` | [winui-plugin] |
| WinUI agent plugin (`winui`) | Seven skills. `winui-design` writes XAML with WinUI controls and Fluent, finds samples with `winapp find-ui` and checks APIs with `winapp find-api`. `winui-ui-testing` writes `winapp ui` tests | Claude Code: `claude plugin marketplace add microsoft/WinAppCli`, then `claude plugin install winui@winappcli`. Codex: `codex plugin marketplace add microsoft/WinAppCli`, then `codex plugin add winui@winappcli` | [winui-plugin] |
| `winappcli` plugin | Skills for `winapp`, UI automation among them | `claude plugin install winappcli@winappcli`, or `codex plugin add winappcli@winappcli` | [winui-plugin] |
| AxeWindowsCLI | Automated UI Automation rule scan | MSI from the axe-windows releases. Silent install `msiexec.exe /i AxeWindowsCLI-X.Y.Z.msi /quiet`. Needs .NET Core 3.0 or later | [axe-cli], commit `8d461c3` |
| Accessibility Insights for Windows | FastPass, Live Inspect, contrast checker. GUI only, no command line mode on its overview page | Download from accessibilityinsights.io | [ai-win] |

## 3. Platform rules

| ID | Tier | Rule | How to check | Source |
| --- | --- | --- | --- | --- |
| N1 | Floor | Visible text contrast is at least 4.5:1. Logos, decorative text and text in inactive UI are exempt | Contrast script on light and dark screenshots | [win-a11ytext] |
| N2 | Floor | Every element has an accessible name. Set `AutomationProperties.Name` where the control does not derive one. Custom controls implement an `AutomationPeer` | AxeWindowsCLI. `winapp ui inspect` lines with no quoted name | [win-a11y] |
| N3 | Floor | No hard-coded colors. Theme brushes use `{ThemeResource}`, and theme dictionaries define a `HighContrast` entry mapped to `SystemColor*` resources | Grep XAML for `#` color literals and `{StaticResource}` on brushes | [win-contrast], [win-themeres] |
| N4 | Floor | The app works in all four contrast themes: Aquatic, Desert, Dusk, Night sky | Contrast theme screenshots (section 5) | [win-contrast] |
| N5 | Floor | `IsTextScaleFactorEnabled` stays true. Layout survives `TextScaleFactor` 2.25 | Grep `IsTextScaleFactorEnabled="False"`. Max text size screenshot | [win-a11ytext] |
| N6 | Floor | Touch targets are 7.5 mm, which is 40 x 40 px at 135 PPI and 1.0x scale | Read control sizes | [win-targeting] |
| N7 | Floor | Logical Tab order. Arrow keys move inside composite controls. Enter or Space activates. No keyboard trap | FastPass tab stops, or `winapp ui send-keys "tab"` plus `winapp ui get-focused` | [win-a11ytest], [winapp-ui] |
| N8 | Floor | Static text uses `TextBlock`, not a read-only `TextBox`, and stays out of the tab order | Grep `IsReadOnly="True"` on `TextBox` | [win-a11ytext] |
| N9 | Reflex | Sizes, margins and positions are multiples of 4 epx. Text is exempt | Grep `Margin=`, `Padding=`, `Width=`, `Height=` | [win-breakpoints] |
| N10 | Reflex | Spacing: 8 epx between buttons and control to header, 12 epx control to label and between content areas, 16 epx surface edge to text | Read layout values | [win-spacing] |
| N11 | Reflex | Text uses the type ramp styles. Semibold for titles, Regular otherwise. No Bold or Italic. Sentence case. Minimum 12 px Regular, 14 px Semibold | Grep `FontWeight="Bold"`, `FontStyle="Italic"`, raw `FontSize` | [win-type] |
| N12 | Reflex | Mica is the window backdrop, set once, visible in the title bar. Mica Alt when the title bar holds tabs | Grep `SystemBackdrop`, `MicaBackdrop` | [win-mica], [win-backdrops] |
| N13 | Reflex | Acrylic only on transient light-dismiss surfaces such as flyouts and context menus. Never the whole window, never side-by-side Acrylic panes, no accent-colored text on Acrylic | Grep `DesktopAcrylicBackdrop`, `AcrylicBrush` and read each use | [win-acrylic] |
| N14 | Reflex | Content sits on `LayerFillColorDefaultBrush` over Mica. Smoke dims the UI behind a modal dialog | Read page roots | [win-materials] |
| N15 | Reflex | Corner radius 8 px for windows, flyouts and dialogs, 4 px for in-page controls, through `OverlayCornerRadius` and `ControlCornerRadius` | Grep `CornerRadius=` literals | [win-geometry] |
| N16 | Reflex | Top-level navigation is `NavigationView`. Left pane for 5 to 10 categories, top pane for 5 or fewer. No bottom tab bar | Read the shell | [win-navview] |
| N17 | Reflex | Icons are Segoe Fluent Icons at 16, 20, 24, 32, 40, 48 or 64. Other sizes blur | Grep `FontIcon` `FontSize` and foreign icon packages | [win-iconfont] |
| N18 | Reflex | Flyouts and dialogs get a 2 px border in contrast themes. `SystemColorGrayTextColor` is for disabled UI only, never secondary text | Read `HighContrast` dictionaries | [win-contrast] |
| N19 | Finish | Motion uses Fluent curves: entrance `cubic-bezier(0, 0, 0, 1)` at 167, 250 or 333 ms, exit 167 ms, fades 83 ms linear. Prefer built-in transitions | Read animations | [win-motion] |
| N20 | Finish | Custom motion checks `UISettings.AnimationsEnabled` | Grep | [win-animations] |
| N21 | Finish | Light and dark follow the system setting. Accent color is sparse | Light and dark screenshots | [win-color] |

Breakpoints [win-breakpoints]: small up to 640 epx, medium 641 to 1007, large 1008 and up. `NavigationView` expands at 1008 and wider, goes icon-only at 641 to 1007 and shows a menu button at 640 or less [win-navview].

Materials fall back to a solid color when transparency is off, in Battery Saver, on low-end hardware, in an inactive window and in contrast themes [win-mica], [win-acrylic]. So never rely on Mica or Acrylic to separate content.

## 4. Tokens and components

| Kind | Where it lives | Read | Write |
| --- | --- | --- | --- |
| Color | Theme resources and `ResourceDictionary.ThemeDictionaries` in `App.xaml` or a merged dictionary | `{ThemeResource LayerFillColorDefaultBrush}` | Add keyed brushes in `Light`, `Default` (Dark) and `HighContrast` dictionaries [win-contrast]. The theme resources page says not to use `Default` [win-themeres]. The contrast themes page shows `Default` as the Dark fallback. Follow the contrast page |
| Type | Ramp styles such as `BodyTextBlockStyle`, `TitleTextBlockStyle` | `Style="{StaticResource TitleTextBlockStyle}"` | Base new styles on a ramp style with `BasedOn` |
| Shape | `ControlCornerRadius` (4), `OverlayCornerRadius` (8) | `{StaticResource ControlCornerRadius}` | Override the resource, not each control [win-geometry] |
| Contrast colors | `SystemColorWindowColor` with `SystemColorWindowTextColor`, `SystemColorButtonFaceColor` with `SystemColorButtonTextColor`, `SystemColorHighlightColor` with `SystemColorHighlightTextColor`, `SystemColorHotlightColor` for links, `SystemColorGrayTextColor` for disabled | Inside the `HighContrast` dictionary | Keep these pairs. Do not mix them [win-contrast] |
| Components | WinUI controls: `NavigationView`, `TabView`, `BreadcrumbBar`, `CommandBar`, `ContentDialog`, `InfoBar` | Grep XAML | Find samples with `winapp find-ui` when the plugin is present [winui-plugin] |

Windows 11 type ramp in epx, size over line height [win-type]:

| Style | Weight | Size |
| --- | --- | --- |
| `CaptionTextBlockStyle` | Regular | 12/16 |
| `BodyTextBlockStyle` | Regular | 14/20 |
| `BodyStrongTextBlockStyle` | Semibold | 14/20 |
| `BodyLargeTextBlockStyle` | Regular | 18/24 |
| `SubtitleTextBlockStyle` | Semibold | 20/28 |
| `TitleTextBlockStyle` | Semibold | 28/36 |
| `TitleLargeTextBlockStyle` | Semibold | 40/52 |
| `DisplayTextBlockStyle` | Semibold | 68/92 |

## 5. Render and screenshot

**Not run on the author's machine.** Commands are copied from [winapp-ui].

Build and launch the app first with its own build command. Then capture with `winapp ui`.

```bash
winapp ui list-windows -a myapp                # find the window handle
winapp ui screenshot -w 131906 -o before.png   # one window plus its dialogs
winapp ui screenshot -w 131906 --capture-screen -o menu.png   # popups in place
winapp ui screenshot txt-searchbox-e5f6 -a myapp -o field.png # crop to one element
```

The default capture uses Windows.Graphics.Capture and keeps rounded corners and transparency. Use `--capture-screen` to include open menus, flyouts and tooltips. It fails with `foreground_not_target` rather than capture the wrong window [winapp-ui].

To change window size, resize the window or set its size in code. No `winapp` flag for window size was found. **Unverified.**

System settings for the variants. No vendor command line sets these, so each needs a person or a settings change by hand:

| Variant | How | Source |
| --- | --- | --- |
| Theme | Light and dark through Settings, Personalization, Colors. Path is common practice, **unverified** | [win-color] |
| Text size | Settings, Accessibility, Text size ("Make text bigger"). The cited page still names the older Ease of Access path | [win-a11ytext] |
| Display scale | Settings, System, Display, Scale and layout | [win-a11ytext] |
| Contrast themes | Settings, Accessibility, Contrast themes. Left Alt + Left Shift + Print Screen toggles, Aquatic by default | [win-contrast] |
| Animations | Settings, Accessibility, Visual effects. Path is **unverified** | [win-animations] |

Required variants:

| Variant | Value |
| --- | --- |
| Widths | One small (under 640 epx), one medium (641 to 1007), one large (1008 and up) [win-breakpoints] |
| Theme | Light and dark |
| Text | Text size 100% and the maximum (`TextScaleFactor` 2.25) |
| Contrast | All four contrast themes |
| Motion | Animations off, for any screen with motion |

A redesign's before and after shots use the same window sizes, display scale, theme, text size and contrast theme.

## 6. Accessibility checks

**Not run on the author's machine.**

| Check | Command | Catches | Source |
| --- | --- | --- | --- |
| AxeWindowsCLI | `AxeWindowsCLI.exe --processName MyApp --outputDirectory .\a11y --verbosity verbose` | UI Automation rule failures. Writes an `.a11ytest` file per top-level window when errors exist | [axe-cli] |
| Transient UI | Add `--delayInSeconds 10`, then open the menu or dropdown before the scan starts. Valid range 0 to 60 | Menus, drop-downs and flyouts | [axe-cli] |
| Accessibility Insights FastPass | Run in the app's GUI. Automated checks plus a tab stops test | More than 60 requirements, keyboard traps, tab order | [ai-win] |
| Accessibility Insights Live Inspect | Hover or focus an element | Wrong or missing UI Automation properties | [ai-win] |

`--processName` requires that only one process of that name is running. Use `--processId` otherwise [axe-cli].

Reading a failure. The CLI prints a summary. With `--verbosity verbose` it prints each failure. Open the `.a11ytest` file in Accessibility Insights for Windows to see the element and rule [axe-cli]. Pass means zero errors and no `.a11ytest` file written. Microsoft says to fail builds on critical issues and track each exemption with an owner and expiry date [win-a11ytest].

Contrast. Accessibility Insights has a built-in contrast checker [ai-win]. Many web contrast tools cannot read a Windows app, so run a contrast script on screenshots instead [win-a11ytext].

Manual checks:

| Check | Type |
| --- | --- |
| Read every screenshot at max text size for clipped or overlapping text | Agent-manual |
| Read the four contrast theme screenshots. All text readable, all boundaries visible, no lost focus ring | Agent-manual |
| Tab through each window with `winapp ui send-keys "tab" -a myapp` and `winapp ui get-focused -a myapp`. Order matches reading order | Agent-manual |
| Compare `AutomationProperties.Name` values to what each control does | Agent-manual |
| Narrator (Windows + Ctrl + Enter). Tab, arrows and Caps Lock + arrows through the app. Each control reads name, state and type. Caps Lock + Shift + Enter lists controls | Human |
| Narrator developer mode (Ctrl + Caps Lock + F12) shows only intended elements | Human |
| Main flow with the mouse unplugged | Human |

Narrator steps come from [win-a11ytest].

## 7. Wiring check

**Not run on the author's machine.** Record before the redesign, record after, then diff. A missing item fails the run.

| Source | Command or code | Records | Source |
| --- | --- | --- | --- |
| UI Automation tree | `winapp ui inspect -a myapp --interactive > before.txt` | Every element you can invoke, click or set, as a flat list with selector, name and bounds | [winapp-ui] |
| Deeper tree | `winapp ui inspect -a myapp --depth 8 > before-tree.txt` | Hierarchy, state markers such as `[collapsed]`, `[disabled]`, `[offscreen]` | [winapp-ui] |
| One element | `winapp ui get-property <selector> -a myapp` | All UI Automation properties and pattern state | [winapp-ui] |
| Code list | Grep XAML for `Click=`, `Command=`, `x:Name=`, `AutomationProperties.AutomationId`, `NavigationViewItem`, and C# for `Frame.Navigate` | Handlers and pages the tree misses | Analysis |

Compare by selector. A unique `AutomationProperties.AutomationId` shows as the selector and survives layout changes. Without one, `winapp` generates a slug like `btn-close-d1a0` whose hash may change after UI edits [winapp-ui]. So add AutomationIds to interactive controls before recording, and compare slugs by name and control type.

## 8. Agent mistakes

| Mistake | Do instead | Source |
| --- | --- | --- |
| A web page in a window: custom header bar, hamburger, CSS-like cards | `NavigationView`, Mica, layer brushes | [win-navview], [win-mica] |
| iOS bottom tab bar | Left or top `NavigationView` pane | [win-navview] |
| Bold, italic or title case labels | Ramp styles, Semibold, sentence case | [win-type] |
| Acrylic on the whole window | Mica on the window, Acrylic on flyouts | [win-acrylic] |
| Hex brushes or `{StaticResource}` for theme colors | `{ThemeResource}` with a `HighContrast` dictionary | [win-contrast] |
| Text set in `ListView` item templates with an explicit `Foreground` | Let the item inherit, or omit the setter in `HighContrast` | [win-contrast] |
| 15 or 18 px padding | Multiples of 4 epx | [win-breakpoints] |
| Material Symbols or SF Symbols | Segoe Fluent Icons | [win-iconfont] |
| `IsTextScaleFactorEnabled="False"` set globally | Leave it true. Fix the layout | [win-a11ytext] |
| Treating Mica or Acrylic as the separator between regions | Layer brushes and borders, since materials fall back to solid | [win-mica] |
| Inventing `winapp` flags | Run `winapp ui <command> --help` first | [winapp-ui] |

## Sources

[ai-win]: https://accessibilityinsights.io/docs/windows/overview/
[axe-cli]: https://github.com/microsoft/axe-windows/blob/main/src/CLI/README.MD
[win-a11y]: https://learn.microsoft.com/en-us/windows/apps/design/accessibility/accessibility-overview
[win-a11ytest]: https://learn.microsoft.com/en-us/windows/apps/design/accessibility/accessibility-testing
[win-a11ytext]: https://learn.microsoft.com/en-us/windows/apps/design/accessibility/accessible-text-requirements
[win-acrylic]: https://learn.microsoft.com/en-us/windows/apps/design/style/acrylic
[win-animations]: https://learn.microsoft.com/en-us/uwp/api/windows.ui.viewmanagement.uisettings.animationsenabled
[win-backdrops]: https://learn.microsoft.com/en-us/windows/apps/develop/ui/system-backdrops
[win-breakpoints]: https://learn.microsoft.com/en-us/windows/apps/design/layout/screen-sizes-and-breakpoints-for-responsive-design
[win-color]: https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/color
[win-contrast]: https://learn.microsoft.com/en-us/windows/apps/design/accessibility/high-contrast-themes
[win-geometry]: https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/geometry
[win-iconfont]: https://learn.microsoft.com/en-us/windows/apps/design/style/segoe-fluent-icons-font
[win-materials]: https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/materials
[win-mica]: https://learn.microsoft.com/en-us/windows/apps/design/style/mica
[win-motion]: https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/motion
[win-navview]: https://learn.microsoft.com/en-us/windows/apps/develop/ui/controls/navigationview
[win-spacing]: https://learn.microsoft.com/en-us/windows/apps/design/basics/content-basics
[win-targeting]: https://learn.microsoft.com/en-us/windows/apps/develop/input/guidelines-for-targeting
[win-themeres]: https://learn.microsoft.com/en-us/windows/apps/develop/platform/xaml/xaml-theme-resources
[win-type]: https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/typography
[winapp-ui]: https://learn.microsoft.com/en-us/windows/apps/dev-tools/winapp-cli/ui-automation
[winui-design]: https://github.com/microsoft/win-dev-skills
[winui-plugin]: https://learn.microsoft.com/en-us/windows/apps/develop/ai-assisted/winui-agent-plugin
