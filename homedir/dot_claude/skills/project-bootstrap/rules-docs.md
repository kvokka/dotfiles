# Documentation rules

## Readers

The root README introduces the product, shows a working use and links to the manual. Follow Diátaxis in
`docs/`. Use `tutorials/` for a first success, `how-to/` for tasks, `reference/` for exact contracts and
`concepts/` for explanations. Keep navigation in `docs/SUMMARY.md`. A book starts at `docs/index.md`.
Use relative links that work from the page. Keep contributor material in `engineering/` and shipped skills
in `skills/NAME/SKILL.md`. Keep `AGENTS.md` a short map by area.

## Editing

Only the writer edits the root `README.md`, `docs/index.md`, `docs/SUMMARY.md`, `*.md` directly inside
`docs/{tutorials,how-to,reference,concepts}/` and `skills/<name>/SKILL.md`. The coder edits all other paths,
including nested chapters such as `docs/how-to/export/csv.md`.

When the writer's pages need changes, give it the audience, change, evidence and diff in the brief.
Work in the same worktree. Use Claude `coder:writer`
or Codex `writer` with `docs-writing`. Where the role is absent, assign a separate native subagent as editor with
that skill. A project with `.writer-guard` requires the named role. The coder checks accuracy, requests corrections
and commits before CI. The coder runs generators and maintains their configuration.

Update changed behaviour in the same commit. Verify instructions against code and tests. Check relative links,
navigation and examples. Preserve required PR and release checks. Check links and build the book where the
project requires it. Verify examples against the released artifact for a release. Treat stylistic feedback as
advice. Preserve project-specific Vale rules.
A guarantee names its test or says it lacks one. Claim support only where verified. Use portable examples and fixtures.

Give each answer a searchable heading. State each fact once and link to it. Keep rules beside exceptions.
Describe current behaviour without plan labels, release history, redundant counts or version labels. Name a
version only where behaviour depends on it or a measurement needs it. Never weaken an obligation to fit code.
Use one name per concept, translate vendor terms at the boundary and rename consistently in code, docs and
messages. The owner chooses public names. Mark a name you propose as an assumption.

## Planning

Keep only current work in `engineering/roadmap.md`. Link to binding decisions in `engineering/decisions.md`.
Remove completed work and expired directions. Git and issues keep history.

A root `PRD.md` is temporary input. As work lands, transfer each criterion to the owning manual page, a test
or both. Behaviour requires tests. Keep the original goal available until the whole program finishes. At completion,
verify coverage against the merged work, preserve unresolved questions in `engineering/assumptions.md` and
record lasting owner decisions. The program architect then removes the PRD and its links. Outside a program,
retire it at completion under the same conditions. Keep no parallel specification.

## Measurements and experiments

A measured number carries the date and version or short SHA in view and a marker in the local comment syntax.
Record the machine, source command, conditions and when to measure again.

```text
<!-- MEASURE id=SLUG date=YYYY-MM-DD ver=VERSION env=MACHINE src=COMMAND note="NOTE" -->
```

An unmeasured proposal is an assumption. Run a cheap experiment before relying on its answer, record the result
where it matters and remove the experimental code. Give each example and experiment directory a brief README
explaining its purpose.
