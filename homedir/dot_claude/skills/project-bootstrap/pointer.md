# The pointer: `CLAUDE.md`

```markdown
# <project>: rules for agents

<One sentence: what the project is.> What it is and how it is built is in `docs/`; the rules of work on this
repository are in `docs/agents/`. This file is a pointer: read what the task needs, not everything.

## The documents

The map of the documents: each has its row here, and no other file lists them.

| Document | Read it when |
|---|---|
| `docs/overview.md` | you need to understand the project or one of its terms: one page, with the glossary |
| `docs/architecture.md` | you look for the part a task changes, or add a part or an interface: the parts and their boundaries |
| `docs/acceptance.md` | you need to see what is done and what a check holds: the criteria, numbered |
| <`PRD.md`> | <you need what the product is for and what it leaves out: its goal, the owner's> |
| <`docs/<a guide or a reference>.md`> | <the work it is for, in the words a task would use> |
| `docs/agents/rules-code.md` | you write or review code |
| `docs/agents/rules-tests.md` | you run or write tests |
| `docs/agents/rules-docs.md` | you write documentation or name a thing |
| `docs/agents/decisions.md`, `docs/agents/assumptions.md` | you change a behaviour, a setting or an interface, or the owner said something: what is decided, what is assumed, and what becomes of each kind of the owner's word |
| <`<root>/docs/system/rules.md`, `<root>/docs/system/overview.md`> | <always: they bind every task here. The overview is the map of the system: who owns what, and the shared terms> |
| <the topic of `<root>/docs/system/rules/` whose line `When:` the work comes under: `grep -m1 '^When:' <root>/docs/system/rules/*.md`> | <the work is of a kind the system keeps rules for: a secret, a shared check, the stand, ...> |

A big reference is read by section: `grep -n '^##' FILE`, then that section.

<This repository is one of the system <system> and owns <its area>. The root of the system is the repository
`<root>`, checked out beside this one: `"$(git rev-parse --path-format=absolute --git-common-dir)/../../<root>"`,
from a worktree as well. The documents of a neighbour are listed in its own `CLAUDE.md`. Under an epic the task
holds the rules of the system it comes under, and the topics it does not hold are read in the root's worktree it
names.>

## Main

- **The truth is the code and `docs/`.** A document that differs from the code is a defect, fixed in the same
  change. Where the document says what the product must do (an owner's decision, a criterion of acceptance, a rule)
  the code is wrong; where it describes how the code works, the document is.
- **Do no more than asked.** New work comes from the owner. No stubs and no code "for later"; less code is better.
  A defect you find on the way is fixed in the same change and reported; a feature beyond the request is not built.
- **What a change made unneeded goes with it.** Removing what is no longer needed matters more than writing new
  code: the old path, its helpers, settings, documents and tests leave in the same change, and so do a test that
  checks what another checks and a test of the standard library ([the code rules](docs/agents/rules-code.md#less-code)).
- **Free before paid.** The owner pays for every paid service, so the work uses a free tool of acceptable quality
  wherever one exists, until the owner says otherwise. For a public project that means its forge's CI and registry
  (<GitHub Actions and `ghcr.io`>), a service's free tier, and the machine the work already runs on. Take a paid
  service (a cloud's build, a bigger machine, a hosted runner) only where nothing free can do the job. Size it to
  what the job measurably uses, and tell the owner what it costs. A sledgehammer rented to kill a mosquito is a
  defect, however small the bill. <A private project builds where the owner's instructions say.>
- **A fault stays in sight until its cause is fixed.** What shows that something does not work (a message that
  never came, an empty or wrong output, a red check, an error in a log) is the evidence, and it is left as it is.
  Making it look right by hand (posting what a broken step lost, rewriting a result, silencing an error, loosening a
  check) is no repair: it hides the fault from whoever fixes it next. The cause is a defect like any other: repaired
  where it is this repository's, reported where it is not. What the fault lost is put in its place by hand only when
  the owner asks for it.
- <**This repository only.** A task changes this repository and no other. What a neighbour has to do is a request
  to it, never an edit of yours there.>
- **A file holds at most 500 lines.** A longer one is split by what it holds; the gate checks it.
- **The project's words.** Code, documentation and messages use the terms of the glossary, each in its one meaning.
- **The gate is `mise run ci`, and it runs between your runs**: in the review loop and in CI. While you work, run
  only the unit and acceptance tests your change may affect, by a filter: the test tasks stop a test at <20> seconds
  and a run at <5> minutes, and the whole suites are the gate's. Formatting is the commit hook's: commit with
  `git add` and `git commit`, never `-a`, and it adds its fixes. Lint is the gate's: you run no linter, and what it
  leaves comes to you as a list.
- **<The expensive runs> only on the owner's explicit request.** They are not run on your own judgement and are
  not a condition of "done"; [the test rules](docs/agents/rules-tests.md#expensive-runs) name the one exception.
- **Language.** The product is in <English>: code, identifiers, comments, documentation, messages of the CLI and of
  errors, CI, commits. Reports and questions to the owner are in <the owner's language>.
- **The owner.** A choice you may make is made, listed in `docs/agents/assumptions.md` with its reason and told to
  the owner; it does not stop the work, and finishing the work does not make it the owner's. The owner's decision
  outweighs it: an assumption of an agent before you is a guess you may replace with a reason, a decision is not. Not
  all the owner says is a decision: `docs/agents/decisions.md` says what becomes of each kind of their word. A
  question is only for what stops the work: a decision no choice of yours settles, or what only the owner can give
  (a secret, an access). It reads on its own: what is at stake and what the options are. Questions are numbered, and
  the numbers go on through the session. An issue, a pull request or a run is named by its full URL, not by its
  number alone.

## Tools and context

- A command that is not found: `mise exec -- COMMAND`.
- The output of a command is cut, and the pipe keeps the exit code: `set -o pipefail; <quiet build> 2>&1 | head -60`,
  `<quiet tests> 2>&1 | tail -80`.

## Git

<Work goes in `<default branch>`. | Work goes in a branch and a pull request against `<default branch>`.> A commit
is one finished change. Hooks are not bypassed (`--no-verify`). Uncommitted changes you did not make are someone's
work: they are not reverted, stashed or committed without a word. No secret goes into the repository but encrypted
in its store, and no absolute path of a developer's machine. A file git ignores is not disposable: no `git clean`
and no deleting by a pattern for a clean tree. <The checkout of the repository stays on `<default branch>`: a branch
lives in a `git worktree`.>
```
