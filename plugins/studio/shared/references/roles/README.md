# Roles

Each role is a brief that a fresh subagent gets. A brief is plain text, so it works in Claude Code, Codex and Gemini.

| Role | Writes code | Brief | Filled by |
| --- | --- | --- | --- |
| Coder | Yes, one ticket in its own worktree | `coder.md` | `studio.py brief coder` |
| Spec reviewer | No | `../review.md`, "Spec reviewer" | `studio.py review` |
| Standards reviewer | No | `../review.md`, "Standards reviewer" | `studio.py review` |
| Second reviewer | No | The standards brief, run by Gemini or Codex | `studio.py review --second gemini\|codex` |
| Helper | No | `helper.md` | `studio.py brief helper` |

- QA is a script, `studio.py qa`, not a role. A proof is a fixed command, so it needs no judgment.
- There is no deslop role. The reviewers flag leftover debug output and dead code.
- `/build` starts coders. A `/feature` or `/fix` run on its own codes in the main session and starts only reviewers and helpers.
