# System rules: the topics

Each section below becomes a file of its own in the root, `engineering/system/rules/<name>.md`: the rules that
bind only work of one kind. Its line `When:` says which work, in the system's words, complete on one line
starting in column one. A topic whose condition in `<...>` the system does not meet is left out, and a topic of
the system's own goes into a file of its own the same way, with its `When:` line.

## `boundaries.md`

```markdown
# Boundaries and the root

When: work that plans or splits tasks across repositories, moves a subject between them, adds a repository or changes what the root holds.

- A change that would give one subject to two repositories waits until the boundary is settled.
- A new repository needs a boundary of its own: its own people, its own rhythm of releases, its own requirements of
  security, its own runtime or scale. A subject that only grew large stays where it is.
- What two or more repositories need becomes a part of the system of its own. <The setup of telemetry is the
  example: one package, which every service calls.>
- Two things bring a part out: the same thing written in several places, and a component that carries a complexity
  which is not its subject. Often it is both. An extraction is measured by what stays behind: the components it was
  taken from are simpler after it.
- The boundary is one of responsibility, and it is settled before the place. A module of its own inside a
  repository is often enough.
- The root composes the system: it names the repositories and holds what they share (the rules, the map, the
  design, the roadmap, the shared checks). It holds only what two or more repositories need. What one repository
  needs lives in that repository.
- <The current plan is in `engineering/roadmap.md`; completed work leaves it. Owner decisions are recorded in
  `engineering/decisions.md`, and the plan links to them. A direction stays only while it applies.>
- A defect of a service found from the root becomes a task in the repository that owns it, not a fix from the root.
- <A new system starts in the root. The first step of its skeleton is the root's: the commands of the stand, the
  shared checks, what a service provides to be started. Each repository builds its thinnest path on that.>
- <Changes to the root's own code or manual go through its task and gate as `root` in `epic.json`.>
```

## `checks.md`

```markdown
# Shared checks

When: work on a check, a CI workflow or a commit hook that more than one repository runs.

- A check that has to give the same answer in several repositories lives once, in the root. Each repository calls
  it there and holds no copy, and no workflow restates its rule.
- Keep each consumer's `sharedChecks` in the root's `epic.json` in sync with every shared input it uses.
- A member runs shared checks from `EPIC_ROOT`. Before and after each phase require a clean index and
  worktree including untracked files, with HEAD at `EPIC_ROOT_SHA`. A failed check invalidates the result.
  Never infer the root revision from the member's Git directory.
  In a Git hook run Git commands for the root in a subshell after `unset $(git rev-parse --local-env-vars)`
  so the member's index and worktree variables cannot redirect them.
- Queue hosted CI with the exact member and root SHAs. Publish the root commit first. Fetch it by SHA
  into a separate checkout and set the same variables. Fail on missing or mismatched inputs.
  Record both SHAs with the result. Never resolve a moving branch at job start.
- What differs between repositories is an input of the check. A call that gives none fails: it does not skip.
- A repository holds the workflows it runs and calls no workflow of another repository.
```

## `secrets.md`

```markdown
# Secrets and access

When: work that adds, reads or moves a secret, a credential or an identity, or that needs more access.

- <The system has one store of secrets, in `<repository>`: a repository adds its keys there and keeps no store of
  its own. The rules of the store are in that repository's `engineering/rules/secret-store.md`.>
- A credential a task needs is a task of the store's repository, for its structure: the line of the inventory, the
  mirror. The owner putting in its value is a question at the root, never a criterion of a task's acceptance.
- A new environment variable comes in one change with the code that reads it, in the repository of its consumer.
- CI reads another repository of the system by one read-only identity, through one shared action. The identity of a
  service is never that one.
- A request for more access is a question to the owner, unless the root's `engineering/decisions.md` already holds the owner's
  answer to it.
```

## `infrastructure.md`

```markdown
# Infrastructure

When: work on a resource the system runs on, or on the code that describes or applies it.

<When the system runs on resources of its own (a cloud, servers):>

- Infrastructure is code, and a layer of the system like any other: every resource is described in a repository and
  changed through it. Work on it is routine, given and done as tasks like the rest, not a one-off by hand.
- [The overview](../overview.md) says who owns the infrastructure and where it is applied from. A service owns the code
  of its own resources, in its repository. What the system shares is in `<the root | the infrastructure repository>`.
- It is applied from that one place by CI, wherever it runs, by an identity of its own: no person's login applies
  it, and nothing is changed in a console. What the owner does by hand before CI can apply is the closed list of
  `docs/how-to/bootstrap.md` in `<the root | the infrastructure repository>`.
- The gate checks the code without applying it: its format and its validity. Applying it is the step of the
  stand.
- It is built to move: the code alone brings the whole of it up on other hardware, at least at the same provider.
  Nothing it needs exists only in a console or on one machine.
- A secret the infrastructure code passes on stays out of its state and its plans. Its identities need no key: CI is
  trusted by the provider through OIDC, and no key of a service account exists.
- What assembles the system (an environment) names each service by a commit, never by a branch.
```

## `stand.md`

```markdown
# The stand

When: work on how the system is brought up whole, on its stand, or on what a service provides to be started there.

- The root owns the [stand](../../development.md#stand), the order of deployment and tests across
  repositories. Each member supplies its startup command, readiness check, dependencies and the
  image or executable for the exact revision the root gives it.
- Test each service's behaviour in its owning repository. For a requested cross-repository scenario,
  the root runs end-to-end tests against the assembled system. A service defect or misleading
  instruction found by QA goes back to the owning repository with the observation and evidence.
- <Name the infrastructure owner, the interfaces each service must expose to the root, and where
  the shared deployment configuration lives.>
```
