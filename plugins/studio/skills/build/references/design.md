# Design paths

The owner picks the path right after approving the wireframe.

```
wireframe approved
   |
"Full design session now, or hand off?"
   |
   +-- design session ----------------+-- handoff ----------------------+
   |                                  |                                 |
   /ui designs every wireframe        write docs/handoff.md             |
   screen, every state, all widths    tracker: design "handed off"      |
   --> design/ + DESIGN.md            specs, tickets, plain build       |
   |                                  go on                             |
   owner approves the full design     |                                 |
   |                                  design comes back                 |
   specs, tickets, build              --> intake, gaps, DESIGN.md       |
   to the design                      --> design pass tickets           |
                                      --> release                       |
```

## Design session

The goal is the complete design: every wireframe screen, every state, every saved width, plus tokens.

1. Run `/ui` steps 3 to 5 with the wireframe pages as the input. Mode, product kind, tokens (every pair checked with `<ui>/scripts/contrast.py`) and the five-line direction go to the owner first.
2. Write one styled page per wireframe page into `design/`, same file names, same states, same links. Tokens go in `DESIGN.md`.
3. Run `/ui`'s check loop on `design/` at each saved width.
4. The owner approves the full design. Everything built follows it. Coders get `DESIGN.md` in their brief.

## Handoff brief

`docs/handoff.md`, 60 lines at most. `docscheck` checks the cap.

```markdown
# Design handoff: <product> v0.1.0

Wireframe: wireframe/index.html (every screen, all four states)
Product:   docs/product.md

## Screens to design
J1 check-delay   empty, loading, error, full

## Must hold
Responsive: 390, 768, 1280. WCAG 2.2 AA contrast and focus.
Content and structure as in the wireframe. Ask before changing a journey.

## Send back
Tokens: color, type, spacing, radius.
Every screen above, in every state, at 390 and 1280.
Figma link, or HTML/CSS, or images.

## Gaps
none yet
```

The "Screens to design" lines come from `studio.py wirecheck --list`.

## Intake

When the design comes back:

1. Read it. Figma goes through its connector only after the owner's yes to sign in. HTML/CSS goes in `design/`. Images go in `design/` with the screen and state in the file name.
2. Run `studio.py wirecheck --list` and tick each screen and state the design covers. Write the tokens to `DESIGN.md`.
3. List the gaps: screens, states or widths with no design. For each gap the owner chooses:
   - you fill it in the design's tokens, for the owner to approve, or
   - it goes in the brief's `## Gaps` section for the designer.
4. Compare the design's features with `product.md` and the specs:
   - each added or changed feature is checked with the owner one at a time,
   - a removed feature is raised on its own, with what it did, and stays until the owner says it can go,
   - after a yes, update `product.md`, the specs and the wireframe to match. A changed journey goes back through the wireframe and specs.
5. Plan one design-pass ticket per journey. Each runs `/ui` refine on that journey's screens, with before and after shots at every width. Run them through the build loop.
6. When the last design-pass ticket merges, `studio.py tracker tick "design pass"`. Release waits for this on the handoff path.
