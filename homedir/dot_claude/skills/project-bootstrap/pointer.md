# The pointer for `AGENTS.md`

```markdown
# <project>

<What this project does and the area it owns.>

## Where to start

- <Area of the product and the entry point to read before changing it.>
- Read the [code](engineering/rules-code.md) and [test](engineering/rules-tests.md) rules for the work.
  <Check [owner decisions](engineering/decisions.md) and [assumptions](engineering/assumptions.md).>
- Check how the change affects readers. Before editing the README, [manual](docs/SUMMARY.md) or
  [shipped skills](skills/), follow the [writer rules](engineering/rules-docs.md#editing).
  Run `mise run docs:check` for documentation.
- <Always read `engineering/system/overview.md` and `engineering/system/rules.md` in the system root.
  Read topics in `engineering/system/rules/` whose `When:` applies. Use the worktree named by the epic.
  Outside an epic, find a sibling root at `"$(git rev-parse --path-format=absolute --git-common-dir)/../../<root>"`.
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
- Run targeted tests with filters. The loop and CI run `mise run ci` and lint. Respect test and CI budgets.
  <Reserve expensive runs for the owner's request under the test rules.>
- <Use a worktree and a PR against the default branch.> Commit one finished change with `git add` and
  `git commit`. Let the hooks format it. Never bypass hooks or use `-a`. Protect others' changes and ignored
  files. No `git clean`, bulk deletion, or stashing others' work. Keep machine paths and plaintext secrets out
  of git. <Commit secrets only in the encrypted store.>
```
