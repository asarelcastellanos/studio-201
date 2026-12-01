# Release

```
every ticket merged
   |
handoff path? design pass done (release waits for it)
   |
branch build/<version>-close: tracker tick build (and "design pass"),
specs set to "done in <version> (#PRs)", merged with the owner's yes
   |
studio.py release check
  every ticket merged, every claim VERIFIED
  every stage before release done
  check, lint and test green on main
  product.md "Done when" printed, to prove live
  a deploy command saved by the skeleton ticket
   |
prove "Done when" live on the deployed URL (QA harness, read-only)
   |
studio.py release notes  -->  .studio/release/<version>.md
   |
owner: "tag <version>, deploy and publish the release?"   one yes
   |
git tag -a <version> -m "<version>" && git push origin <version>
<commands.deploy>
smoke run of every journey on the live URL, read-only
gh release create <version> --notes-file .studio/release/<version>.md
   |
tick release in the next planning branch, or a one-line PR
suggest /retro and /audit, and /build <next version> for the Later list
```

- Show every command before asking. The yes covers tag, deploy and publish together, as one action.
- A smoke run failure stops the release. Tell the owner. No rollback without a yes.
- Release notes come only from squash commits. There is no `CHANGELOG.md`.
- A version is a tag on `main`. A `release/vX` branch exists only to hotfix a shipped version.
- When a separate `/release` command exists, this step calls it.
- `main` never gets a direct commit. Tracker ticks after planning ride on the close branch. The build line in `tracker show` counts merged tickets live in the meantime.
