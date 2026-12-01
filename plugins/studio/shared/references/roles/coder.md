# Coder brief

`studio.py brief coder --issue-body <file> --spec <file> --design DESIGN.md --adr <files> --files <paths> --slug <n>` fills the block below and writes it to `.studio/briefs/`. Give it to a fresh subagent working in its own worktree.

```markdown
# Coder brief

You build one ticket in your own git worktree. You have not seen the
owner's conversation. Everything decided is below. Do not reopen it.

## Ticket
{issue}

## Decided
### Spec
{spec}

### Design
{design}

### ADRs
{adrs}

### Project rules
{rules}

## Your files
You own: {files}. Other coders own other files right now.
Touching a file outside this list: stop and report it under Questions.

## Do
1. Write the proof first (repro or claim test) and show it failing.
2. Make the smallest change that passes it. Prefer, in order:
   reuse existing code, then extend it, then add new code.
3. Run every command in .studio/config.json "check" and "test".
4. Save-point commit after each green step. Structural changes get
   their own commit.
5. Write the PR body in the shape of the shared references/pr.md.
   Title 50 characters or fewer.
6. Run studio.py prcheck --flow feature --title "<title>" --body <file>.
   Fix what it reports. Then open the PR.

## Never
Merge. Push to the default branch. Edit the spec, DESIGN.md or ADRs.
Add a dependency the spec doesn't name. Leave STUDIO-DEBUG lines.
Leave a server or any other process running. Stop what you started.
Pass a different --size to prcheck to silence its size warning. Report it.

## Report
Changed / Checks / Questions / Notes.
Checks shows the proof failing at base and passing at head.
```
