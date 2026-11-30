---
name: house-rules
description: Give a project the owner's house rules for agents - a CLAUDE.md pointer and docs/agents/ with the rules of code, tests and documentation, the owner's decisions and the assumptions. Run by hand, once per project.
disable-model-invocation: true
---

# house-rules

Write the owner's rules for agents into the current project. They are what holds in any project of the owner,
whatever its language and whatever it is: a library, a CLI, a service. The templates lie next to this file:

| Template | Becomes | What is in it |
|---|---|---|
| [pointer.md](pointer.md) | `CLAUDE.md` | what to read when, and the rules no task may miss |
| [rules-code.md](rules-code.md) | `docs/agents/rules-code.md` | less code, comments, checks, commit hooks, tools and dependencies, CI, integrations, interfaces, logs, data for agents, releasing |
| [rules-tests.md](rules-tests.md) | `docs/agents/rules-tests.md` | what to run and when, kinds of tests, expensive runs, how tests are written |
| [rules-docs.md](rules-docs.md) | `docs/agents/rules-docs.md` | what `docs/` holds, the project's words, measurements, experiments |
| [decisions.md](decisions.md) | `docs/agents/decisions.md` | what the owner decided: not revisited |
| [assumptions.md](assumptions.md) | `docs/agents/assumptions.md` | choices the owner did not make, open questions, what is not verified |

## What stays outside

The repository holds the rules of the project. How an agent session runs is not one of them, and is not written
into the project:

- The plugins of [kvokka-harness-plugins](https://github.com/kvokka/kvokka-harness-plugins) are an option of the
  session: `dcg` (destructive commands), `conventional-commits` (commit subjects), `context-budget` (wrapping up),
  `shell-tools` (`rg`, `ast-grep`, `toon`), `agent-mail` (several agents in one tree), `cache-warm`. This skill
  installs none of them and copies none of their text.
- The T3 workflows `review-loop` and `epic` carry the protocols of the coder and the reviewer: the round, the
  report, what blocks a review, the questions to the owner. They take the project's full CI from the script `ci` of
  `t3.json`: set it to the gate when the project runs under them.

## 1. Read the project

Read what is there before writing: `CLAUDE.md`, `AGENTS.md` and what they import, `docs/`, `mise.toml`, the CI
workflows, the language with its formatter and linter, the lock files, the terms the code and the documents already
use.

- What the project already has is used where it is: a glossary, a record of decisions (an ADR directory), a
  development guide. The pointer links to it, and no second one is made.
- An existing rule file is merged into, never overwritten: every rule of the project stays, and only what a house
  rule now says in the same words goes. Where a house rule and a rule of the project disagree, the project's stays
  and the owner is asked.
- A second run brings the house rules up to date, leaves the project's own, and adds nothing twice.

## 2. Ask the owner, in one round

Find the facts in the repository first. Ask only what it cannot tell, and offer what you found as the default:

- the gate, when it is not `mise run ci` yet: which commands make it up;
- the expensive runs that happen only on request (live models, demos, load tests), and the directories that change
  only on request;
- whether anybody depends on the product yet: the rule against compatibility holds only until then;
- whether the product feeds data to agents, writes logs, has parts that exchange data, and whether a part of it is
  released on its own;
- the language of the product (English by default) and of reports to the owner;
- the branch flow;
- the decisions the owner already holds for this project, and the names in the glossary that are the owner's.

## 3. Write the files

- Fill each `<placeholder>` with the project's real command, path or name. A rule or a section in `<...>` that has
  nothing to apply to here is left out, not kept "for later"; one that applies loses the brackets.
- This is an install of documents: it moves no tool, edits no CI and invents no command. A project without
  `mise.toml`, or with another tool manager, gets mise only when the owner agrees; until then the rules name the
  commands the project really has. Where its hooks, tasks or CI differ from the rules, the report names the
  difference for the owner.
- `docs/overview.md` gets a glossary: the terms the project already uses, each with its one meaning. A term whose
  name the owner did not give goes to `assumptions.md`.
- What belongs to this project alone (its boundaries, its fixtures, its critical parts, the rules of its language)
  goes into the same `docs/agents/` files under headings of its own.
- Where the project keeps its rules in `AGENTS.md`, the text of the pointer goes there and `CLAUDE.md` holds
  `@AGENTS.md`.

## 4. Check and hand over

Before the commit: every link and anchor resolves, every command named exists in `mise.toml` or the CI, and no
`<placeholder>` is left.

Commit the result as one change by the project's branch flow. Report which rules were left out and why, which rules
of the project were kept, and what waits for the owner.
