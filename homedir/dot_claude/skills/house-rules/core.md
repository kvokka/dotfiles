# CLAUDE.md template

```markdown
# <project> — rules for agents

<One paragraph: what the project is.> How it is built is in `docs/`; the rules of work on the repository are in
`docs/agents/`. This file is a pointer: read what the task needs, not everything.

## What to read, and when

| Task | Read |
|---|---|
| Understand the project | `docs/<overview>.md` |
| Write code | `docs/agents/rules-code.md` |
| Run or write tests, touch `<frozen dirs>` | `docs/agents/rules-tests.md` |
| Review a change | `docs/agents/rules-review.md` |
| Plan a session, brief a subagent, ask the owner, hand over | `docs/agents/rules-work.md` |
| Change a behaviour, a config key or an interface | `docs/agents/decisions.md` (the owner's decisions, not revisited) and `docs/agents/assumptions.md` (may change, with a recorded reason) |
| Release a part | `docs/agents/rules-code.md#releasing` |

Big references are read by section: `grep -n '^##' <file>`, then Read with `offset`/`limit`.

## Main

- **The truth is the code and `docs/`.** There is no spec above them. A document that differs from the code is a
  defect: where the document states an owner's decision the code is wrong, otherwise the document is, and it is fixed
  in the same change. `docs/` says how the product works now, in the present tense: no history ("was", issue,
  iteration or commit numbers). History is in git.
- **Do no more than asked.** New work comes from the owner. No stubs and no code "for later"; less code is better.
- **The gate is `<gate>`.** Once, on the committed HEAD, before handing the work over (<locally / CI on the pull
  request>). While you work, only the targeted tests of what you touch.
- **<Expensive runs> only on the owner's explicit request.** You do not run them on your own judgement and they are
  not a condition of "done". `<frozen dirs>` change only on request.
- **Language.** The product is in <English> only: code, identifiers, comments, docs (`docs/agents/` too), `README`,
  CLI and error texts, CI, commit messages. Reports, decisions and questions to the owner are in <language>, in
  `<where the owner's notes live>`.

## Context

- Command output is always cut, with `set -o pipefail`: `<build> 2>&1 | head -60`, `<tests> 2>&1 | tail -80`.
- Grep before Read; Read with offset/limit; do not read lock files, build output or long logs whole.
- Heavy reading and runs go to subagents: they return a digest, details go to a file.
- <A command that is not found: `mise exec -- <command>`.>

## Git

- <Work in `main` | Feature branches and pull requests against `<default>`.> Commits are atomic and clear.
  No force-push, no rewriting of history, no `--no-verify`.
- Never `rm -r` or `rm -rf`, in a command or in a script you write: tracked files go by `git rm -r -q <path>`,
  untracked ones by `git clean -fdq -- <path>` or `find <path> -delete`, temporary ones live in `mktemp -d` and stay.
- <The repository is public, <license>:> no secrets and no absolute paths of the owner's machine.
```
