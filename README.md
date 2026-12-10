# Studio 201

Studio 201 is a toolkit for building software with Claude Code and Codex. It gives both tools one set of working rules, and adds a side pane to Claude Code that shows your session, your usage and your running agents at a glance. Gemini or Codex can review each PR as a second model.

It is early and small. It will grow as new parts are built, and this page lists only what works today.

## What you get

| Part | What it does | Status |
| --- | --- | --- |
| [Global rules](#global-rules) | One rules file that Claude Code and Codex both follow, in every repo | Ready |
| [Studio pane](#studio-pane) | A Claude Code side pane with session info, Claude, Codex and Gemini usage, and running agents | Ready |
| [Workflows](#workflows) | Slash commands for fixing bugs, adding features, building and reviving projects, UI and session reviews | Ready for web |
| [Second reviewer](#second-reviewer) | Gemini or Codex reviews each PR beside the two main reviewers | Ready |

## Global rules

`global/AGENTS.md` is a single file of rules. Claude Code and Codex both read it, so they behave the same way.

| Section | What it sets |
| --- | --- |
| Scope and modes | Plain assistant by default. A mode adds rules for one kind of work, and a project's own rules win inside that project |
| Writing | Plain, direct text in replies, docs, commits and PRs. No filler, no em dashes, tables and lists before paragraphs |
| Ask first | Actions that need your yes: deleting data, messaging people, pushing to main, publishing, spending money and changing system settings |
| Commits | Short imperative subjects, one change per commit, no secrets, no skipped hooks |
| Evidence | Nothing is called done without proof, such as command output, a test result or a screenshot |
| Subagents | How a session briefs a subagent, and the report a subagent returns |

### Install the rules

Claude Code reads `~/.claude/CLAUDE.md`. Add this line to it:

```
@/path/to/studio-201/global/AGENTS.md
```

Codex reads `~/.codex/AGENTS.md`. Link it to the same file:

```
ln -s /path/to/studio-201/global/AGENTS.md ~/.codex/AGENTS.md
```

## Studio pane

The pane sits beside the chat in Claude Code. It opens on its own in a terminal at least 144 columns wide. Type `/studio-pane` to open it at any width, and again to close it.

### Install the pane

```
/plugin marketplace add asarelcastellanos/studio-201
/plugin install studio-pane@studio-201
```

The pane is a Claude Code mod. It was built and tested on Claude Code 2.1.333. Codex is optional, and the Codex tab fills in once Codex has run on the same machine. Gemini is optional too. The Gemini tab reads `agy usage --json` every 5 minutes and shows the Gemini 5-hour and weekly limits. `agy` reports 0 tokens for that call. Without `agy` the tab says "agy not found". If a read fails, it keeps the last numbers and says "agy usage failed" with their age.

### What it shows

```
── Session ──────────────────────
 Context  ████████░░ 38% [Compact]
 Model    Opus 5.5
 Repo     studio-201
 Branch   main · 4 changed · ↑0
 Folder   ~/Documents/studio-201
 Mode     none

▾ Usage ── Cl 22% Cx 6% Ge 33% ───
  [Claude]  Codex   Gemini
 Model Opus 5.5
 5h  ██░░░░░░  22%  resets 2h 10m
 7d  ███░░░░░  31%  resets 3d 4h
 Cost (API price), 5h $4.12

▾ Agents ── 2 running · $0.47 ────
● Reviewer                  1m 12s
  Claude · Sonnet 5.5 · $0.41
  Checking repro in cart.test.ts
● QA                           38s
  Claude · Haiku 5.5 · $0.06
  └ ● Explore                  12s
      Claude · Haiku 5.5 · $0.01
```

## Workflows

Slash commands for kinds of work. They ship in the `studio` plugin and run in Claude Code (`/fix`) and Codex (`$fix`).

| Command | What it does |
| --- | --- |
| /fix | Fixes a bug. A repro fails first, then passes |
| /feature | Adds a capability to an existing project |
| /build | Takes a new project from an idea to the MVP |
| /overhaul | Grades a project's health, bloat and architecture, then runs a plan to improve it |
| /ui | Creates, redesigns or audits UI |
| /retro | Reviews a session where the agent struggled |
| /studio | Suggests which command fits a request |

Install, examples and test status for each command are in [docs/workflows.md](docs/workflows.md).

### Second reviewer

`/fix`, `/feature` and `/build` review each PR with two reviewers from the tool running the flow, Claude or Codex. One checks the change against its claims, and one checks code health. Before the first review, the flow asks which second model also checks code health.

| Answer | What runs | Needs |
| --- | --- | --- |
| Gemini | Gemini 4 Neon High through the Antigravity CLI, read-only in plan mode | `agy` on PATH, signed in to Google. Tested with Google AI Pro |
| Codex | Codex in its read-only sandbox | `codex` on PATH, signed in |
| none | The two main reviewers only | nothing |

- The answer is saved in `.studio/state.json`, so later rounds reuse it.
- If the second reviewer fails, times out or runs out of quota, the review prints one skip line and the two main reviews still count.
- A Gemini review of a 300-line PR took about 2.5 minutes and used 1 to 2% of the Gemini 5-hour limit.
- When Codex runs the flow, choosing Codex runs Claude as the second reviewer.
- Install `agy` with `curl -fsSL https://antigravity.google/cli/install.sh | bash`, then run `agy` once to sign in. The script runs `agy install`, which edits your shell profile.

## License

[MIT License](LICENSE)
