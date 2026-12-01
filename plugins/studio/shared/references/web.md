# Web adapter for the Studio flows

This file holds what `/fix` and `/feature` need.

## Detect

`studio.py detect --run` reads `package.json`, the lockfile and the framework config, then runs each command once.

| Field | Default | Overridden by |
| --- | --- | --- |
| `install` | `npm ci`, `pnpm install --frozen-lockfile`, `yarn install --immutable` or `bun install --frozen-lockfile`, by lockfile | Nothing. A missing lockfile is a finding |
| `build` | `<pm> run build` | No `build` script means no build step |
| `check` | `tsc --noEmit`, `vue-tsc`, `sv check` or `astro check`, by profile | A `typecheck` script |
| `lint` | `<pm> run lint` | Absent when there is no `lint` script |
| `test` | `<pm> test` | npm's default "no test specified" script counts as no tests |
| `run` | `start`, else `preview` on `<port>`, else `dev` | Edit the config. `<port>` is replaced with a free port, and `PORT` is set too |

`min_tests` is the test count from the detect run. QA fails a head run with fewer tests.

`widths` holds the widths every screen claim is proved at. Detect leaves it unset. On the first screen claim, ask the owner and recommend responsive (390, 768, 1280). Never assume it. Until it is saved, QA uses 1280 and prints a note. `studio.py widths 390,768,1280` saves it.

## Repro ladder

Use the first rung that shows the bug. A faster rung keeps the fix loop fast.

| Rung | Repro | Run with |
| --- | --- | --- |
| 1 | A failing unit or integration test in the repo's runner | `studio.py repro --cmd "<test command for one file>"` |
| 2 | An HTTP request against the running app | `studio.py repro --serve --cmd 'curl -fsS "$STUDIO_URL/api/..."'` |
| 3 | A headless browser driving the page | Playwright, only when the bug shows nowhere else. The test reads `STUDIO_WIDTH` for its viewport, and QA runs it with `--screen` |

- Rung 2 still ends as a test in the repo when the repo has a test runner. The curl command proves the bug, and the test keeps it fixed.
- Rung 3 adds Playwright to a repo that doesn't have it. That needs the owner's yes once. Record it in the config so the next run doesn't ask.
- `--serve` starts the config's `run` command on a free port, waits for an answer below 500, exports `STUDIO_URL` and stops the server after.

## Traps

| Trap | Guard |
| --- | --- |
| A stale dev server answers instead of the new build | QA and `--serve` start their own server on a free port and never reuse one |
| A blank page returns 200 | The repro asserts on real text or a field, never on the status alone |
| `test.only` left in | `prcheck` fails on a focused test in the diff |
| Zero tests ran and the runner exits 0 | QA fails when the head test count is 0 or below `min_tests` |
| The bundler builds with type errors | `check` runs `tsc --noEmit` as its own step |
| `--update-snapshots` or `--pass-with-no-tests` | Never pass either in a proof run |
| A mocked network hides the bug | Say so in the `## QA` section |

## Not verifiable

Third-party payments, real email delivery and OAuth with an outside provider. A claim that needs one is INCONCLUSIVE and goes to the owner.
