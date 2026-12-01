# Changes: steps 6 to 8

## Plan rules

- One ticket per change. Add each with `studio.py tickets add ... --pattern <pattern>`.
- Cuts come first. Every ticket that adds or changes behavior is blocked by every `cut` ticket.
- Pins come before changes. A `pin` ticket writes characterization tests that pin current behavior, and its own coder writes them. Give it `--covers <code files>`. Every other ticket that changes a code file is blocked by the pin that covers it. On a Slim or Re-center direction, pin the journeys the direction keeps.
- A red baseline puts a `fix` ticket first.
- `studio.py overhaul plancheck` enforces the patterns, cuts first and pins first.

## Patterns

| Pattern | Use for | Proof |
| --- | --- | --- |
| `pin` | Characterization tests on an area before it changes | The tests pass on the current code and fail when a fault is injected by hand. There is no base fail, since the code doesn't change |
| `cut` | Drift: delete the feature, its tests, docs and config in one PR, label `prefactor` | The removed routes or files fail at head and passed at base. The pinned journeys pass at both. The rescore shows lines dropped |
| `slim-docs` | Merge duplicates into the one right place, delete the rest | `docscheck` fails at base and passes at head, and `slimcheck` passes with the Fact table |
| `slim-github` | Close stale issues, relabel to 3 labels | `ghcheck` and the GitHub row in the rescore |
| `version-bump` | One minor version at a time, fix deprecations, repeat | Suite and journeys green after each step |
| `parallel-change` | A changed interface: expand, migrate in batches, contract. The contract ticket is blocked by every migrate batch | Same behavior before and after each batch |
| `branch-by-abstraction` | A replaced library or module: an interface in front, swap behind it, delete the old one | Same behavior, old code deleted |
| `strangler-fig` | A replaced system: move one journey at a time to the new path | Each moved journey passes on the new path |
| `fix` | A broken journey or a red baseline | The `/fix` repro fails, then passes |
| `feature` | A journey the goal names but nobody built | The `/feature` claims |

Sources: Rails upgrade guide (one version at a time), Fowler (parallel change, branch by abstraction, strangler fig), Pocock (expand and contract).

## Cuts

- Before a cut enters the plan, tell the owner what the feature does and who might use it. It goes only after their yes.
- A cut leaves one Later line with the PR that removed it: `studio.py tracker later "<feature>" --pr <n>`.
- Keep a cut or refactor only when the old path is gone, the pinned journeys pass and the rescore shows its measure dropped. Otherwise revert it.

## Doc slimming

Facts move. They don't vanish. A doc-slim PR body carries this table under `## What changed`:

```
| Fact | From | To |
| --- | --- | --- |
| Setup needs Node 20 | docs/setup.md | README.md |
| Release steps | docs/release-plan.md | removed: replaced by gh release notes |
```

- `To` is a file in the tree, or `removed:` with the reason.
- `studio.py overhaul slimcheck --body <file>` fails when the branch deletes Markdown lines and the table is missing, or names a file that isn't there.
- A hand-kept `CHANGELOG.md` goes. Release notes come from squash commits at tag time.
- README files stay at 150 lines or fewer. The rest moves to the doc it belongs in.

## GitHub cleanup batch

Write `.studio/overhaul/cleanup.md`, one action per line:

```
close #44 | release issue, releases are tags now
close #231 | review finding, findings live in PR comments now
relabel #34 feature | keep only feature, bug and prefactor
delete-label round-1 | labels outside the three are retired
```

- `studio.py overhaul cleanup` checks the list (every reason has at least 3 words, labels end as one of the three) and prints the `gh` commands.
- Ask the owner once for the whole batch. After the yes in chat, run `studio.py overhaul cleanup --run --yes`.
- The reason becomes the closing comment, so a closed issue can be found and reopened.
