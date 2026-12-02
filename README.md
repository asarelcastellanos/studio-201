# Studio 201

Studio 201 is a toolkit for building software with Claude Code and Codex. It gives both tools one set of working rules, and adds a side pane to Claude Code that shows your session, your usage and your running agents at a glance.

It is early and small. It will grow as new parts are built, and this page lists only what works today.

## What you get

| Part | What it does | Status |
| --- | --- | --- |
| [Global rules](#global-rules) | One rules file that Claude Code and Codex both follow, in every repo | Ready |
| [Studio pane](#studio-pane) | A Claude Code side pane with session info, Claude and Codex usage, and running agents | Ready |
| [Workflows](#workflows) | Slash commands for fixing bugs, adding features, building and reviving projects, UI and session reviews | Ready for web |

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

The pane is a Claude Code mod. It was built and tested on Claude Code 2.1.333. Codex is optional, and the Codex tab fills in once Codex has run on the same machine.

### What it shows

```
── Session ──────────────────────
 Context  ████████░░ 38% [Compact]
 Model    Opus 5.5
 Repo     studio-201
 Branch   main · 4 changed · ↑0
 Folder   ~/Documents/studio-201
 Mode     none

▾ Usage ── Claude 22% · Codex 6% ─
  [Claude]  Codex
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

## License

[MIT License](LICENSE)
