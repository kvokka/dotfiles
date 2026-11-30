---
name: house-rules
description: Set up the owner's house rules for agents in a project - a CLAUDE.md pointer and docs/agents/ with the rules of work, code, tests and review, the owner's decisions and the assumptions. Run by hand, once per project.
disable-model-invocation: true
---

# house-rules

Install the owner's rules for agents into the current project. The rules are the files next to this one:

| File | Becomes | What is in it |
|---|---|---|
| [core.md](core.md) | `CLAUDE.md` | the pointer: what to read when, and the rules no task may miss |
| [rules-work.md](rules-work.md) | `docs/agents/rules-work.md` | a session, hard parts, subagents, the owner, the report |
| [rules-code.md](rules-code.md) | `docs/agents/rules-code.md` | less code, measurements, dependencies, the repository, releasing |
| [rules-tests.md](rules-tests.md) | `docs/agents/rules-tests.md` | the gate, expensive runs, frozen areas, live models, how tests are written |
| [rules-review.md](rules-review.md) | `docs/agents/rules-review.md` | what a review checks, its strictness, its report |
| [decisions.md](decisions.md) | `docs/agents/decisions.md` | the owner's decisions: not revisited |
| [assumptions.md](assumptions.md) | `docs/agents/assumptions.md` | choices nobody owns yet, open questions, what is not verified |

## 1. Read the project

Read what is there before writing anything: `CLAUDE.md`, `AGENTS.md`, `docs/`, the CI workflows, the task runner and
tool manager (`mise.toml`, `Makefile`, `justfile`, `package.json` scripts), the language with its formatter and
linter, the lock files, the license, whether the repository is public, the commit-message convention in `git log`.

An existing rule file is merged into, never overwritten: keep every project rule, drop only what a house rule now
says in the same words. A second run updates the house-rule sections in place and leaves the project's own ones.

## 2. Ask the owner, in one round

Ask only what the repository cannot tell; offer what you found as the default:

- the gate: the one command that checks a change before handoff, and where it runs (locally, CI on a pull request);
- the expensive or slow runs that happen only on request (acceptance scenarios, live models, demos, load stands),
  and the directories that are frozen;
- the critical parts whose design comes before their code;
- whether the product is released or has users (the compatibility rule applies only before a release);
- the language of the product (default English) and of reports and questions to the owner;
- where decisions, questions and notes for the owner go: issue comments, pull request comments, a file;
- the branch flow and the commit-message convention;
- the decisions the owner already holds for this project, to seed `decisions.md`.

## 3. Write the files

- Fill every `<placeholder>` with the project's real command, path or name. A rule or section with nothing to apply
  to here (no live models, no released parts, no stateful core, a private repository, no tool manager) is left out,
  not kept "for later". A `<condition:>` prefix is either dropped with its rule or dropped as satisfied.
- Rules specific to the project (its boundaries, its fixtures, its tools) go into the same `docs/agents/` files under
  their own headings, next to the house rules. Its own release process replaces the generic one in `rules-code.md`.
- Under `AGENTS.md` conventions the text of `core.md` lives in `AGENTS.md`, and `CLAUDE.md` holds `@AGENTS.md`.
- Everything is in the product language. No absolute paths of this machine, no secrets.

## 4. Hand over

Commit the result as one change by the project's branch flow. Report which rules were left out and why, and which
project rules were kept.
