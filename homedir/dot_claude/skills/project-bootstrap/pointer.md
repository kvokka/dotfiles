# The pointer for `AGENTS.md`

```markdown
# <project>

<What this project does and the area it owns.>

## Where to start

- <Area of the product and the entry point to read before changing it.>
- <When changing either provider profile or a shared control, run the same checks for both profiles
  and cover native tools outside the shell. Link the project's profiles and checks.>
- <Link the project's code navigation tool. Update it and its CI check in the same change if the
  paths or conventions it reads change.>
- <Before recommendations or edits in this area, read its [review record](engineering/reviews.md).
  Reopen only with new evidence. Report regressions and pass relevant entries to delegates.>
- See [development](engineering/development.md) for the stack, tasks, test filters, time limits and CI evidence.
- Follow the [code](engineering/rules-code.md) and [test](engineering/rules-tests.md) rules.
  <Check [owner decisions](engineering/decisions.md) and [assumptions](engineering/assumptions.md).>
- Open a rule topic only for the work its `When:` names:
  - [hooks](engineering/rules/hooks.md): work on a commit hook, a formatter, a fixer or the `ci-fix` script.
  - [ci](engineering/rules/ci.md): work on the gate, a task it runs, a CI workflow, or an image CI builds or
    publishes.
  - [releases](engineering/rules/releases.md): work that changes or retires what a consumer of a release relies
    on, or that makes a release.
  - [secrets](engineering/rules/secrets.md): work that adds, reads, passes on or rotates a credential, or that
    needs more access.
  - <[secret-store](engineering/rules/secret-store.md): work on the encrypted store under `secrets/`, its
    inventory or check, or the code that carries its values.>
- Show user-visible changes [before and after](engineering/development.md#before-and-after) on synthetic data.
- Check how the change affects readers. Before editing a page for readers, check
  [who edits it](engineering/rules-docs.md#editing). Check the `docs:check` result in CI.
- <The system root is `<root>`. Its `engineering/system/overview.md` and `engineering/system/rules.md` bind
  every task here, and each topic in `engineering/system/rules/` binds the work its `When:` names. Read them
  from the brief or the root checkout the task supplies. Without one, read the sibling checkout
  `"$(git rev-parse --path-format=absolute --git-common-dir)/../../<root>"`.
  Change only this repository. Request work from a neighbour through its owner.>

## Every change

- Build only what was asked. Fix and report defects you find. Keep evidence intact until you fix the cause.
  Never conceal a failure or weaken a check. Replace lost output by hand only on the owner's instruction.
- Remove obsolete code, tests, settings and documents together. Keep code and docs in agreement. Requirements
  and decisions govern behaviour. Use the project's terms. Keep files within <500> lines.
- Use a free tool of acceptable quality first, including forge CI and registry for a public project. Size paid
  resources to measured need and report the cost. <Private builds follow the owner's instructions.>
- Keep owner decisions. Record your assumptions and reasons separately and report them.
  [Ask the owner](engineering/development.md#questions-to-the-owner) only what blocks work.
- When the owner picks an option or explains why a behaviour is the way it is, record the choice and the
  owner's reason in the same change, where a reviewer of that area reads first: a decision in
  [owner decisions](engineering/decisions.md), a rejected change in the area's
  [review record](engineering/reviews.md).
- Use <English> for the product, code, docs, CI and commits, and for what agents write to each other: reports,
  reviews, plans and tasks. Write in <the owner's language> only what the owner reads as you wrote it: a reply in a
  chat, a question to them, a final summary.
- Use [Conventional Commits](https://www.conventionalcommits.org/), e.g. `fix(cli): handle empty input`. The scope is optional.
- Run only [filtered tests](engineering/development.md#tasks), as the
  [test rules](engineering/rules-tests.md#what-to-run-and-when) say, within the
  [time limits](engineering/development.md#time-limits).
  <Reserve expensive runs for the owner's request under the test rules.>
- <Use a worktree and a PR against the default branch.> Use `git add` and plain `git commit`. Let hooks
  format the staged files. Never bypass hooks or use `-a`. Protect others' changes and ignored
  files. No `git clean`, bulk deletion, or stashing others' work. Keep machine paths and plaintext secrets out
  of git. <Commit secrets only in the encrypted store.>
```
