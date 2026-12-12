---
name: project-bootstrap
description: Bootstrap a repository or system with the owner's rules, a short agent map, a manual and a temporary product goal.
disable-model-invocation: true
---

# project-bootstrap

Write the minimum documents the project needs, using its existing facts and commands. These templates become the
project's own rules. Leave the bootstrap skill out of project documents. Preserve existing rules and active owner decisions.
Merge existing rules and ask the owner about conflicts. Move unique material to its destination before removing
superseded files and references. Keep decision identifiers, wording and links intact. Report any entries whose
status is unclear to the owner. Never reclassify them on your own.

| Template | Destination when applicable |
|---|---|
| [pointer.md](pointer.md) | `AGENTS.md`; `CLAUDE.md` imports it with `@AGENTS.md` |
| [rules-code.md](rules-code.md), [rules-tests.md](rules-tests.md), [rules-docs.md](rules-docs.md) | `engineering/rules-code.md`, `engineering/rules-tests.md`, `engineering/rules-docs.md` |
| [decisions.md](decisions.md), [assumptions.md](assumptions.md) | `engineering/decisions.md`, `engineering/assumptions.md` when needed |
| [bootstrap.md](bootstrap.md) | `docs/how-to/bootstrap.md` in the infrastructure repository of a cloud product |
| [rules-system.md](rules-system.md), [rules-system-topics.md](rules-system-topics.md) | `engineering/system/rules.md`, `engineering/system/rules/<topic>.md` in the system root |

## Read and ask

Read `AGENTS.md`, `CLAUDE.md`, their imports, existing decisions, documentation, code, tools and CI. Look for an
`epic.json` here or in a neighbouring checkout that names this repository. Bootstrap a system from its root,
using one set of answers for the root and all members. A member joining later gets its own run.

Ask in one round for facts you cannot establish. Offer what you found as defaults. Cover the product and report
languages, active owner decisions and terms, users and compatibility, repository boundaries, release units, gate
and time budgets, branch flow, protected directories and expensive runs. For a cloud product ask for the account,
infrastructure owner, public age recipients and the source of each credential for CI, deployment, services and
the stand. Give the owner the provider links and steps for anything only they can supply. Never request private keys.

## Write only what applies

Replace `<...>` in templates with project facts. Select applicable alternatives and remove unused sections,
rows and links, including links to optional files that do not exist. Leave command arguments like `FILTER` for
the reader. Keep the project's own commands. Change no toolchain, code or CI. Report differences from the rules
and record unresolved ones as assumptions.

- Keep `AGENTS.md` short. Map areas to their entry points and put details next to what they describe. Merge
  existing instructions before making `CLAUDE.md` import it. Keep contributor material in `engineering/`.
  Put lasting owner choices in `engineering/decisions.md`. Separate assumptions and open questions in
  `engineering/assumptions.md`. Create either record only when it has entries.
  Map parts and ownership only where the code or the owner establishes a boundary.
- For a new product, start with `PRD.md` in the root. Capture the owner's goal, audience, scope, exclusions and
  checkable outcomes. Mark guesses as assumptions. Use it as the program's `goal` until completion. For a
  project already under way, preserve the input of any unfinished program. Follow [the retirement rule](rules-docs.md#planning)
  when consolidating existing requirements. Never turn a plan into a manual of features that do not work yet.
- Set up `t3.json` as strict JSON. Its `scripts` array has a `ci` entry with the gate command, for example
  `{"name":"ci","command":"mise run ci"}`. Add a `setup` entry with `runOnWorktreeCreate: true` only for an
  existing checkout setup task. For a new product name the planned gate so the first skeleton task builds it.
- For a cloud product, put [the bootstrap](bootstrap.md) and `secrets/<scope>/inventory.toml` in the
  infrastructure repository. Use one scope per consumer and the [store fields](rules-code.md).
  The skeleton builds the store, infrastructure and `infra:bootstrap`. The owner supplies the first value.
  Require the store check and a smoke test of each consumer's decrypt rights without decrypting.

## The manual

Use `docs-writing` and [the project's documentation rules](rules-docs.md). Start with real reader tasks. Add
only the Diátaxis sections that have content. Keep shipped skills in `skills/`. Skip the manual and its tooling
when there is no user documentation.

- Delegate the prose to a native writer with `docs-writing` as [the rules](rules-docs.md#editing) describe.
- Use the samples in `~/.config/docs-writing/`. Copy `vale.ini` and `styles/Guide/{Condition,PlainWords}.yml`
  to the same relative paths in the project, merging any project vocabulary and checks. Verify with
  `vale --no-global --config=vale.ini docs`.
- For a book, adapt the sample `book.toml` at the repository root. Keep `docs` as the source and creation of
  missing pages off. Put the landing page `docs/index.md` first in `docs/SUMMARY.md`. Check relative links from
  each page and build with `mdbook build`. On Linux ARM64 use `github:rust-lang/mdBook@0.5` in mise.
- Only after the book is written and checked, offer projects using the named writer roles the option to commit
  an empty `.writer-guard` at the Git root. Add it only on opt-in. Keep an existing guard in force. It guards
  direct edits in supported clients. The role assignment applies regardless of the editing tool.

## A system of repositories

Only the root holds `engineering/system/`. Give `overview.md` a heading `The repositories` with each name and
area, infrastructure ownership and where it is applied from, then the shared terms. Keep `rules.md` short.
Split the applicable topics into `rules/<topic>.md`, each with a `When: <tasks it binds>` line. Epic supplies
the map and rules to every build session, and selected topics in full. Link shared rules from members.
In the root, use local paths and omit the sibling lookup.

Create or update `epic.json`. Write `repos` as a JSON object keyed by the repository names in the map.
Each key names the repository in plans and requests. Give it a relative `path` and its area as `about`.
Include `root` at `.` for the root's code, stand, checks or published manual.

```json
{
  "repos": {
    "root": { "path": ".", "about": "Shared checks and manual" },
    "worker": { "path": "../worker", "about": "Job execution" }
  }
}
```

The program's default plan is `engineering/roadmap.md`. Align an explicit `roadmap` and all references with
the project's chosen path.

## Check and hand over

Check links, anchors and manual navigation. Remove stale references and placeholders. Verify commands and
report discrepancies. Parse `t3.json` as JSON and inventories as TOML. Parse `epic.json` and compare the keys of
`repos` with the names in the system map. Resolve each path from the root and check the repository it names.
Make sure each member can find the root's `engineering/system/rules.md` from a worktree or report that the
root needs setup first. Report retained and omitted rules, open questions, owner steps and checks.
Commit by the project's branch flow, one change per repository.
