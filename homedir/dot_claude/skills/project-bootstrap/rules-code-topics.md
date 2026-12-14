# Code rules: the topics

Each section below becomes a file of its own, `engineering/rules/<name>.md`: the rules that bind only work of one
kind. Its line `When:` says which work, in the project's words. The agent map lists each topic by that line, and
a session opens only the topics that apply. A topic whose condition in `<...>` the project does not meet is left
out, and a topic of the project's own goes into a file of its own the same way, with its `When:` line.

## `hooks.md`

```markdown
# Commit hooks and fixes

When: work on a commit hook, a formatter, a fixer or the `ci-fix` script.

[prek](https://github.com/j178/prek) runs the hooks, from these files:

- `.pre-commit-config.yaml` is the git hook. It holds the guards, what must never enter a commit (secrets by
  gitleaks, private keys, large files, merge markers, <the check of the [secret store](secret-store.md)>), and
  the fixers: the formatters of the language and the fixers of files (trailing whitespace, the end of a file). It
  starts from the owner's default set, <the hooks of `~/.config/pre-commit/pre-commit-config.yaml`>, with the
  project's own added to it.
- Include [conventional-pre-commit](https://github.com/compilerla/conventional-pre-commit) at `commit-msg`.
  Set `default_install_hook_types: [pre-commit, commit-msg]` so `prek install` installs both hooks.
  Use `default_stages: [pre-commit]` to keep file checks off the commit message.
- Every hook that fixes a file has `stage_fixed: true`: prek adds its fix to the commit being made, and the commit
  goes on. prek stages a fix only on a plain `git commit`, never on `git commit -a` or `git commit <path>`.
- <The `ci-fix` script of `t3.json` applies the same fixes to a commit already made. On a clean tree it runs only
  pinned deterministic fixers, stages only the tracked files they fixed, by explicit path, and fails on any tool
  or Git error. It runs no test and no generator, and it neither commits nor pushes.>
- Leave lint and formatting to these tools. Where a tool both fixes and reports, the fixer uses its fix-only
  mode. The gate checks the commit without editing it. A test's side effects never belong in a fix commit.
- The gate runs the `pre-commit` hooks over the whole repository with `prek run --all-files` in an isolated
  copy. Fail on any edits. No other task repeats a check of a hook.
- Gitleaks scans staged changes at commit time. CI scans every commit a push or a pull request adds, merge
  resolutions and secrets removed by a later commit included. A history it cannot read whole fails the scan.
- A hook that runs a tool of the system (`language: system`, or a hook repository that calls one, as hadolint's
  does) has that tool pinned in `mise.toml`: a machine without the owner's global tools, CI's, runs it too.
- A hook of the project's own (`repo: local`, `language: system`) calls its tool as `mise exec -- TOOL`, so the
  version `mise.toml` pins runs, not whatever the `PATH` of the caller of git holds.
```

## `ci.md`

```markdown
# The gate and CI

When: work on the gate, a task it runs, a CI workflow, or an image CI builds or publishes.

- The gate is the script `ci` of `t3.json`: <`mise run ci`>. It includes lint, the build, the complete unit and
  acceptance suites and every other required check. Hosted CI runs that same gate.
- Make each check a mise task of plain commands that can also run directly, and a subtask of the gate
  (`ci:CHECK`). The gate reports every failure within the [time limit](../development.md#time-limits). Document
  the [commands](../development.md#tasks) once, beside links to their definitions.
- The gate changes no tracked file and not the index. A formatter without a check mode runs in a disposable copy.
  Automatic fixes stay in the [hooks and the fixer](hooks.md).
- <Have `t3.json` call the tasks for repeatable worktree setup, the gate, automatic fixes and end-to-end tests
  where applicable. Pass the selected test names through unchanged.>
- The gate may come to take in checks the local `ci` does not make (an application that reviews a pull request
  with agents of its own). What those report is fixed like any other failure of the gate.
- What CI takes from outside (an action, an image) is pinned by a tag or a commit SHA, never by a branch.
- <For a public project:> CI builds what the project ships and runs, its images included. It runs on the forge's
  free runners, keeps the dependencies' build in a cache (<a dependency layer of its own, the `type=gha` layer
  cache>), and publishes to the forge's registry (<`ghcr.io/<owner>/<name>`>). An image for a stand or a test is
  built by the commit's SHA, only for the platform it runs on (<`linux/amd64`>), and only when a stand asks for
  it (<a push of the commit to a branch `stand/NAME`, which CI removes once the image is published>): no push
  of a work branch builds one. A release is built by its tag, for the whole matrix of platforms. Whatever deploys
  an image pulls it from there by its SHA or its digest and builds nothing itself. One image serves every
  environment: each gets its settings when it is deployed, never baked into the image. <For a private project,
  where it builds is the owner's instruction.>
- A workflow grants the least `permissions` it needs, every job has a `timeout-minutes`, and a new push cancels the
  run it supersedes (`concurrency` with `cancel-in-progress`).
- <Where CI reads the [secret store](secret-store.md):> it decrypts by its OIDC identity and holds no secret of
  its own. Each value is registered as a mask before it reaches the environment of a step.
- <Where runners are shared:> only the workspace is fresh. A step that writes state outside it (a credential helper,
  the configuration of git or of a CLI) removes its own earlier entries first, and never writes a credential into
  the name of a key, where a newer entry cannot replace it.
```

## `releases.md`

```markdown
# Releases and migrations

When: work that changes or retires what a consumer of a release relies on, or that makes a release.

What a consumer relies on is a behaviour, an interface, a stored format or an upgrade path. A task need not
mention a release for these constraints to apply. Preserve existing contracts when in doubt.

<For each release unit link the owner decision and record consumers, supported versions, persisted formats,
upgrade paths, deprecation conditions, migration and rollback tests, release authority and required checks.
Name any expressly disposable data and the boundary of that decision.>

<A part released on its own (a package, a plugin) has its SemVer, a `CHANGELOG.md` and tags `<tag format>`.>

- Each change a user sees adds a note under `## Unreleased`: its effect and how to migrate.
- The version follows from the notes: patch for a compatible fix, minor for a compatible feature, major for an
  incompatible change. In 0.x an incompatible change bumps minor.
- The release commit sets the version and renames `## Unreleased` to it. The tested commit gets the tag.
- A release is checked the way a user gets it: installed from the published artifact.
- A published tag never moves: a correction is a new version.
```

## `secrets.md`

```markdown
# Secrets

When: work that adds, reads, passes on or rotates a credential, or that needs more access.

<When the product needs credentials:>

- A secret is a value that opens something beyond a developer's machine. A value of local development (the password
  of a local database, a key a test double accepts) opens nothing and is no secret: it is plain text in the
  repository, named as a value of development.
- What grants nothing by itself is no secret either (the id of an application, the name of an organization, the
  public key of a recipient, the name of a KMS key): it stays in the code, where a reviewer reads it in a diff.
- No secret is made where an identity will do. Where a platform proves who calls (OIDC, workload identity), the
  access is granted to that identity and no key is created. <The gate checks that no key of a service account
  exists.>
- A credential has one use: the identity of a service is not borrowed by CI or by another service.
- The name of a secret is the environment variable its consumer reads, everywhere: in the store, in a secret
  manager, in the code. No table maps one name to another.
- A secret reaches a command through its environment or through a file removed when the command exits, never as an
  argument: the arguments of a process are readable on its machine, and the output of a run may be published.
- Nothing of a secret is shown: not in a log, a report, an evidence or a command quoted, and not the prefix, the
  length or a digest of it. No command prints a whole environment. A child process gets the credentials it is given
  by name, not the environment of its parent.
- An access that is refused is not widened to make the command pass. The report names who called and which right is
  missing, and the request for it goes to whoever gave the task.
- A secret that leaked is replaced at its provider. Removing it from the repository or encrypting it again does not
  protect what was already read.
- <A product that runs on a developer's machine only keeps no store: what it needs of a developer's own account (the
  key of a provider) it reads from a variable, [the development guide](../development.md) says where to get it,
  and the developer keeps it outside the repository (fnox is the default).>
- <The deployed product keeps its credentials in the [secret store](secret-store.md).>
```

## `secret-store.md`

```markdown
# The secret store

When: work on the encrypted store under `secrets/`, its inventory or check, or the code that carries its values.

<When the product runs in a cloud, the CI that deploys it included:>

- Every credential the deployed product and its automation need is a key in one store, encrypted with SOPS and
  committed in `<repository>` under `secrets/`. No secret lives in source or in the settings of a forge: no Actions
  secret and no Actions variable.
- The store is the first step of the skeleton: `.sops.yaml`, a directory per scope, `secrets/README.md`, the check
  of the store and the infrastructure code it stands on (the bucket of the state, a KMS key per scope, the identity
  CI is trusted by). The inventories come before it, with the credentials the owner named when the project
  started.
- CI applies the infrastructure, wherever it runs, by an identity of its own. What the owner does by hand before
  CI can is the closed list of [the setup guide](../../docs/how-to/bootstrap.md). Everything not on it is code.
- A directory is a scope. `.sops.yaml` encrypts it to that scope's KMS key and to the owner's two age recipients
  (the working key and the offline reserve), so the store is read without the cloud too. A right to decrypt is
  granted on one scope's key, never on all.
- A file holds one consumer's values, one flat `NAME: value` line each. A value that spans lines travels in
  base64, so a value can be masked as a whole. A store file has no comments: SOPS encrypts them too.
- `secrets/README.md` describes the layout and is the runbook: reading, changing and rotating a value, adding a
  recipient. `secrets/SCOPE/inventory.toml` names for every key its file, its consumer, the root module that
  publishes it, where the owner takes the value and the command that puts it in, the date it was put and how long it
  may stand.
- The values are the owner's alone. The identity an agent works with holds no right to decrypt: no grant on a KMS
  key and no age identity on its machine. What decrypts is the environment the product runs in (CI by its OIDC
  identity, a runtime through the cloud's secret manager) and the owner. An agent runs no `sops` and changes no
  encrypted file of the store: the store is where the owner grants access, and an agent that reaches for it stops
  there.
- An agent adds the line of the inventory and the code that reads the key; the owner puts the value in by that
  line's instruction. Until then the gate fails and names the key and the instruction, and no placeholder value is
  invented.
- Each consumer decrypts for itself, and the check of the store needs no private key. It is a guard of the git hook:
  every value is encrypted, every key of the store has its line in the inventory, each file is encrypted to exactly
  the recipients `.sops.yaml` declares, no decrypted copy lies in the tree. It warns 30 days before a value must be
  rotated and fails after. A line of the inventory whose value is not in yet is the gate's to fail on, not the
  guard's: the line is committed before the owner can follow it. Whether a value is right is a question to the
  owner.
- A value is checked for its form before it is delivered. The refusal names the key, the file, what the value has to
  be, the command that makes it and the command that puts it in the store, and nothing of the value itself. These
  checks have unit tests: what a deployment refuses is shown without one.
- Infrastructure code carries a value and never keeps it: it comes in through an ephemeral variable and leaves
  through a write-only attribute, so the state and the plans hold none. A wiring that would keep it is wrong.
- A runtime that cannot decrypt reads a copy in the cloud's secret manager: one root module mirrors a file, one
  secret per key, named after the key. A rotation is visible in the plan.
- A leaked identity that decrypts the store means every credential the store holds is replaced at its provider: git
  keeps the old ciphertext.
```
