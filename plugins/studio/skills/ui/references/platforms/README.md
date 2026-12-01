# Platform packs

`/ui` loads one pack per run, picked by `scripts/detect.py`. Each pack holds the facts for one platform. The flow, the taste rules (`../rules.md`) and the cross-platform accessibility floor (`../accessibility.md`) live outside the packs.

| Pack | Platforms | Automated checks run on the author's Mac |
| --- | --- | --- |
| [web.md](web.md) | Web apps and sites | Yes |
| [apple.md](apple.md) | iOS, iPadOS, macOS (SwiftUI, UIKit, AppKit) | Yes |
| [android.md](android.md) | Android (Compose, Views) | No, from vendor docs |
| [windows.md](windows.md) | Windows (WinUI 3, WPF, WinForms) | No, from vendor docs |
| [games.md](games.md) | Unity, Unreal, Godot | No, from vendor docs |

## Pack format

Every pack has these sections, in this order. Keep a pack under 300 lines. Write for an agent that reads it once at the start of a run.

1. **Detect.** Files and markers that select this pack, and how to tell sub-platforms apart (iOS vs macOS, Unity vs Godot).
2. **Load.** Outside skills or tools to use when present, with the install or call command and source URL. Say what each adds. Never require one.
3. **Platform rules.** A table with columns `ID | Tier | Rule | How to check | Source`. Tier is Floor (blocks), Reflex (waivable with stated evidence) or Finish (reported). IDs use the pack prefix: `W` web, `A` Apple, `D` Android, `N` Windows, `G` games. Every number has a source label that links to a real page in the pack's Sources list. Mark anything unverified.
4. **Tokens and components.** Where the platform keeps colors, type, spacing and components, and how to read and write them in code.
5. **Render and screenshot.** Exact commands to run the UI and capture screenshots. List the required variants: sizes, light and dark, largest text size, reduced motion, high contrast. Say which variants the before and after shots of a redesign must share.
6. **Accessibility checks.** Exact commands or test code for the automated checks, what each catches, and how to read a failure. Then the manual checks, each marked Agent-manual (the agent can do it, such as reading a screenshot at the largest text size) or Human (needs a person with a screen reader).
7. **Wiring check.** How to record links, fields, actions and headings before a redesign and compare after.
8. **Agent mistakes.** The mistakes agents make on this platform, each with what to do instead.
