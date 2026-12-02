# Assess: steps 1 to 5

Nothing in these steps changes the project. `studio.py overhaul guard check` proves it after each step.

## `notes.json`

You write `.studio/overhaul/notes.json`. The script reads it for the intent, journeys and UI rows and for the report. `studio.py overhaul notes` checks it, and `--final` also checks the parts the report needs.

```json
{
  "goal": [
    {"line": "Show LA riders how late their bus runs", "source": "README.md:3"},
    {"line": "Find early departures", "source": "issue #41"}
  ],
  "goal_confirmed": true,
  "intent_place": 1,
  "journeys": [
    {"id": "J1", "name": "Check how late my bus is", "core": true, "status": "works",
     "proof": "node --test test/j1.test.js"},
    {"id": "J3", "name": "See ghost trips", "core": false, "status": "missing", "note": "#40 open"}
  ],
  "drift": {
    "built_not_in_goal": ["Lighthouse CI on every page (+5,783 lines, PR #149)"],
    "in_goal_not_built": ["early departures (#41)"]
  },
  "ui_p0": 2,
  "arch": {
    "observations": [
      {"file": "src/feed.js", "evidence": "88 commits in 12 months, max complexity 41",
       "symptom": "god file"}
    ]
  },
  "directions": [
    {"name": "A Finish v1, slim", "targets": ["finish", "slim"], "keeps": "J1, J2, J3",
     "cuts": "Lighthouse CI", "size": 12, "reason": "J1 works, docs and GitHub are F"}
  ],
  "recommended": "A Finish v1, slim"
}
```

## Intent

- Read in this order: README, `docs/` (product, specs, ADRs, plans), milestones and their issues, release notes or tags, then `git log --format='%h %ad %s' --date=short` for direction changes.
- Write 3 to 8 goal lines. Each one cites a file and line, an issue, a PR, a milestone, a commit or a release. The script rejects a line whose file isn't in the repo.
- Name the 3 to 5 journeys the goal promises. Mark the ones the product can't exist without as `core`.
- `intent_place`: 0 when the goal is stated in one place, 1 when it is spread over several files, 2 when it lives only in issues or nowhere.
- Show the owner the goal lines with their sources and the journey list. Ask: "Is this what <project> set out to do?" Correct it with them. Only then set `goal_confirmed: true`.

## Monorepos

When the root has no `package.json`, `overhaul baseline` lists the app folders it found. Rerun it with `--dir <folder>` for the app the goal is about. Build, tests, types, dependencies and code bloat then measure that folder. Docs and GitHub always measure the whole repo.

## Journeys

- Each confirmed journey becomes a claim. Drive it in the fresh clone from `overhaul baseline` (path in `.studio/overhaul/baseline.json`), never in the project.
- Use the lowest rung that proves it: an existing test, a new throwaway test in the clone, `curl` against the clone's server, or the web QA harness at the saved widths.
- Status: `works`, `partial` (part of the journey works), `broken` (it existed and fails now), `missing` (never built) or `diverged` (built, but does something else than the goal says).
- Record the proof: the command and its result, or the evidence path.
- A broken or missing core journey grades Journeys F.

## Scorecard

`studio.py overhaul measure` fills every row it can. Each row reduces to one number. A and F are fixed anchors, and B, C and D split the distance between them into equal steps. Lower is better for every row.

| Area | Number | A | F | Measured by |
| --- | --- | --- | --- | --- |
| Intent | where the goal lives (0, 1, 2) | 0 | 2 | `notes.json` |
| Journeys | share not working, partial counts half | 0 | 0.5 | each journey as a claim |
| Build and run | worst failed step: install 3, build 2, run 1 | 0 | 2 | fresh clone |
| Tests | focused, skipped or todo tests. Red or no suite is F | 0 | 10 | test command, grep |
| CI | failed share of the last 20 runs. No workflow or no test step is F | 0 | 0.5 | `.github/workflows`, `gh run list` |
| Types and lint | ignore comments per 1,000 code lines. A failing check is F. No check is D at best | 0 | 5 | check and lint commands, grep |
| Dependencies | majors behind + 3 x high or critical vulnerabilities | 0 | 10 | `npm outdated`, `npm audit` |
| Security | secret patterns in history | 0 | 1 | `gitleaks`, or a grep marked partial |
| Code bloat | share of code lines in unused files (in the app folder for a monorepo) | 0 | 0.2 | `npx knip` |
| Docs bloat | Markdown lines per code line, not counting `product.md`, specs, ADRs, the tracker and the other capped docs | 0.03 | 0.25 | `git ls-files *.md`, `docscheck` |
| GitHub bloat | breaches of the bloat rules | 0 | 50 | `gh issue list`, `gh pr list` (read-only) |
| UI | P0 findings | 0 | 3 | `/ui audit` |
| Complexity risk | share of code lines in functions with cyclomatic complexity over 20 | 0 | 0.15 | `lizard` |
| Hotspot risk | share of the last 12 months' file changes landing in files with a function over 20 | 0 | 0.5 | `git log`, `lizard` |
| Cycles | share of code files in an import cycle (Python: module-level imports) | 0 | 0.1 | import graph, `grimp` |
| Duplication | share of code lines in clones | 0.03 | 0.2 | `jscpd` |

The last 4 rows show the code size beside the number. They measure app code only: no tests, `conftest.py`, examples, docs, migrations, generated or vendored code. Under 30 app files, the hotspot detail says "small package". Every tool is pinned. A row whose tool didn't run says "not measured" with the reason.

### Python

| Row | How it measures Python |
| --- | --- |
| Build and run | Install from the lockfile (uv, poetry, pdm, pipenv, else pip). Test with pytest, else `manage.py test`. No lockfile is a finding |
| Dependencies | Majors behind + 3 x high or critical vulnerabilities, + 3 when the lowest `requires-python` is past end of life. `uv pip list --outdated`, `uv audit` or `pip-audit`, OSV for severity |
| Types and lint | Also counts `pyright: ignore`, `ty: ignore`, `pylint: disable`, `nosec` and `ruff: noqa`. A blanket ignore with no rule code counts 3. Only the checker and linter the project configures run. `ruff` runs with `--no-fix` |
| Tests | Also counts `xfail` without `strict=True`, `unittest.skip`, `skipIf`, `skipUnless` and `pytest.mark.skip` with no reason |
| Code bloat | Lines in modules nobody imports, minus entry points, `INSTALLED_APPS`, string-loaded modules, `__init__`, management commands and a library's public API. Partial (heuristic) |

Python tools run with `uvx <tool>@<pin>` from `~/.cache/studio-overhaul/`. The script never touches shell profiles.

Why grades and not pass or fail:

- **Movement.** The rescore must show progress. F to C is progress that pass or fail hides.
- **Ranking.** Letters across rows put the worst areas first, which shapes the directions.
- **Anchors only.** Only A and F are defined. The middle letters come from the number, which avoids false precision.
- **Number first.** A letter never appears without its number and source.

## Architecture

Step 4b. `studio.py overhaul arch` runs in the baseline clone and saves `.studio/overhaul/arch.json`.

| Output | What it holds |
| --- | --- |
| Module map | 5 to 12 areas and about 40 edges at most. JS and TS by top folder, Python by package, Django apps as areas |
| Hotspots | Top 10 files by commits in 12 months times their most complex function |
| Do not refactor | Files with a function over 20 and 2 or fewer commits in 12 months. Off limits |
| Change coupling | Pairs across top folders that change together in 30% or more of their commits, 5 shared at least |
| Cycles | Files in an import cycle. Python reports the module-level share and the share with function-level imports |

Read in this order: the module map, the hotspots, coupling, cycles, then ADRs and docs about structure. For Python also read `pyproject.toml`, duplicate config (`setup.cfg`, `tox.ini` or `.flake8` beside it), the lockfile, Import Linter contracts and the type checker config. Import Linter runs from the folder that holds the package (`src/` in a src layout).

Rules:

- Read each top 10 hotspot. Drop a false positive with its reason: a config or registry file, generated code, code under 3 months old (mark it "watch"), a mass reformat commit or bot commits.
- Write 3 to 7 observations under `arch.observations`. Each has `file`, `evidence` (a number, a commit or an import line) and `symptom`: shallow module, logic leaking across areas, god file, cycle between areas, logic in views or signals, or import-time side effects.
- "The structure is fine" is a valid result. Write it as `arch.structure_fine` with the reason.
- Run the deletion test on each. Would deleting or merging the module concentrate complexity, or only move it?
- Rate each candidate Strong, Worth exploring or Speculative. Design no interfaces or redesigns until the owner picks a direction.
- Note any ADR or doc the code contradicts.
- Make no dollar, time or "easier to maintain" claims. Name the measure that will drop.
- Do not grade Django fat models against a service layer.

Dynamic code. Never call code dead when dynamic loading may reach it. In Python that means entry points, `INSTALLED_APPS`, management commands, Celery tasks, pytest fixtures and modules named in strings or `importlib`. Run Vulture only at `--min-confidence 100`.

Sources: Tornhill, "Your Code as a Crime Scene" (hotspots, change coupling), Ousterhout, "A Philosophy of Software Design" (deep modules).

## Directions

Write 2 or 3, ranked best first, and name one as `recommended`.

| Target | When | Ends with |
| --- | --- | --- |
| `revive` | It doesn't build or run | A green baseline and a working deploy |
| `finish` | The goal was never reached | The original MVP or v1 released |
| `re-center` | It drifted from the goal | Drift cut or moved to Later, the goal's journeys working |
| `slim` | Bloat is the main problem | Docs, issues and code inside the bloat rules |
| `restructure` | Complexity, hotspots or cycles are among the worst rows and the baseline is green | The chosen targets fixed, a ratchet in CI and those rows dropping on rescore |
| `v2` | v1 works and the goal has grown | A new version planned like `/build v2` |

- Each direction gives its targets, what it keeps, what it cuts or defers, its rough size in issues and the reason.
- A red baseline puts `revive` in every direction.
- Base the ranking on the grades: the worst rows and the broken core journeys first.
- `restructure` takes at most 3 targets (a hotspot, a cycle or a coupled pair), and the owner picks them. Its order of work is in `changes.md`.

## Report

`studio.py overhaul report` refuses to run until `notes --final` passes. It writes `.studio/overhaul/report-<stamp>.md` and `.json`. Show the text in a code block. The decisions it leads to go in `docs/product.md` and the tracker, so the report adds no doc to the repo.
