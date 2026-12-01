# Games pack

Facts for game UI in Unity, Unreal Engine and Godot. Rule IDs use the `G` prefix. Source labels in brackets resolve to the links at the end. Every command below comes from a vendor page or repo read on 2026-12-01. None of them ran on the author's Mac, which has no game engine installed.

## 1. Detect

| Marker | Engine |
| --- | --- |
| `ProjectSettings/ProjectVersion.txt` and an `Assets/` folder | Unity |
| `*.uproject` at the root, `Config/DefaultEngine.ini` | Unreal Engine |
| `project.godot` at the root | Godot |

Then ask for or detect the targets: console, PC, Steam Deck, mobile, TV. The text size and safe zone numbers depend on them. Detection markers are common convention, **unverified** as complete.

Sub-systems to tell apart:

| Engine | UI system markers |
| --- | --- |
| Unity | `*.uxml` and `*.uss` files mean UI Toolkit. `Canvas` components in scenes or prefabs mean uGUI |
| Unreal | `WidgetBlueprint` assets mean UMG. `CommonUI` in the `.uproject` plugins list means Common UI |
| Godot | `Control` nodes in `*.tscn`, `Theme` resources in `*.tres` |

## 2. Load

All optional. Use one when present, never require it. Load only the one for the detected engine.

| Tool | Adds | Install or call | Source |
| --- | --- | --- | --- |
| Unity agent plugin | Unity's skills, `create-ui` among them, as one package. `create-ui` builds menus and HUDs in the UI system the project already uses and runs a Play mode demo | Claude Code: `claude plugin marketplace add Unity-Technologies/unity-agent-plugin`, then `claude plugin install unity@unity-agent-plugin`. Codex: `codex plugin marketplace add Unity-Technologies/unity-agent-plugin`, then `codex plugin add unity@unity-agent-plugin` | [unity-plugin], commit `70acf73` |
| Unity skills (other agents) | Same skills without the plugin | `npx skills add Unity-Technologies/skills` | [unity-skills], commit `3e285ba` |
| `ue-ui-umg-slate` (quodsoler) | UMG, Slate, Common UI and MVVM in C++, checked against UE 5.8 headers | `npx skills add quodsoler/unreal-engine-skills --skill ue-ui-umg-slate` | [ue-skills], commit `f3742d7` |
| Unreal MCP | Editor control over MCP, including Widget Blueprints and automation tests. Experimental | Follow the Unreal MCP page. No command copied here | [unreal-mcp] |
| `godot-ui` (EL4CTEO) | Godot 4.7 anchors, containers, stretch, safe areas, Themes, gamepad focus | Claude Code: `/plugin marketplace add EL4CTEO/godot-skills`, then `/plugin install godot-agent-skills@godot-agent-skills`. Other agents: clone the repo, then `./godot-skills/install/install.sh --agent codex`. Needs Godot 4.7 and Python 3.9 | [godot-skills], commit `ff0fe6f` |

## 3. Platform rules

Numbers come from Xbox Accessibility Guidelines (XAG) [xag-101], Game Accessibility Guidelines (GAG) [gag], Xbox Requirements [xbox-req] and Steamworks [steam-deck].

| ID | Tier | Rule | How to check | Source |
| --- | --- | --- | --- | --- |
| G1 | Floor | Default text body height, lowest descender to highest ascender, is at least 26 px on console at 1080p (52 px at 4K), 18 px on PC and VR at 1080p (36 px at 4K), 9 px on Steam Deck at 1280x800 | Measure on screenshots at each target resolution | [xag-101], [steam-deck] |
| G2 | Floor | Text inside button glyphs meets G1 and glyphs scale with text | Measure | [xag-101] |
| G3 | Floor | Text scales to 200% with no clipping, overlap or two-axis scrolling | 200% screenshots | [xag-101] |
| G4 | Floor | Standard text and needed visuals at least 4.5:1, large text 3:1, measured against the lowest-contrast part of the background behind it | Contrast script on screenshots over busy scenes | [xag-102] |
| G5 | Floor | If a high contrast mode exists, all UI in it is at least 7:1 | Contrast script | [xag-102] |
| G6 | Floor | No text or interactive element within 5% of any screen edge. On a 960 x 540 effective canvas, 27 px top and bottom, 48 px left and right | Safe zone overlay screenshots | [xbox-tv] |
| G7 | Floor | Every screen is reachable and operable by controller alone. The platform Back action leaves every menu | Controller walk-through. Read navigation code | [xbox-req], [common-ui] |
| G8 | Floor | Every menu opens with a focused element | Read menu open code for `grab_focus`, `Focus()` or `SetFocus` | [godot-nav] |
| G9 | Floor | The focused element is visually distinct on every screen | Screenshot each menu with focus on each element type | [xbox-tv] |
| G10 | Floor | Subtitles are on by default, or set before any audio plays. At most 40 characters per line and 2 lines. Speaker named on change. Color is not the only speaker cue | Read subtitle settings and the first-launch flow | [xag-104] |
| G11 | Floor | Subtitle background color is configurable, opacity 0 to 100%. Subtitles at largest size do not cover key UI | Settings screenshots at largest size | [xag-104] |
| G12 | Floor | No cue relies on color alone. Simulate protanopia, deuteranopia and tritanopia and confirm cues stay distinct | Color filter on screenshots | [xag-102], [gag] |
| G13 | Floor | Controls can be remapped | Read the input settings screen | [gag] |
| G14 | Floor | No flashing more than 3 times a second, no repetitive patterns | Flash analysis on captured video | [gag], [wcag-flash] |
| G15 | Reflex | Prompts change with the device in use, show every bound input, and re-read bindings each frame | Switch device mid-menu, then screenshot | [steam-input] |
| G16 | Reflex | Button names and glyphs match the platform. No PlayStation glyphs on Xbox, no English button names in localized Xbox builds (XR-022) | Read glyph tables per build | [xbox-req] |
| G17 | Reflex | Crossing a screen edge to edge takes 6 presses or fewer. No tooltips on TV. Nested actions go in a context menu | Count presses on the busiest screen | [xbox-tv] |
| G18 | Reflex | No static screen over 20 seconds. Loading shows progress (XR-001) | Time the loading screens | [xbox-req] |
| G19 | Reflex | Settings persist across restart (XR-003) | Change each setting, restart, check | [xbox-req] |
| G20 | Reflex | At least one sans serif font option. Line width 80 characters or fewer (40 for CJK), line spacing 1.5 or more. Sentence case, no centered or justified body text | Read font and text settings | [xag-101] |
| G21 | Reflex | Text is its own UI element, never baked into an image (logos excepted) | Grep image assets for text. Read UI trees | [xag-102] |
| G22 | Finish | On touch builds, targets are at least 48 x 48 dp on Android and well spaced | Read sizes | [gag-size], [android-target] (secondary) |

Certification rule. Only Xbox Requirements and Steam Deck Verified have public text. PlayStation TRC and Nintendo lotcheck are under NDA. Never state, invent or imply a PlayStation or Nintendo certification rule. Say "check the platform holder's documentation" instead [xbox-req], [steam-deck]. Since PS5, Cross confirms in every region, and Sony names the button "Cross". That fact comes from press, so it is **unverified** [ps5-cross].

XAG says it is not a compliance checklist [xag]. Treat it as the design bar.

## 4. Tokens and components

| Engine | Colors, type, spacing | Components | Scaling and safe area |
| --- | --- | --- | --- |
| Unity UI Toolkit | USS custom properties in `*.uss`, structure in `*.uxml`. Both are text. Using USS variables as tokens is **unverified** | `Button`, `ListView`, `ScrollView` in UXML | Panel Settings scale mode "Scale with Screen Size" with a reference resolution. Keep UI inside `Screen.safeArea` and flip y, since UI Toolkit's origin is top-left [unity-safe] |
| Unity uGUI | Prefab and scene YAML. Rich text needs TextMesh Pro | `Button`, `Selectable` | Canvas Scaler. Same safe area rule |
| Unreal UMG and Common UI | Common UI shared style assets. Widget Blueprints are binary `.uasset` files, so prefer C++ `UUserWidget` subclasses or editor Python for agent edits (**unverified** approach) | `CommonButtonBase`, activatable widgets. Set the viewport client to `CommonGameViewportClient` and add a `CommonUIInputData` asset with Click and Back actions | DPI Scale Rule in Project Settings, User Interface. Shortest Side is most common. Wrap HUD roots in a Safe Zone widget [ue-safe] |
| Godot | One `Theme` resource (`*.tres`) for colors, fonts and sizes. Treating it as the token file is **unverified** | `Button`, `Label`, containers in `*.tscn` | Stretch mode `canvas_items`, aspect `expand`. Desktop base 1920x1080. Theme scale 2.0 to 3.0 at 3840x2160 [godot-res] |

Pick the UI type per element before styling: diegetic, spatial, meta or non-diegetic [game-ui-types], [beyond-hud]. Diegetic text that carries needed information still meets G1 and G4. Give it a non-diegetic fallback.

## 5. Render and screenshot

**Not run on the author's machine.**

Unity. Capture inside a Play Mode test, then run the tests in batch mode [unity-cli], [unity-tests], [unity-shot].

```csharp
// In a Play Mode test, after the menu opens. Source: [unity-shot]
ScreenCapture.CaptureScreenshot("ui-shots/main-menu-1080p.png");
```

```bash
# Source: [unity-cli], [unity-tests]
Unity -batchmode -projectPath . -runTests -testPlatform PlayMode \
  -testResults /abs/path/results.xml -logFile -
```

- `Unity` stands for the Editor binary, whose path depends on the install.
- Never pass `-quit` with `-runTests`. The Editor quits before tests finish [unity-cli].
- `-nographics` skips the graphics device, so leave it off for screenshots [unity-cli].
- `CaptureScreenshot` saves the final presented frame, relative to the project folder [unity-shot]. Whether it captures in batch mode was not stated. **Unverified.**
- Parse the NUnit XML for counts. Unity defines no test exit codes [unity-tests].

Unreal. Place a Functional UIScreenshot Test actor in a test map. Run it as an automation test with a real renderer [ue-shot], [ue-tests], [ue-args].

```bash
# Flags from [ue-tests] and [ue-args]. The UnrealEditor-Cmd binary name
# comes from forum logs only, so it is unverified.
UnrealEditor-Cmd MyGame.uproject \
  -ExecCmds="Automation RunTest Group:UIScreens;Quit" \
  -unattended -nosplash -RenderOffscreen -ReportExportPath=/abs/path/report
```

- Captures land in `Saved/Automation/Comparisons`. The first run has no ground truth and only warns. Treat that as not proven [ue-shot].
- `-nullrhi` renders nothing. Use `-RenderOffscreen` for visual steps [ue-args].
- Window size is `-windowed -ResX=1920 -ResY=1080` [ue-args].
- Safe zone overlay. Add `r.DebugSafeZone.Mode 1` (title safe) or `2` (action safe) under `[SystemSettings]` in `DefaultEngine.ini`. `r.DebugSafeZone.TitleRatio` defaults to 0.9. Safe zones show only in fullscreen or windowed fullscreen [ue-safe-debug].

Godot. Capture in a windowed run, never with `--headless`, which renders nothing [godot-cli].

```bash
# Source: [godot-cli]. A .png name writes numbered frames
godot --path . --resolution 1920x1080 --write-movie shots/menu.png --quit-after 5
```

```gdscript
# In-game capture. Sources: [godot-viewport], [godot-image]
await RenderingServer.frame_post_draw
get_viewport().get_texture().get_image().save_png("user://menu.png")
```

`godot` stands for the Godot binary. Grep the log for `SCRIPT ERROR` and `ERROR:`, since Godot can exit 0 after script errors [godot-exit0].

Required variants:

| Variant | Value |
| --- | --- |
| Resolutions | Each target: 1920x1080, 3840x2160 for console, 1280x800 for Steam Deck, 1280x720 for mobile landscape [godot-res], [steam-deck] |
| Aspect ratios | 16:9 plus each target's other ratios, such as 16:10 on Steam Deck |
| Text | 100% and 200% text scale |
| Subtitles | Largest size, with dialog playing |
| Color | Each colorblind mode the game offers, and a simulated filter with modes off |
| Contrast | High contrast mode if offered |
| Safe zone | Overlay on, at 1920x1080 |
| Language | Default and the longest shipped language |

A redesign's before and after shots use the same resolution, aspect ratio, text scale, language, scene state and safe zone setting. Freeze dynamic elements first [ue-shot].

## 6. Accessibility checks

**Not run on the author's machine.** No engine-independent automated checker is known **(unverified)**.

| Check | How | Catches | Source |
| --- | --- | --- | --- |
| Text height | Measure the tallest and shortest glyphs per string on each screenshot. Compare to G1 | Text too small for the target | [xag-101] |
| Contrast | Script over HUD and subtitle colors, against the lowest-contrast background area | G4, G5 | [xag-102] |
| Colorblind | Protanopia, deuteranopia and tritanopia filters on screenshots | G12 | [xag-102] |
| Flashing | Run captured video through a flash analyzer. W3C names PEAT and the Harding FPA | G14 | [wcag-flash] |
| Safe zone | Check every text and control box against the 5% margin | G6 | [xbox-tv] |
| Engine tests | Unity UI Test Framework, Unreal screenshot tests, Godot GdUnit4 or GUT, at each resolution | Regressions | [unity-ui-tests], [ue-shot], [gdunit4], [gut] |

Reading a failure. Each script reports the element, the measured value and the threshold. Feed that line into the fix step and rerun. Unity's Accessibility module for screen readers is known only from a search summary. **Unverified** [unity-a11y].

Manual checks:

| Check | Type |
| --- | --- |
| Read each screenshot at 200% text for clipped or overlapping strings | Agent-manual |
| Read focus states on every menu screenshot | Agent-manual |
| Count presses across the busiest screen | Agent-manual |
| Play the first 10 minutes with sound off, then with a remapped controller, then with the largest subtitles | Human |
| Switch between controller types and keyboard mid-menu. Prompts follow | Human |
| Check glyphs and button names on each platform build | Human |
| Text and voice chat usable by a deaf player and a blind player (US CVAA, **unverified**) | Human |

## 7. Wiring check

**Not run on the author's machine.** Record before the redesign, record after, then diff. A missing item fails the run. All of this is a code list. No engine tree dump was verified.

| Engine | Menu actions | Input bindings |
| --- | --- | --- |
| Unity | Grep `clicked +=`, `RegisterCallback<ClickEvent>`, `onClick.AddListener` and `NavigationSubmitEvent` handlers. List UXML element names | Action maps in `*.inputactions` files. Their JSON format is **unverified** |
| Unreal | Grep C++ for `OnClicked.AddDynamic`, `BindAction`, Common UI action handlers. Widget Blueprint graphs are binary, so list them through the Unreal MCP or by hand | Enhanced Input `InputAction` and mapping context assets, binary `.uasset`. **Unverified** route |
| Godot | Grep `*.gd` for `pressed.connect` and `[connection` lines in `*.tscn` | `[input]` section of `project.godot`. Confirm no gameplay action reuses `ui_*` [godot-nav] |

Record per menu: each button and its handler, the Back action, the initially focused element and each focus neighbor. Record per input action: its name and every bound key, button and stick. After the change, every pair must still exist.

## 8. Agent mistakes

| Mistake | Do instead | Source |
| --- | --- | --- |
| Text sized on a monitor at arm's length | G1 numbers for the target | [xag-101] |
| Subtitles off at first launch, during the intro | On by default, or ask before audio | [xag-104] |
| HUD in the outer 5% | Safe Zone widget, `Screen.safeArea`, or anchors inside the margin | [xbox-tv] |
| Glyphs cached at start | Re-read binding origins each frame | [steam-input] |
| Menus that need a mouse | Full controller navigation, initial focus on open | [xbox-req], [godot-nav] |
| Red and green as the only team cue | Shape, icon or player-chosen color | [xag-102] |
| Text baked into images | Separate text elements | [xag-102] |
| Inventing PlayStation or Nintendo certification rules | Say the rules are under NDA | [xbox-req], [steam-deck] |
| Screenshots with `--headless` or `-nullrhi` | Windowed or `-RenderOffscreen` runs | [godot-cli], [ue-args] |
| A web-style settings page with hover tooltips | Focusable rows with inline descriptions | [xbox-tv] |

## Sources

[android-target]: https://support.google.com/accessibility/android/answer/7101858
[beyond-hud]: https://www2.slideshare.net/DICEStudio/beyond-the-hud-user-interfaces-for-increased-player-immersion-in-fps-games
[common-ui]: https://dev.epicgames.com/documentation/en-us/unreal-engine/common-ui-quickstart-guide-for-unreal-engine
[gag-size]: https://gameaccessibilityguidelines.com/ensure-interactive-elements-virtual-controls-are-large-and-well-spaced-particularly-on-small-or-touch-screens/
[gag]: https://gameaccessibilityguidelines.com/full-list/
[game-ui-types]: https://www.gamedeveloper.com/design/user-interface-design-in-video-games
[gdunit4]: https://godot-gdunit-labs.github.io/gdUnit4/latest/advanced_testing/cmd/
[godot-cli]: https://docs.godotengine.org/en/stable/tutorials/editor/command_line_tutorial.html
[godot-exit0]: https://forum.godotengine.org/t/things-that-exit-0-in-godot-4-headless-even-though-they-failed-measured-reproducible/145990
[godot-image]: https://docs.godotengine.org/en/stable/classes/class_image.html
[godot-nav]: https://docs.godotengine.org/en/stable/tutorials/ui/gui_navigation.html
[godot-res]: https://docs.godotengine.org/en/stable/tutorials/rendering/multiple_resolutions.html
[godot-skills]: https://github.com/EL4CTEO/godot-skills
[godot-viewport]: https://docs.godotengine.org/en/stable/tutorials/rendering/viewports.html
[gut]: https://gut.readthedocs.io/en/latest/Command-Line.html
[ps5-cross]: https://www.pushsquare.com/news/2020/10/sony_abandons_decades-old_japanese_controller_logic_for_ps5
[steam-deck]: https://partner.steamgames.com/doc/steamdeck/compat
[steam-input]: https://partner.steamgames.com/doc/features/steam_controller/getting_started_for_devs
[ue-args]: https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-command-line-arguments-reference
[ue-safe-debug]: https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-tv-safe-zone-debugging-in-unreal-engine
[ue-safe]: https://dev.epicgames.com/documentation/en-us/unreal-engine/umg-safe-zones-in-unreal-engine
[ue-shot]: https://dev.epicgames.com/documentation/en-us/unreal-engine/screenshot-comparison-tool-in-unreal-engine
[ue-skills]: https://github.com/quodsoler/unreal-engine-skills
[ue-tests]: https://dev.epicgames.com/documentation/en-us/unreal-engine/run-automation-tests-in-unreal-engine
[unity-a11y]: https://docs.unity3d.com/Manual/accessibility/module-intro.html
[unity-cli]: https://docs.unity.com/en-us/engine/current/manual/unity-editor/command-line-arguments/editor
[unity-plugin]: https://github.com/Unity-Technologies/unity-agent-plugin
[unity-safe]: https://docs.unity3d.com/6000.2/Documentation/ScriptReference/Screen-safeArea.html
[unity-shot]: https://docs.unity.com/en-us/engine/current/script-reference/unityengine/screencapture/capturescreenshot
[unity-skills]: https://github.com/Unity-Technologies/skills
[unity-tests]: https://docs.unity3d.com/Packages/com.unity.test-framework@1.4/manual/reference-command-line.html
[unity-ui-tests]: https://docs.unity3d.com/Packages/com.unity.ui.test-framework@6.5/manual/test-fixtures/test-ui-in-runtime.html
[unreal-mcp]: https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-mcp-in-unreal-editor
[wcag-flash]: https://www.w3.org/WAI/WCAG22/Understanding/three-flashes-or-below-threshold.html
[xag-101]: https://learn.microsoft.com/en-us/gaming/accessibility/xbox-accessibility-guidelines/101
[xag-102]: https://learn.microsoft.com/en-us/gaming/accessibility/xbox-accessibility-guidelines/102
[xag-104]: https://learn.microsoft.com/en-us/gaming/accessibility/xbox-accessibility-guidelines/104
[xag]: https://learn.microsoft.com/en-us/gaming/accessibility/guidelines
[xbox-req]: https://learn.microsoft.com/en-us/gaming/gdk/docs/store/policies/console/certification-requirements
[xbox-tv]: https://learn.microsoft.com/en-us/windows/apps/design/devices/designing-for-tv
