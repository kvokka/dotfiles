# The pointer for `AGENTS.md`

```markdown
# <project>

<What this project does and the area it owns.>

## Where to start

- <Area of the product and the entry point to read before changing it.>
- <Link the project's code navigation tool. Update it and its CI check in the same change if the
  paths or conventions it reads change.>
- <Before recommendations or edits in this area, read its [review record](engineering/reviews.md).
  Reopen only with new evidence. Report regressions and pass relevant entries to delegates.>
- See [development](engineering/development.md) for the stack, tasks, test filters and CI evidence.
  Follow the [release and migration policy](engineering/rules-code.md#release-and-migration-policy).
- Follow the applicable sections of the [code](engineering/rules-code.md) and [test](engineering/rules-tests.md) rules.
  <Check [owner decisions](engineering/decisions.md) and [assumptions](engineering/assumptions.md).>
- Show user-visible changes [before and after](engineering/development.md#before-and-after) on synthetic data.
- Check how the change affects readers. Before editing the README, [manual](docs/SUMMARY.md) or
  [shipped skills](skills/), follow the [writer rules](engineering/rules-docs.md#editing).
  Check the `docs:check` result in CI.
- <Always read `engineering/system/overview.md` and `engineering/system/rules.md` in the system root.
  Read the topics in `engineering/system/rules/` whose `When:` applies. In a run with a pinned root,
  use its texts, snapshots and commit. Ask the caller for any missing source.
  Only outside such a run, find the sibling root at
  `"$(git rev-parse --path-format=absolute --git-common-dir)/../../<root>"`.
  Change only this repository. Request work from a neighbour through its owner.>

## Every change

- Build only what was asked. Fix and report defects you find. Keep evidence intact until you fix the cause.
  Never conceal a failure or weaken a check. Replace lost output by hand only on the owner's instruction.
- Remove obsolete code, tests, settings and documents together. Keep code and docs in agreement. Requirements
  and decisions govern behaviour. Use the project's terms. Keep files within 500 lines.
- Use a free tool of acceptable quality first, including forge CI and registry for a public project. Size paid
  resources to measured need and report the cost. <Private builds follow the owner's instructions.>
- Keep owner decisions. Record your assumptions and reasons separately and report them. Ask only what blocks
  work. Number questions across the session and give options, consequences and full links to issues, PRs and runs.
- Use <English> for the product, code, docs, CI and commits. Report to the owner in <language>.
- Use [Conventional Commits](https://www.conventionalcommits.org/), e.g. `fix(cli): handle empty input`. The scope is optional.
- Use [test filters](engineering/development.md#tasks) and respect [budgets](engineering/development.md#time-limits).
  Leave full suites, the gate and lint to the workflow or hosted CI.
  <Reserve expensive runs for the owner's request under the test rules.>
- <Use a worktree and a PR against the default branch.> Use `git add` and plain `git commit`. Let hooks
  format the staged files. Never bypass hooks or use `-a`. Protect others' changes and ignored
  files. No `git clean`, bulk deletion, or stashing others' work. Keep machine paths and plaintext secrets out
  of git. <Commit secrets only in the encrypted store.>
```
