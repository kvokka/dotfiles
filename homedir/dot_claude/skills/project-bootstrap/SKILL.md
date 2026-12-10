---
name: project-bootstrap
description: Bootstrap a project with the owner's house rules, the principles every project of the owner is built by - a CLAUDE.md pointer and docs/agents/ with the rules of code, tests and documentation, the owner's decisions and the assumptions; in the root of a system of repositories, also docs/system/ with what the repositories share; for a product with no code yet, also its goal in PRD.md, from the owner's idea. Run by hand, once per repository; in the root of a new system, once for all of its repositories.
disable-model-invocation: true
---

# project-bootstrap

Bootstrap the current project with the principles the owner builds every project by: the part of its requirements
that is the same whatever its language and whatever it is, a library, a CLI or a service.

They are kept as a skill only because one place is easier for the owner to maintain. The skill is not where they
hold: it writes them into the project, and from then on they are the project's own, in its words and with its
commands, beside the task the project is really there for (its goal, its PRD). The agents that work on the project
read its documents and never this skill, and no document of the project names it.

The templates lie next to this file:

| Template | Becomes | What is in it |
|---|---|---|
| [pointer.md](pointer.md) | `CLAUDE.md` | the map of the documents, each with when to read it, and the rules no task may miss |
| [rules-code.md](rules-code.md) | `docs/agents/rules-code.md` | how code is written, checked and released: less code, parts and boundaries, the gate and its tasks, CI, secrets and their store |
| [rules-tests.md](rules-tests.md) | `docs/agents/rules-tests.md` | what to run and when, kinds of tests, acceptance, expensive runs, how tests are written |
| [rules-docs.md](rules-docs.md) | `docs/agents/rules-docs.md` | what `docs/` holds, documents an agent reads, the project's words, measurements, experiments |
| [decisions.md](decisions.md) | `docs/agents/decisions.md` | what the owner decided: not revisited; what else the owner says (a direction, an acceptance, an observation, a hint, a wish) and what becomes of it |
| [assumptions.md](assumptions.md) | `docs/agents/assumptions.md` | choices the owner did not make, open questions, what is not verified |
| [bootstrap.md](bootstrap.md) | `docs/guide/bootstrap.md`, for a product that runs in a cloud, in the repository of its infrastructure | the closed list of what the owner does by hand: the account of the cloud, the age keys, the first apply, the first value |
| [rules-system.md](rules-system.md) | `docs/system/rules.md`, in [the root of a system](#a-system-of-repositories) only | what binds every task: who owns what, what several repositories need, a task and its repository, the root, acceptance, shared rules, checkouts |
| [rules-system-topics.md](rules-system-topics.md) | `docs/system/rules/<topic>.md`, one per section, in the root of a system only | what binds work of one kind, each with its line `When:`: shared checks, secrets and access, infrastructure, the stand |

## What the rules assume, and what stays outside

The work on the project runs under the T3 workflows `review-loop`, `epic` and `program`, and its rules say so where
the two meet: the gate runs between the rounds of a loop, a session hands the loop its long runs and its traps, an
epic gives a task the rules of the system. What the workflows take from the project (`t3.json`, and in the root of a
system `epic.json`) is written in [step 3](#3-write-the-files).

How an agent session runs is no rule of the project, and is not written into it:

- The plugins of [kvokka-harness-plugins](https://github.com/kvokka/kvokka-harness-plugins) are an option of the
  session: `dcg` (destructive commands), `conventional-commits` (commit subjects), `context-budget` (wrapping up),
  `shell-tools` (`rg`, `ast-grep`, `toon`), `agent-mail` (several agents in one tree), `cache-warm`, `gate-guard`
  (no gate, whole suite or linter run by an agent). This skill installs none of them and copies none of their text.
- The protocols of the coder and the reviewer are the workflows': the round, and what blocks a review.
- The traps sessions fall into run after run are the review loop's too: it counts what the coders report and shows
  the next sessions the ones that repeat, from T3's store. No document of the project collects them.

## A system of repositories

Several repositories may make one system. One of them is its root: it names the others (for the T3 workflow `epic`,
in its `epic.json`) and holds what they share. The documents are then of these kinds:

| Kind | Where | What is in it |
|---|---|---|
| a repository's own | `docs/` and `docs/agents/` of every repository, the root included | what this repository is, its rules, its decisions and assumptions |
| shared | `docs/system/` of the root, and nowhere else | `overview.md`: the map of the system, the repositories and the area each owns, and the terms that cross repositories; `rules.md`: what binds every task in every repository; `rules/<topic>.md`: what binds work of one kind, from its line `When:` |

- A system is set up from its root. One run there writes the root's documents and then, in the checkout of each
  repository of the map, that repository's own (the pointer and `docs/agents/`, like any project), from the one
  round of the owner's answers. From then on a repository's documents are its own and change with it. A
  repository that joins later gets a run of its own.
- In the root it also writes `docs/system/`. What is the root's alone stays in the root's own documents: a shared
  document holds nothing that only one repository needs.
- In any other repository it writes no shared document. The pointer names the root and where its checkout is, and
  `docs/overview.md` names the area this repository owns, in the words of the map.
- A rule the owner gives for every repository goes to `docs/system/rules.md` under a heading of its own, or, when it
  binds only work of one kind, to the topic of `docs/system/rules/` for that kind (a new one, with its `When:`
  line, when none fits). The T3 workflow `epic` puts `rules.md` and `overview.md` whole into every task, and a
  topic into the tasks its architect names for it. A decision of the owner for the whole system is recorded in the
  root's `decisions.md`, which links there.

## 1. Read the project

Read what is there before writing: `CLAUDE.md`, `AGENTS.md` and what they import, `docs/`, `mise.toml`, the CI
workflows, the language with its formatter and linter, the lock files, the terms the code and the documents already
use. An `epic.json` here makes this repository the root of a system; one in a checkout beside it that names this
repository makes it one of that system.

- What the project already has is used where it is: a glossary, a record of decisions (an ADR directory), a
  development guide. The pointer links to it, and no second one is made.
- An existing rule file is merged into, never overwritten: every rule of the project stays, and only what a house
  rule now says in the same words goes. Where a house rule and a rule of the project disagree, the project's stays
  and the owner is asked.
- A record of decisions is the owner's, and the skill sorts none of its lines. Those that are no decision by
  [the kinds of the owner's word](decisions.md) (a direction to a run, an acceptance, an observation) the report
  names for the owner.

## 2. Ask the owner, in one round

Find the facts in the repository first. Ask only what it cannot tell, and offer what you found as the default:

- the gate, when it is not `mise run ci` yet: which commands make it up;
- the expensive runs that happen only on request (live models, demos, load tests), and the directories that change
  only on request;
- whether anybody depends on the product yet: the rule against compatibility holds only until then;
- whether the product runs in a cloud, which provider and which account (a project of GCP, say): its secrets are
  then a SOPS store, with a KMS key per scope and the owner's two age recipients, on infrastructure code that CI
  applies; one that runs on a developer's machine only keeps no store. For a product in a cloud also:
  - the public keys of the owner's two age recipients (`age1...`), or the word that the owner makes them by
    [the bootstrap](bootstrap.md) first;
  - every credential the product will need, each with the place the owner takes it from: what its CI and its
    deployment use, what its services read at runtime, what the stand of a milestone needs (a key of a live model, a
    login for the tests). Asked now, they are known before the first code that reads them;
- whether the product feeds data to agents, writes logs, reads settings, keeps data from one version to the next,
  has parts that exchange data, and whether a part of it is released on its own; for a product with no code yet,
  which of these it will have;
- the parts of the product and the area each owns; for a product with no code yet, the edges it will have: the
  ways in, the external tools, the stores;
- the budgets of time, where they depart from the defaults: of one test (`TEST_BUDGET_SECONDS`) and of a whole run
  of tests (`CI_BUDGET_SECONDS`);
- the language of the product (English by default) and of reports to the owner;
- the branch flow;
- whether the repository is one of a system, which repository is the root, and which area this one owns; in the
  root: the area of each repository, where the secrets of the system live, who owns its infrastructure and where
  that is applied from;
- the decisions the owner already holds for this project, and the names in the glossary that are the owner's.

## 3. Write the files

### In every repository

- Everything in `<...>` is the skill's, and none of it is left. A name, a path or a command is replaced by the
  project's real one; a default (a tool, a number) stays where the project has no other; of `<A | B>` one is taken.
  A rule, a condition or a section stays, without the brackets, where it applies here, and goes where it does not:
  none is kept "for later". A word in capitals (`FILTER`, `SCOPE`) is the reader's to fill, and stays as it is.
- This is an install of documents, and of the files the workflows and the store start from (`t3.json`, `epic.json`,
  the inventories): it moves no tool, edits no CI and invents no command. A project without `mise.toml`, or with
  another tool manager, gets mise only when the owner agrees; until then the rules name the commands the project
  really has. Where its hooks, tasks or CI differ from the rules, the report names the difference for the owner, and
  `assumptions.md` lists it as waiting for the owner: the difference is known, and no task repairs it on the way.
- `t3.json` is what the T3 workflows work on the project through. Its script `ci` gets the command of the gate, and
  its script `setup`, with `runOnWorktreeCreate`, the task that makes a checkout ready, once the project has that
  task: a script that fails there stops the run that made the worktree.
- The table of the pointer gets a row for every document the project has, those found in
  [step 1](#1-read-the-project) included (a guide, a reference, a record of decisions), each with when to read it.
  No other index of the documents is written.
- `docs/overview.md` gets a glossary: the terms the project already uses, each with its one meaning. A term this
  run named itself goes to `assumptions.md`.
- `docs/architecture.md` gets the map of the parts: as the code has them, or, for a product with no code yet, as
  the owner named them. Where the code does not follow the boundaries of the rules, the report says where: the
  skill moves no code.
- `docs/acceptance.md` gets the criteria the project's goal gives, numbered, each with the check that shows it or
  the word that none does yet. A criterion the owner did not state goes to `assumptions.md`.
- What belongs to this project alone (its boundaries, its fixtures, its critical parts, the rules of its language)
  goes into the same `docs/agents/` files under headings of its own.
- Where the project keeps its rules in `AGENTS.md`, the text of the pointer goes there and `CLAUDE.md` holds
  `@AGENTS.md`.

### A product with no code yet

- Its goal is written down first, in `PRD.md` at the top of the repository (of the root, in a system): what the
  product is for, who uses it, what they do with it and what it leaves out. It comes from the owner's idea, however
  short. What the idea does not say is filled in and not asked: it is marked there as assumed and listed in
  `assumptions.md`, for the owner to correct. `docs/overview.md` and the criteria of `docs/acceptance.md` follow
  from it, and it is the `goal` of the T3 workflow `program`.
- A section of the rules stays for what the owner says the product will have: its rules hold from the first code of
  that kind.
- The script `ci` of `t3.json` names the gate before it exists: the first round of the skeleton builds it.

### A product that runs in a cloud

- The repository that holds its infrastructure gets the start of its store: `docs/guide/bootstrap.md` from
  [bootstrap.md](bootstrap.md), and `secrets/<scope>/inventory.toml` with a line for every credential the owner
  named, a scope per consumer (CI, a service, the stand), in the fields [the rules of the store](rules-code.md) give
  a line. The rest of the store, the infrastructure code under it and the task `infra:bootstrap` are the first step
  of the skeleton, which `docs/acceptance.md` holds as a criterion: the owner puts in the first value, the check of
  the store passes, and a smoke test shows that each consumer's identity holds the right to decrypt its scope, with
  nothing decrypted. The report names the steps of the bootstrap that wait for the owner.

### The root of a system

- `docs/system/overview.md` is what [the system's rules](rules-system.md#shared-rules-and-documents) bound it to:
  under the heading `The repositories`, each repository and the one area it owns, with who owns the infrastructure
  and where that is applied from; then the glossary of the terms that cross repositories.
- In the root's own pointer `<root>/docs/system/` is plain `docs/system/`, and the paragraph that says where the
  root is checked out is left out.
- `epic.json` names the repositories of the map under the same names, each with its path and, as `about`, its area
  in the words of the map; where the file is missing, it is written from the map. A root that holds code of its own
  (the stand, the shared checks) names itself there, as `root` with the path `.`: an epic then changes that code
  through the root's own task and gate.
- `docs/acceptance.md` holds the criteria the system is accepted by, and each names the repositories that own its
  behaviour.

## 4. Check and hand over

Before the commit:

- every link and anchor resolves, and every document under `docs/` has its row in the pointer;
- every command named exists in `mise.toml` or the CI, or is a difference the report names; in a product with no
  code yet it is a task of the table of `rules-code.md`, which the skeleton builds;
- `t3.json` parses as strict JSON, and every `inventory.toml` as TOML;
- nothing in `<...>` is left;
- in the root of a system, `epic.json` and the map name the same repositories;
- in a repository of a system, the path the pointer gives for the root holds its `docs/system/rules.md`; where it
  does not yet, the report says that the root is to be set up first.

Commit the result as one change by the project's branch flow, in a system one in each repository. Report which rules
were left out and why, which rules of the project were kept, and what waits for the owner.
