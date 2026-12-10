# Workflows

Each workflow is a command for one kind of work. They all ship in the `studio` plugin, and each one runs in both Claude Code and Codex. Claude Code calls them with `/`, as in `/fix`. Codex calls them with `$`, as in `$fix`.

Every command states its assumptions and waits for your yes before it acts on them. Every command needs Python 3.

| Command | What it does | Status |
| --- | --- | --- |
| [/fix](#fix) | Fixes a bug from an issue or a description. A repro fails first, then passes | Ready for web. GitHub steps untested |
| [/feature](#feature) | Adds a capability to an existing project, sized small, medium or large | Ready for web. GitHub steps untested |
| [/build](#build) | Starts a project from an idea and tracks it to the MVP | Ready for web. Release and GitHub steps untested |
| [/overhaul](#overhaul) | Grades a project's health, bloat and architecture, suggests directions, then runs the plan | Ready for web. GitHub writes untested |
| [/ui](#ui) | Creates, redesigns or audits UI, with platform rules and accessibility checks | Ready for web and Apple. Android, Windows and games are untested |
| [/retro](#retro) | Reviews a session where the agent struggled and proposes fixes | Ready |
| [/studio](#studio) | Suggests which command fits a request and waits for your yes | Ready |

## Install

In Claude Code:

```
/plugin marketplace add asarelcastellanos/studio-201
/plugin install studio@studio-201
```

In Codex:

```
codex plugin marketplace add asarelcastellanos/studio-201
codex plugin add studio@studio-201
```

## /fix

```
/fix #42                          a GitHub issue
/fix checkout fails on empty cart a description
```

```
repro fails --> cause --> fix --> repro passes --> review --> PR
                bisect,           full suite       2 reviewers,
                ranked guesses                     +1 optional
```

The PR shows the repro failing before the fix and passing after it. A fix that needs a redesign stops and tells you to run `/feature` with the repro as its first claim.

## /feature

```
/feature #57
/feature add order history to the account page
```

```
size --> grill --> spec, slices --> claims --> review --> QA --> PR
         medium    large only       red at base,
         and large                  green at head
```

Large work gets a spec in `docs/specs/` and one GitHub sub-issue per slice under a parent issue.

Review runs a spec reviewer and a standards reviewer from the tool running the flow. Before the first round, the flow asks whether Gemini or Codex adds a second standards review. See [Second reviewer](../README.md#second-reviewer).

## /build

```
/build            start a new project, or resume from the tracker
/build v1.1.0     plan and build the next version
```

```
grill --> wireframe --> design --> specs, ADRs --> tickets --> loop --> release
v1 is     black and     in session  short, no      milestone   coder
the MVP   white         or handoff  restated docs  sub-issues  subagents
```

The grill keeps v1 to the MVP and walks you through later versions. Stack picks favor low cost for a solo developer with a path to scale. Web is responsive by recommendation, but the grill asks. Coder subagents run tickets in parallel while the main session stays free to talk with you.

## /overhaul

```
/overhaul           assess, suggest directions, then run the plan
/overhaul rescore   measure again and compare with the last report
```

```
goal --> baseline --> scorecard --> architecture --> directions
what it   fresh clone   letter and   hotspots,        2 or 3,
set out   install,      number per   cycles, module   one
to do     build, test   row          map              recommended

--> you pick --> /build's grill, plan and loop
```

Steps up to the directions change nothing in the project. Each grade shows its number next to the letter. A and F are fixed anchors, and B to D are equal steps between them.

The architecture read names 3 to 7 problems with evidence, or says the structure is fine. A `restructure` direction fixes up to 3 hotspots or cycles you pick, behind a ratchet in CI that blocks new ones.

## /ui

```
/ui create a pricing page with three plans
/ui redesign the checkout page
/ui audit the settings screen        report only, changes nothing
```

```
assumptions --> context --> direction --> build --> check loop --> report
 (you confirm)  PRODUCT.md   (you approve)          up to 3 rounds  before and after
                DESIGN.md                                            shots, checks
```

| Platform | Checks it runs | Tested on |
| --- | --- | --- |
| Web | Screenshots at 3 widths in light and dark, 320 px reflow, 200% zoom, reduced motion, forced colors, axe-core, keyboard focus, target size, fake controls, slop heuristics, wiring kept | Claude Code and Codex |
| iOS, iPadOS | Simulator screenshots in light, dark and the largest text size, `performAccessibilityAudit`, wiring dump | Xcode 27.2 simulator |
| macOS | Same audit through XCUITest | Not run yet |
| Android, Windows, games | Commands from vendor docs | Not run yet |

Accessibility is always on, at WCAG 2.2 AA. The report never says "accessible". It lists the automated checks that passed and the screen reader checks left for a person.

Web checks need Node. The first run installs Playwright and axe-core into `~/.cache/studio-ui`.

## /retro

Type `/retro` at the end of a session that was harder than it should have been. It reads the session record, finds where the agent lost time or made mistakes, and proposes fixes, most severe first. Each fix cites the moment in the session that caused it. Nothing changes until you pick numbers.

```
/retro                 the current session
/retro previous        the session before this one
/retro <session-id>    any session from this folder
/retro codex           the newest Codex session from this folder
/retro claude          the newest Claude Code session from this folder
```

Either tool can review either tool's sessions.

| What went wrong | Proposed fix |
| --- | --- |
| A mistake a tool could have caught | A lint rule, type, test, hook or CI job |
| A judgment-call mistake | A rule in `CODING_STANDARDS.md` for the reviewer |
| Many calls to find one file | A pointer from a file the agent already reads |
| A large tool result with little use | A narrower command or script |
| You corrected the agent | Whichever fix stops it next time |

## /studio

In a git repo, the global rules have the agent suggest a command before it changes anything. `/studio <request>` asks for a suggestion anywhere.

```
Looks like /fix, probably small.
Repro: checkout with an empty cart. Run it?
```

A yes starts that command with your request as its input. Questions, explanations and tiny edits get no suggestion.
