# Documentation rules

## Readers

Start with the reader's task. The root README introduces the product, shows a working example and its result,
and points each audience to its next step. For a book, link to `docs/SUMMARY.md` from the README.
Help readers choose a starting point in `docs/index.md`. List that page first in the table of contents,
followed by each chapter once. Use Diátaxis to decide where a question belongs.

| Place | What the reader needs |
|---|---|
| `docs/tutorials/` | A safe first success with sample data, checkpoints and cleanup |
| `docs/how-to/` | Prerequisites, steps, a success check and recovery from likely failures |
| `docs/reference/` | Exact inputs, defaults, limits, results and errors |
| `docs/concepts/` | How the parts relate and why a trade-off matters, with an example |

In each shipped `skills/NAME/SKILL.md`, tell the agent when to use it, what it needs, which steps to take
and where to stop. Link to shared facts where the installed skill can reach them. Keep contributor guidance,
design rationale and test evidence in `engineering/`. Use `AGENTS.md` to say when to read each guide.
Use portable examples with invented data. Keep private material out of published files.

Give each answer a searchable heading. State each fact once, beside its exceptions. Link to the owning page,
schema or generated reference. Use one term per concept and translate vendor terms at the boundary. The owner
chooses public names. Record proposed names as assumptions. Update code, messages and links together on a rename.
Describe current behaviour. Omit release history and redundant counts. Name a version only when it affects
behaviour or identifies a measurement.

## Editing

Check every change for its effect on readers, including instructions outside the diff. Leave accurate text
alone. Update affected instructions in the same commit as the behaviour. Never weaken a requirement to match
the code. Report a conflict with evidence from both sources.

Only the writer edits the root `README.md`, `docs/index.md`, `docs/SUMMARY.md`,
`docs/{tutorials,how-to,reference,concepts}/*.md` (one level) and `skills/NAME/SKILL.md`.
The coder edits all other paths, including nested chapters such as `docs/how-to/export/csv.md`,
engineering guides, examples, checks and book settings. The coder maintains and runs generators.

When those pages need changes, call the native writer with `docs-writing` in the same worktree.
Give it the audience, changed scenario, evidence and relevant diff.
With `.writer-guard` at the Git root the named role is required. Otherwise a separate native subagent
with that skill can fill a missing role.
Report a missing prerequisite and leave the pages to the writer. The coder waits, checks the result against
the implementation, returns corrections to the writer and commits before CI.

## Verification

Follow the affected path from the README, book landing page or installed skill. Check access, commands,
examples and results against the implementation and tests. Warn before a destructive action. Explain who can
see the result, what persists and how to recover from a likely error. Use disposable data within the project's
test limits. Claim support only where verified. In engineering guides, link each guarantee to its test
or identify the gap.

The writer checks the affected reader path and examples on disposable data within the test budget.
Leave lint, full suites and the complete documentation check to the external gate.
CI runs the [documentation checks](development.md#tasks) once. Extend them with each new source of instructions.
With the first book, pin mdBook. Check the source chapters against the table of contents, build the
book and verify the rendered links and anchors, including links from the landing page.
Keep required PR and release checks. When distributing a book
or archive, explicitly select the public files and their dependencies. Verify the contents, links and examples
from the delivered artifact without relying on the checkout.

For missing or misleading guidance, cite the step, observed result and consequence for the reader.

## Planning

Keep only current work in `engineering/roadmap.md`. Use a regular non-executable file under the root,
separate from the goal, configuration and manual, with no symlinks in its path. Link to the goal and binding decisions
in `engineering/decisions.md`. Remove completed work and expired directions. Git and issues keep history.

A root `PRD.md` is temporary input. Preserve it and the plan for the program architect through interruptions,
retries and partial builds. As work lands, document what readers can do in the owning repository and cover
behaviour with acceptance tests. Code, scripts, CI and published instructions need review in that repository's
loop, even when planning uncovers the work. Keep no parallel specification.

Before retirement, compare the goal at the original base with the final input. Trace every criterion
to the merged work or cite the owner's decision to remove or narrow it. Missing tests or reader instructions leave work
open. Keep unresolved questions in `engineering/assumptions.md` and lasting owner choices in the decision record.
Report the repository, file and line that support each criterion on the merged program branch.

For a root `PRD.md` goal, the owning loops remove public pointers first. The program architect removes
the PRD and internal pointers at completion, clears this program from the plan and cites the full parent
commit of the removal. Leave unrelated work and other goals intact. If a retry reveals unfinished work,
restore the PRD and its roadmap link before planning more work. Outside a program, apply the same coverage
check before retiring a completed brief within scope.

## Measurements and experiments

A measured number carries the date and version or short SHA in view and a marker in the local comment syntax.
Record the machine, source command, conditions and when to measure again.

```text
<!-- MEASURE id=SLUG date=YYYY-MM-DD ver=VERSION env=MACHINE src=COMMAND note="NOTE" -->
```

An unmeasured proposal is an assumption. Run a cheap experiment before relying on its answer, record the result
where it matters and remove the experimental code. Give each example and experiment directory a brief README
explaining its purpose.
