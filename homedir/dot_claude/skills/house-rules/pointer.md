# The pointer: `CLAUDE.md`

```markdown
# <project>: rules for agents

<One sentence: what the project is.> What it is and how it is built is in `docs/`; the rules of work on this
repository are in `docs/agents/`. This file is a pointer: read what the task needs, not everything.

## What to read, and when

| Task | Read |
|---|---|
| Understand the project | `docs/overview.md`: one page, with the glossary |
| Find a document | `docs/README.md`: the map |
| Write or review code | `docs/agents/rules-code.md` |
| Run or write tests | `docs/agents/rules-tests.md` |
| Write documentation, name a thing | `docs/agents/rules-docs.md` |
| Change a behaviour, a setting or an interface | `docs/agents/decisions.md` (the owner's, not revisited) and `docs/agents/assumptions.md` (may change, with a recorded reason) |

A big reference is read by section: `grep -n '^##' <file>`, then that section.

## Main

- **The truth is the code and `docs/`.** A document that differs from the code is a defect, fixed in the same
  change: where the document states an owner's decision the code is wrong, otherwise the document is.
- **Do no more than asked.** New work comes from the owner. No stubs and no code "for later"; less code is better.
  A defect you find on the way is fixed in the same change and reported; a feature beyond the request is not built.
- **The project's words.** Code, documentation and messages use the terms of the glossary, each in its one meaning.
- **The gate is `mise run ci`, and it runs between your runs**: in the review loop and in CI. While you work, run
  only the unit tests your change may affect. Lint and formatting are not your loop: the gate fixes and reports them.
- **<The expensive runs> only on the owner's explicit request.** They are not run on your own judgement and are
  not a condition of "done".
- **Language.** The product is in <English>: code, identifiers, comments, documentation, messages of the CLI and of
  errors, CI, commits. Reports and questions to the owner are in <the owner's language>.
- **The owner.** A choice you may make is made and told to the owner; it does not stop the work, and finishing the
  work does not make it the owner's. A question is for what no choice of yours settles, and reads on its own: what is
  at stake and what the options are. An issue, a pull request or a run is named by its full URL, not by `#<number>`.

## Tools and context

- A command that is not found: `mise exec -- <command>`.
- The output of a command is cut, and the pipe keeps the exit code: `set -o pipefail; <quiet build> 2>&1 | head -60`,
  `<quiet tests> 2>&1 | tail -80`.

## Git

<Work goes in `<default branch>`. | Work goes in a branch and a pull request against `<default branch>`.> A commit
is one finished change. Hooks are not bypassed (`--no-verify`). Uncommitted changes you did not make are someone's
work: they are not reverted, stashed or committed without a word. No secrets and no absolute paths of a developer's
machine go into the repository.
```
