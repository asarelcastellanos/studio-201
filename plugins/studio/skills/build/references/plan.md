# Plan and build loop

## Plan

1. List the features each journey needs. Size each one (small, medium, large) with the `/feature` rules.
2. Write every large feature's spec now, all at once, in `docs/specs/<feature>.md` (80 lines, format in `<skill>/../feature/references/spec.md`). Plan its slices: a prefactor slice first when needed, then vertical slices of about 100 changed lines.
3. Ticket 1 is always the walking skeleton.
4. Draft each issue body into `.studio/issues/<n>-<slug>.md` and add it:

   ```
   studio.py tickets add --title "<title>" --kind feature|bug|prefactor \
     --body .studio/issues/<file>.md [--parent N] [--blocked-by N ...] \
     [--issue-kind parent] --files <planned files>
   ```

   `tickets add` runs `ghcheck` on the body and refuses a bad one. Draft numbers are used until GitHub gives real ones.
5. Show the owner `studio.py tickets plan` and each large spec. Wait for one yes on the plan, then a yes on each large spec.

```
v0.1.0 plan                                    owner approves once

#   kind       parent  blocked by  files                     title
#1  feature    -       -           package.json, ci.yml, ... Walking skeleton
#2  feature    -       -           docs/specs/line-delay.md  Line delay table
#3  prefactor  #2      #1          src/feed.ts               Move feed parsing
#4  feature    #2      #3          src/delay.ts, ...         Delay data
#5  feature    #2      #4          src/pages/line.astro      Delay page
#6  bug        -       #1          src/feed.ts               Feed-down state

first parallel batch: #1
```

### Walking skeleton

The skeleton ticket's body says:

- Scaffold the chosen stack (the stack ADR) with one page that renders the product name.
- Add CI that runs check and test on every PR.
- Deploy it, with the deploy command saved in `.studio/config.json` under `commands.deploy`. Deploying needs the owner's yes, as in the release rules.
- Run `studio.py detect --run --write` and `studio.py widths <saved widths>`. Commit the config on the ticket branch, never on `main`.
- Proof: the page loads at the deployed URL, CI is green.

### GitHub

After the plan PR merges, create everything for the current version only:

```
gh api repos/{owner}/{repo}/milestones -f title=v0.1.0
gh issue create --milestone v0.1.0 --label feature --title "<title>" --body-file <file>
gh issue create --milestone v0.1.0 --label feature --parent <P> --blocked-by <B> ...
studio.py tickets renumber <draft> --to <issue>
```

Search open and closed issues first (`gh issue list --search "<words>" --state all`). A match gets a comment, not a new issue. `gh` 2.105.0 supports `--parent`, `--blocked-by`, `--label` and `--milestone` (from `gh issue create --help`).

## Loop

```
studio.py tickets ready                  what can start now
studio.py tickets start N                worktree .studio/worktrees/tN, branch, filled brief
studio.py tickets run N --tool claude    coder in the background (or codex, or brief)
studio.py tickets show                   the ticket table, coder states, notes
studio.py tickets wait N ...             block until those coders exit, print reports
studio.py tickets status N --status pr --pr <n> --verdict C1=VERIFIED
studio.py tickets merged N [--local]     after the owner's yes: close, rebase the rest
```

| Agent | `--tool` | How the coder runs |
| --- | --- | --- |
| Claude Code | `claude` | `claude -p` in the worktree, in the background. Report in `.studio/coders/tN-report.md` |
| Codex | `codex` | `codex exec` in the worktree with its own `workspace-write` sandbox. From inside Codex's sandbox the script prints the command instead. The owner approves the escalation for it or runs it in a terminal |
| Either | `brief` | Prints the brief path. Give it to a subagent your agent starts, and save its report to the printed path |

Parallel rules, which `tickets ready` applies:

- no open blocker,
- no planned file shared with a running ticket,
- at most 3 tickets building or in review at once,
- a ticket with no planned files never runs in parallel.

Per ticket, after its coder exits:

1. Read the coder's report: Changed, Checks, Questions, Notes. A question goes to the owner, or you answer it from the spec and rerun the coder with `tickets run N`.
2. In the worktree, run `studio.py review --root <worktree> --tool <you> --body <worktree>/.studio/pr/tN.md --round 1 --second <choice>`. `<choice>` is the owner's answer to "Second reviewer for this version: Gemini, Codex or none?", asked once before the first review. Pass it every time, since each worktree has its own state. Sort findings: fix, dismiss with a reason, or ask the owner. A fix goes back to the coder, or you make it in that worktree. 3 rounds still blocking: stop and ask the owner.
3. Run `studio.py qa --root <worktree> --id C<n> --claim "<claim>" --cmd "<proof>" --overlay <proof files> --suite` for each claim. Add `--screen` for a screen claim. Only VERIFIED passes.
4. Push the branch and open the PR with `gh pr create` (the coder may have done this). `studio.py ghcheck --pr <n>`.
5. Record the verdicts with `tickets status`.
6. Ask the owner: "squash-merge #<pr> and delete its branch?" One at a time. After the yes: `gh pr merge <pr> --squash --delete-branch --subject "<title>" --body "<body>"`, `gh pr view <pr> --json state`, then `studio.py tickets merged N`. Without a remote: `tickets merged N --local`.
7. `tickets merged` rebases every other open branch whose coder has stopped and reruns the suite. A running coder's branch is marked "rebase pending". Run `studio.py tickets rebase` when it stops. A conflict or a red suite goes back to that coder.
8. Run compound for the merged PR, as in `/feature` step 10. Its rows in `docs/mistakes.md` ride on the next ticket, close or planning branch, never a direct commit to `main`.

The tracker's build line counts merged tickets live. `tracker show` prints it with the ticket table, so `/build` with no argument always shows where the version stands.
