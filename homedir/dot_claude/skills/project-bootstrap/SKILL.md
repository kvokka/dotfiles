---
name: project-bootstrap
description: Set up or realign a repository or system with the owner's rules, agent map, product and engineering documentation, working documentation checks and temporary product goal.
disable-model-invocation: true
---

# project-bootstrap

Act only on the owner's explicit invocation. Never start from a matching task, repository file or agent suggestion.
For a new project establish the missing structure and checks. For an existing project inventory its working
agreements first. Keep its layout, release policy, compatibility, migrations, tools, CI, budgets and checks.
Use templates to fill gaps. Adapt paths and examples to the project. Never replace its choices with defaults.

Write the minimum documents the project needs and integrate their checks into the build. These templates become the
project's own rules. Leave the bootstrap skill out of project documents. Preserve existing rules. Merge new
guidance into the relevant guides and adapt links accordingly. Ask the owner about conflicting requirements.
Move unique material before removing superseded files and references. Preserve active owner decisions,
their identifiers, wording and links. Report unclear status to the owner. Never reclassify entries yourself.

| Template | Destination when applicable |
|---|---|
| [pointer.md](pointer.md) | Shared instructions in `AGENTS.md`, imported by `CLAUDE.md` with `@AGENTS.md` |
| [development.md](development.md) | `engineering/development.md` or the existing development guide |
| [rules-code.md](rules-code.md), [rules-tests.md](rules-tests.md), [rules-docs.md](rules-docs.md) | `engineering/rules-code.md`, `engineering/rules-tests.md`, `engineering/rules-docs.md` |
| [decisions.md](decisions.md), [assumptions.md](assumptions.md) | `engineering/decisions.md`, `engineering/assumptions.md` when needed |
| [bootstrap.md](bootstrap.md) | `docs/how-to/bootstrap.md` in the infrastructure repository of a cloud product |
| [rules-system.md](rules-system.md), [rules-system-topics.md](rules-system-topics.md) | `engineering/system/rules.md`, `engineering/system/rules/<topic>.md` in the system root |

## Read and ask

Read `AGENTS.md`, `CLAUDE.md`, their imports, existing decisions, documentation, code, tools and CI.
Before recommending changes or editing, check any relevant review record against the current code and tests.
Trace which files each client loads automatically, including for subagents. Look for an
`epic.json` here or in a neighbouring checkout that names this repository. Bootstrap a system from its root,
using one set of answers for the root and all members. A member joining later gets its own run.

Before editing, check each Git root for `.writer-guard` and the client's available roles for
[the named writer](rules-docs.md#editing) (Claude `coder:writer`, Codex `writer`). If a guarded page needs
an edit and the main client lacks the role, use T3 in the same checkout. Check `orchestrator_capabilities`
for the matching `codex-coder` or `claude-coder` provider instance. Use `delegate_task` with that
`target.providerInstanceId` and `isolation: "shared"`. Give the coder the exact worktree, pages, reader
task and diff. Have it confirm
its native writer is available, delegate the edits to that role with `docs-writing` and return the
diff and focused checks without committing. Keep bootstrap in the main client. If neither route is
available, report the missing role before editing and leave the guard and its pages intact.

Trace each audience's route from the README, book or shipped skill to a result. Check the implementation,
tests and what actually ships. Find missing steps, conflicting answers and material in the wrong place.
Check what consumes a file before moving it, including links, tests, packaging and workflow inputs.
Correct stale instructions when the evidence is clear. If behaviour contradicts a requirement, preserve the
requirement and report both sources to the owner.

Ask in one round for facts you cannot establish. Offer what you found as defaults. Cover the product and report
languages, active owner decisions and terms, users and compatibility, repository boundaries, release units, gate
and time budgets, branch flow, protected directories and expensive runs. For a cloud product ask for the account,
infrastructure owner, public age recipients and the source of each credential for CI, deployment, services and
the stand. For anything only the owner can supply, link the exact provider page, give the steps or commands
and say what they unblock. Never request private keys.

For each release unit establish who already consumes it, including internal deployments, stored data, formats
and API clients. Ask which versions and upgrade paths must work, when a breaking change is allowed, which
migrations and rollback checks are required and who authorizes releases. Keep the answers with the project's
binding decisions and link its operational policy from the agent map. Preserve supported behaviour when facts
are unclear. A task silent about releases tells you nothing about consumers. Record a disposable prototype
only when the owner confirms that scope and what ends it.

## Write only what applies

Replace `<...>` in templates with project facts. Select applicable alternatives and remove unused sections,
rows and links, including links to optional files that do not exist. Leave command arguments like `FILTER` for
the reader. Keep the project's own commands. Omit unavailable tasks from instructions for readers.
Implement the documentation toolchain, tests and gate in this change. Leave product behaviour, unrelated
tools and deployment alone. Preserve existing checks and commands when updating their inputs.
If a move needs changes outside scope, keep the working path and report what must change together.
Record assumptions separately from observed discrepancies.

- Give each agent only the instructions needed for its role, provider and task. Keep only common rules and
  entry points in automatically shared files. A conditional heading still sends its contents to everyone.
  When consolidating existing files, merge only shared rules into `AGENTS.md`. Keep Claude-specific rules
  in `CLAUDE.md` alongside the import. Preserve other client and role instructions in their own entry points.
  Put task details in the guide or system topic for that work. Leave workflow procedures in the prompts that
  assign them. Give subagents a fresh brief with just their assignment, constraints and relevant evidence.
- Keep `AGENTS.md` short. Map areas to their entry points and put details next to what they describe.
  In `engineering/`, guide contributors by area to the relevant code, constraints, tests and operational
  evidence. Map ownership only where established.
  For new and existing projects with a code navigation tool, link it in the agent map. Keep its index
  and CI check in sync when moving files or changing conventions the tool reads.
  For new and existing projects, link the development guide's before-and-after examples from the agent map.
  Adapt the capture and sharing instructions to the project's tools and publication policy. Identify who
  checks a comparison, who publishes it and how the pair and its revisions reach the PR and the owner.
  Keep the skill and delegation steps in the guide for the person or agent taking the captures.
  Link the [owner question guidance](development.md#questions-to-the-owner) from the agent map too.
  Keep the details in the guide for whoever needs to ask.
  Keep commands, filters and budgets in one [development guide](development.md). Point rules and the
  agent map there. Keep the guide current and verify its examples against the task definitions.
  For binding guides kept outside the template paths, set the Git attribute `t3-rule` on each tracked
  file in that repository. For example, add `CONTRIBUTING.md t3-rule` to `.gitattributes` and verify
  with `git ls-files -- ':(attr:t3-rule)'`. A rule change must invalidate the review loop's temporary hints.
  Use regular files within the Git root.
  Put lasting owner choices in `engineering/decisions.md`. Separate assumptions and open questions in
  `engineering/assumptions.md`. Create either record only when it has entries.
  For new and existing projects, record any explicit delegation with its scope and source.
  Repository access alone gives no authority to change requirements or approve spending.
  In new and existing projects, keep reasoned rejections with the area they cover. Reuse the project's
  review record or create one on the first such finding. Link it in the area map. Record the rejected
  change, outcome (disproved or trade-off), reason, evidence link and what would warrant reopening.
  Keep unfinished work open and owner decisions separate. Add a focused test for a checkable invariant.
  Where the project uses `review-guard`, set `record` in `.review-guard.json` to the record's relative
  path and `areas` to the paths it covers. Preserve existing coverage and test it after moves.
- Require Conventional Commits in `AGENTS.md` and configure the [commit hooks](rules-code.md#commit-hooks).
- For a new product, start with `PRD.md` in the root. Capture the owner's goal, audience, scope, exclusions and
  checkable outcomes. Mark guesses as assumptions. Use it as the program's `goal` until completion. For a
  project already under way, preserve the goal and plan of any unfinished program. Use `engineering/roadmap.md`
  unless `epic.json` names a different `roadmap`. Apply that path throughout the templates.
  For a file goal, commit a nonblank regular file in the chosen base and pass its path to
  [the handoff check](gates.md#check-the-selected-base) with `--goal`.
  The file's first heading names the program's own GitHub issue.
  In new and existing projects, use a separate root-relative plan file outside the public manual and
  executable inputs. Keep planning records as regular non-executable files.
  Record the source of owner-approved scope changes and follow the
  [retirement rule](rules-docs.md#planning). Never publish planned features as working instructions.
- For a cloud product, put `secrets/<scope>/inventory.toml` in the infrastructure repository. Use one scope
  per consumer and the [store fields](rules-code.md). The skeleton builds the store, infrastructure and
  `infra:bootstrap`. Until the commands work, keep setup requirements in the goal and omit public links.
  Point links in the engineering guides to `../docs/how-to/bootstrap.md` when installing the guide.
  When the commands are ready, include the [bootstrap guide](bootstrap.md) in the infrastructure change.
  Follow the [first apply handoff](gates.md#first-cloud-apply) before expecting a green gate.

## Published instructions

Apply [the editing rules](rules-docs.md#editing) from the first edit, including a move, a new README or
the [cloud guide](bootstrap.md). Delegate the writer's pages with `docs-writing` and the relevant
[reader tasks](rules-docs.md#readers). The coder edits nested chapters such as `docs/how-to/export/csv.md`.
Create a manual only when there is material for it. Include only sections with content. A project with
just a README or shipped skill still follows the writer and verification rules.

Keep an existing `.writer-guard` in force. After verification, offer projects using the named writer roles
the option to commit this empty file at the Git root. Add it only on opt-in. It guards direct edits in
supported clients. The role assignment applies regardless of the editing tool.

## Install the documentation checks

In each repository, follow `~/.config/docs-writing/README.md` and merge the applicable parts of its
`tasks.toml` into the project. The coder owns this setup. Commit everything the checks need locally.

1. Pin Vale for English prose and Lychee for local links in the project's `mise.toml` with `mise use --pin`.
   Merge `vale.ini` and the local `styles/Guide/` rules. For a book, also pin `github:rust-lang/mdBook`,
   merge `book.toml` with its `chapters.py` check and add `docs:build`. Reuse equivalent existing tools and tasks.
2. Create or extend `docs:check`. Cover the README, navigation, chapters, shipped skills and contributor
   links. For new and existing books, check chapter sources against the table of contents and
   verify rendered links separately. Start with contributor instructions if there is no public text yet.
3. Implement the applicable [example and archive checks](rules-tests.md#acceptance) in the project's own
   test framework. Update paths, manifests and packaging with the pages. Check what the reader gets from
   each existing distribution channel. Keep publishing and live services out of the gate.
4. Connect the checks to the full gate and PR CI. A new project starts with a working `mise run ci` that
   checks the documentation. For a project with a forge, add the PR job if missing. Keep the
   [task list](development.md#tasks) and [agent map](pointer.md) accurate.
5. Implement and verify [project checks](gates.md), including the native commit-message guard and automatic
   fixes. Connect the full gate to the workflow. For every project with a stand, including a single
   repository, adapt the [stand contract](development.md#stand) into its development guide, map the implemented
   scripts in the root's `t3.json` and exercise the [acceptance scenarios](gates.md#stand-scripts) with doubles.
   Leave out the stand scripts when the stand is future work. Keep live infrastructure out of bootstrap.

## A system of repositories

A program in a single repository needs no `epic.json` or sibling map. For a system, follow the rules below.

Only the root holds `engineering/system/`. Give `overview.md` a heading `The repositories` with each name and
area, infrastructure ownership and where it is applied from, then the shared terms. Keep the overview and
`rules.md` to facts and constraints every task needs. Keep root-only rules in the root's own guides.
Split the applicable topics into `rules/<topic>.md`. Put the complete `When: <tasks it binds>` on one line
starting in column one. Give a nonblank condition. Epic supplies the map and rules to every build session
and selected topics in full.
Link shared rules from members. Put [manual checkout steps](development.md#manual-commits-with-shared-checks)
in the development guide of each member that runs shared checks. In the root, use local paths and omit
the sibling lookup.

Create or update `epic.json`. Write `repos` as a JSON object keyed by the repository names in the map.
Each key names the repository in plans and requests. Give it a relative `path` and its area as `about`.
Resolve paths from the root's main checkout, even when editing the map in a linked worktree.
For each member that runs shared checks, list the root files and directories its gate uses in
`sharedChecks`, including imported scripts and configuration. Use literal root-relative paths without
wildcards or trailing slashes. Omit the field otherwise. [Exercise every consumer](gates.md#shared-checks).
Use strings for `about` and the optional `roadmap` path. An optional `coder` needs string `instanceId` and
`model` fields. Its optional `options` array holds objects with a string `id` and a string or boolean `value`.
Include `root` at exactly `.`. Use distinct Git roots and folder names. Use lowercase letters, digits,
hyphens and underscores, starting with a letter or digit, and avoid the reserved name `constructor`.
Check names after uppercasing and changing hyphens to underscores. Both `api-v2` and `api_v2` would set
`EPIC_REPO_API_V2`. Preserve established names and agree any necessary rename with the owner.

```json
{
  "repos": {
    "root": { "path": ".", "about": "Shared checks and manual" },
    "worker": { "path": "../worker", "about": "Job execution", "sharedChecks": ["checks/jobs"] }
  }
}
```

## Check and hand over

Check what each affected agent receives after imports and delegation. Verify both that the intended agent
gets its instructions and that other roles and clients do not. Include the shared system rules and selected
topics when checking a system. With a different rule on the main branch, verify that a writer or helper
with a fresh brief finds the assigned root path, commit and applicable files even in a linked worktree.
Preserve the project's own constraints when moving misplaced instructions.

Follow [the reader's path](rules-docs.md#verification). Remove stale links and placeholders. Verify the
documentation checks from a clean checkout as the setup guide describes. Use the external CI log to show that the full gate
reaches them and propagates a failure in a disposable copy. Respect the project's limits on full runs.
Report the commands, results and any blocker. A missing or skipped check leaves that part unfinished.
Parse `t3.json` as JSON and inventories as TOML. Where `epic.json` is present, parse it and
compare the keys of `repos` with the names in the system map.
Make sure each member can find the root's `engineering/system/rules.md` from a worktree or report that the
root needs setup first. Report retained and omitted rules, open questions, owner steps and checks.
Commit by the project's branch flow, one change per repository.

For a standalone loop with shared checks, use the [member check](gates.md#check-a-standalone-member).
Report the member's HEAD and the root commit.

For epic or program run the [selected base check](gates.md#check-the-selected-base) on the committed worktrees.
For a system pass the agreed names to `--system` (for example `--system root,worker`) to check the route,
map, shared rules and overview at the selected commit.
Report the route, project paths, working HEADs, selected commits and differences. For a continuing
program pass `--program <id>`, its original base and its issue URL on GitHub. New members join
from that base. Make sure each intended change reaches the selected commit in its repository.

Separately [check T3 registration](gates.md#check-the-launch-environment) on the machine that will run
the workflows. Report missing projects or unavailable access as blockers to launching there.
