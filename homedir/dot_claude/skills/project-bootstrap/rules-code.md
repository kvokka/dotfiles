# Code rules

## Less code

- What a change made unneeded goes in the same change, and that matters more than writing the new code. A change
  that replaces or changes what the code does removes the old path, its helpers, types, settings, documents and
  tests, and every mention of them; so does a part kept only to feed the new one when the new one has what it needs.
  A feature is done when nothing of what it replaced is left.
- Less code doing the same work is reached by removing: code nothing calls, a test that checks what another test
  already checks, a test of the standard library or of a tool's own behaviour, a document about what no longer
  exists. What is still of use stays.
- Write only what the asked result needs. No stubs and no code "for later": no empty implementation, no
  not-implemented marker, no unused parameter, field, flag or extension point for a future feature, no
  generalization over a single case. The one exception is an interface at
  [a boundary of the product](#parts-and-boundaries).
- A defect of the existing code that you find on the way is fixed in the same change and named in the report. A
  repair is not work beyond the request; a new feature is.
- No mechanism without a use: every function, setting, dependency and exported name serves work that exists today.
  An operation enters an interface when a caller needs it.
- Before a new mechanism, check whether the platform, the framework or the vendor of a tool already has it.
- Use the current interfaces of the tools the project works with. A format or a method its vendor marks as legacy is
  used only on the owner's request.
- Follow the [release and migration policy](#release-and-migration-policy) when retiring a path.

## Release and migration policy

<For each release unit link the owner decision and record consumers, supported versions, persisted formats,
upgrade paths, deprecation conditions, migration and rollback tests, release authority and required checks.
Name any expressly disposable data and the boundary of that decision.>
A task need not mention a release for these constraints to apply. Preserve existing contracts when in doubt.

## Parts and boundaries

- The product is built of parts (<a crate, a package, a member of the workspace>), and each owns one area: no area
  belongs to two. `engineering/architecture.md` holds the map of the parts: each part and the area it owns.
- A boundary stands where the product has a real seam: the world outside it (a vendor, a tool, a transport, a
  store), a second way in (an API beside a CLI), a part released on its own. It stands nowhere else: a part has no
  layers inside, and is not split into parts because it grew: its files are, by [their length](#the-length-of-a-file).
- The core holds what the product does, and names no edge: no vendor, tool, transport or way in. What it needs
  from outside it declares as an interface, which an edge implements.
- This holds whatever the product is: a service, a CLI, a user interface. What several vendors may give (a second
  factor of login, payments, maps) is reached through one interface the product declares openly, with an adapter
  per vendor that answers in its terms. The code that uses it calls no vendor.
- The interfaces and the types that cross them are a part of their own, the contract. The edges and the test
  doubles depend on the contract and never on the core: each of them builds without it.
- A way in (an HTTP API, a CLI, an MCP server) is an edge over the one core. It translates its protocol and
  decides nothing.
- The core keeps mechanisms. Policy (when to retry, what to refuse) lives in the configuration.
- The concrete implementations are named where the product is assembled and nowhere else, in one table. A new
  implementation is a new part and one row there.
- A part needs nothing of the repository around it but the dependencies it declares, and has its own README and
  tests: moving it to a repository of its own changes only how it is declared.
- The gate checks the boundaries; they are not kept by agreement: which part may depend on which, that the core
  names no edge, that no exported name and no dependency is unused. An operation one part must own (starting a
  process, the network, the clock) is denied by the linter everywhere else.
- Each interface has one suite of contract tests, which every implementation of it passes.
- An edge has a test double only where [the test rules](rules-tests.md#how-tests-are-written) give it one. The test
  doubles are a part of their own, which is not shipped.
- The product skeleton builds the thinnest path through every part. Extend the existing gate and CI with
  its acceptance test before any part grows.
- A task names the part it changes. It is worked on with that part and the contract: the rest is not read for it.

This is more code at the start, and the one place where code is written before a second case: an interface at an
edge may have a single implementation. It buys that a part is understood and changed alone. Inside a part
everything stays under [Less code](#less-code).

## The length of a file

- A file written by hand holds at most 500 lines: code, tests, documents, prompts and skills alike. A longer one is
  split by what it holds, a file per concern (a module, a fixture, a section a reader needs alone), never cut at a
  line count.
- The gate checks it on every file git tracks. It leaves out only a file that has to stay one, each named in the
  check by its exact path with its reason beside it: a generated file, a specification a tool reads whole (an
  OpenAPI document), <the goal in `PRD.md`, which the owner reads as one>. Code written by hand has no exception,
  and no file is left out because it is long.

## Comments

A comment says why: the constraint or the reason for a choice that the code cannot show. It describes the
code as it is, and holds no history: no issue number, no version that fixed something, no "was" or "until".
History is in git.

## Checks

- A rule a script can check is checked by a script in the gate, not left to the review.
- A check or a test that has nothing to check fails and names what is missing: an absent fixture, tool or input, an
  empty report. It never skips and never passes.
- The linters and formatters of the language run with every rule they carry, not only the recommended set: <rumdl
  for Markdown, Biome and fallow for TypeScript, ruff (`select = ["ALL"]`) and ty for Python, rustfmt and clippy for
  Rust, `terraform fmt` and `terraform validate` for Terraform>. A rule in the way is first a sign that the code
  went the wrong way: the code changes. A rule is switched off, or suppressed on a line, only where no code could
  satisfy it here (two rules that exclude each other, a rule for a framework the project lacks, a shape a tool
  demands). That is an assumption, not a question: it is listed in `engineering/assumptions.md` for the owner
  to confirm, and the work goes on. A rule switched off carries its reason where it is switched off; a suppression
  on one line names the rule and the reason. A warning fails the gate. Fix existing diagnostics too.
  <The exception is advisory Vale style feedback. Review it in context. Keep errors and any stricter
  project checks blocking.>
- The linter denies what [Less code](#less-code) forbids and a tool can see: a not-implemented marker, a debug
  print left behind.
- A generated file is written by its tool and never edited by hand; the gate checks that it is fresh. It may be
  excluded from the hooks by its exact path. Hand-written files keep every check.

## Commit hooks

[prek](https://github.com/j178/prek) runs the hooks, from these files:

- `.pre-commit-config.yaml` is the git hook. It holds the guards, what must never enter a commit (secrets by
  gitleaks, private keys, large files, merge markers, <the check of the [secret store](#secret-store)>), and the
  fixers: the formatters of the language and the fixers of files (trailing whitespace, the end of a file). It
  starts from the owner's default set, <the hooks of `~/.config/pre-commit/pre-commit-config.yaml`>, with the
  project's own added to it.
- Include [conventional-pre-commit](https://github.com/compilerla/conventional-pre-commit) at `commit-msg`.
  Set `default_install_hook_types: [pre-commit, commit-msg]` so `prek install` installs both hooks.
  Use `default_stages: [pre-commit]` to keep file checks off the commit message.
- Every hook that fixes a file has `stage_fixed: true`: prek adds its fix to the commit being made, and the commit
  goes on. An agent does not spend its context on formatting. prek stages fixes only on a plain `git commit`:
  commit with `git add` and `git commit`, never `git commit -a` or `git commit <path>`.
- Commit hooks and the workflow's `ci-fix` step apply deterministic fixes. The latter stages only the
  tracked files it fixed, by explicit path, and fails on any tool or Git error. The loop commits those
  edits and reruns the fix step before full CI. Leave lint and formatting to these tools. The gate checks
  the final commit without editing it. A test's side effects never belong in a fix commit.
- The gate runs the `pre-commit` hooks over the whole repository with `prek run --all-files` in an isolated
  copy. Fail on any edits. Gitleaks scans staged changes at commit time and CI scans the history. No
  other task repeats a check of a hook.
- A hook that runs a tool of the system (`language: system`, or a hook repository that calls one, as hadolint's
  does) has that tool pinned in `mise.toml`: a machine without the owner's global tools, CI's, runs it too.
- A hook of the project's own (`repo: local`, `language: system`) calls its tool as `mise exec -- TOOL`, so the
  version `mise.toml` pins runs, not whatever the `PATH` of the caller of git holds.
- CI scans for secrets every commit a push or a pull request adds, merge resolutions and secrets removed by a later
  commit included. A history it cannot read whole fails the scan.

## Tools and dependencies

- For a missing command in a shell, use `mise exec -- COMMAND`. Limit long output while keeping the exit status
  with `set -o pipefail` and `head` or `tail`.
- mise manages the external runtimes and tools of development: each has its exact version in `mise.toml`
  (`mise use TOOL@X.Y.Z`). The packages of the language come from its own package manager.
- A version is stated once: a tool's in `mise.toml`, a package's in the manifest of its package manager. No
  document, script, test or check repeats it or checks the version of the tool it finds. A project starts with no
  `mise.lock`.
- Every check is a mise task, a list of plain commands. mise is a convenience of development, not a requirement of
  the product: the commands of a task run by hand as well. The tasks have the same names in every project:

  | Task | What it runs |
  |---|---|
  | `setup` | install locked dependencies and enable the [commit hooks](#commit-hooks), preserving existing checks |
  | `test:unit` | the unit tests by a filter, under [the budget](rules-tests.md#what-to-run-and-when) of the gate; without a filter it refuses: the whole suite runs in `ci` |
  | `test:acceptance` | the acceptance tests by a filter, under the budget of the gate; without a filter it refuses: the whole suite runs in `ci` |
  | `test:e2e` | the end-to-end tests, where the project has them, against a stand that is up; no part of `ci` |
  | `test:load` | the load tests, where the project has them; no part of `ci` |
  | `ci:fix` | <apply deterministic lint fixes before the gate and stage only those edits> |
  | `lint` | the hooks over the whole repository and lint checks in read-only mode |
  | `build` | the build, where the project has one |
  | `docs:build` | <build the book from a clean checkout with the project's settings> |
  | `docs:check` | check prose with local Vale rules and verify local links and anchors, including rendered output after `docs:build` for a book |
  | `infra:bootstrap` | <where the product runs in a cloud:> the first apply of the infrastructure, by the owner's login and once: a local state, then moved into the bucket it made ([the bootstrap](bootstrap.md)) |
  | `ci` | the gate: `lint`, `build`, the unit tests and the whole acceptance suite, with every other check these rules give the gate; CI runs this same task |

- <`t3.json` gives the T3 workflows these tasks and repeats no command of theirs: its only `ci` script runs
  `mise run ci`, <`ci-fix` runs `mise run ci:fix`>, its script `setup`, marked `runOnWorktreeCreate`, is `mise run setup` for a new worktree, and
  where the project has end-to-end tests, its script `stack-e2e` is `mise run test:e2e --`.>
- Keep `ci:fix` outside the read-only gate. The gate is made of subtasks, `ci:CHECK`, one per check. It runs every one of them and reports every failure,
  not the first, and the whole stops at `CI_BUDGET_SECONDS` ([the budget](rules-tests.md#what-to-run-and-when)).
- The gate is everything that runs between two runs of work. It starts as the local `ci`. It may come to take in
  checks from outside that `ci` does not make: an application that reviews a pull request with agents of its own.
  What those report is feedback of the gate like the rest: the next run's work.
- `<engineering/development.md>` lists the toolchain and the tasks: what each checks, when it runs, how long it takes.
- What a build writes stays small: every worktree keeps its own, and nothing removes it. The build configuration
  keeps the debug info to what a backtrace needs and links the tests into as few binaries as the runner allows:
  <for Rust, `[profile.dev] debug = "line-tables-only"` and `[profile.dev.package."*"] debug = false`, and the
  integration tests of a crate as one binary, `tests/it/main.rs` with a module per file>. Every build is one the
  gate makes too: while you work, the tasks of the table with a filter. Another selection (<`cargo test -p`>,
  another feature set, profile or flags) is a second copy of the whole build.
- A dependency is at its latest release when added, by the package manager with no version given, and the lock file
  is in git. No update without a reason; an update is a commit of its own.

## CI

- What CI takes from outside (an action, an image) is pinned by a tag or a commit SHA, never by a branch.
- <For a public project:> CI builds what the project ships and runs, its images included. It runs on the forge's
  free runners, keeps the dependencies' build in a cache (<a dependency layer of its own, the `type=gha` layer
  cache>), and publishes to the forge's registry (<`ghcr.io/<owner>/<name>`>). An image for a stand or a test is
  built by the commit's SHA, only for the platform it runs on (<`linux/amd64`>), and only when a stand asks for
  it (<a push of the commit to a branch `stand/NAME`, which CI removes once the image is published>): no push
  of a work branch builds one. A release is built by its tag,
  for the whole matrix of platforms. Whatever deploys an image pulls it from there by its SHA or its digest and
  builds nothing itself. One image serves every environment: each gets its settings when it is deployed, never
  baked into the image. <For a private project, where it builds is the owner's instruction.>
- A workflow grants the least `permissions` it needs, every job has a `timeout-minutes`, and a new push cancels the
  run it supersedes (`concurrency` with `cancel-in-progress`).
- <Where CI reads the [secret store](#secret-store):> it decrypts by its OIDC identity and holds no secret of its
  own. Each value is registered as a mask before it reaches the environment of a step.
- <Where runners are shared:> only the workspace is fresh. A step that writes state outside it (a credential helper,
  the configuration of git or of a CLI) removes its own earlier entries first, and never writes a credential into
  the name of a key, where a newer entry cannot replace it.

## Errors

- An error says in one line what failed and what its reader does next.
- An error is not swallowed: it is handled where something can be done about it, or it reaches the user. No empty
  handler, and no default value in place of a failure.

## Security

- Input is checked where it crosses a boundary of trust (a request, a file, the answer of an external tool), by the
  part that receives it. Inside that boundary data is trusted and not checked again.
- The gate checks the dependencies against the known vulnerabilities.

## <Integrations>

<When the product calls tools or services it does not own:>

- A part declares the external tools it needs. One part owns each integration and holds all knowledge of that tool;
  the rest go through it.
- Read a tool's structured output with a parser, not by matching its text, and wait for the signal it gives, not for
  a timer.
- An update of such a tool is accepted by the tests of its contract, and the supported range in the documents widens
  only on that evidence.
- A step that creates something outside the repository (an issue, a pull request, a resource, a release) may run
  twice and makes nothing twice: it looks for what it made before it creates.
- The product checks its environment in one place (<the command `doctor`>): the tools it needs and the access it
  has. No other command asks whether a tool is installed: it calls the tool and passes its error on.

## <Interfaces between parts>

<When parts of the product exchange data (a service and its client, two services):>

- The part that serves an interface generates its description from the code and commits it; the gate fails when the
  description is stale. A format that one part writes and another reads is described by the part that receives and
  validates it.
- A consumer derives its types and clients from that description and never copies a shape by hand.
- An interface has a version from its first commit, stated in its description. Serve and read the versions
  required by the [release and migration policy](#release-and-migration-policy).

## <Configuration>

<When the product reads settings:>

- A setting has one home. A second file or source of settings needs the owner's decision.
- An unknown key is an error of loading that names the key. It is never ignored.

## <Persistent state>

<When the product keeps data from one version to the next:> a change to the shape of the stored data comes with its
migration, in the same change. Test each supported upgrade path with synthetic data in its source format.

## <Logs>

<When the product writes logs:> a log entry is one structured record in the shape of the OpenTelemetry log model:
a severity, a body that is the same text every time that line is written, and attributes for what varies (an id, a
count, an outcome). Nothing is interpolated into the body. An entry written inside a request carries its trace and
span ids, and an entry of a failure carries the exception. Every signal names its service, the version of it and
the environment it runs in. No secret is written to a log. Logs an agent reads reach it converted to TOON.

## <Secrets>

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
  key of a provider) it reads from a variable, `<engineering/development.md>` says where to get it, and the developer
  keeps it outside the repository (fnox is the default).>

## Secret store

<When the product runs in a cloud, the CI that deploys it included:>

- Every credential the deployed product and its automation need is a key in one store, encrypted with SOPS and
  committed in `<repository>` under `secrets/`. No secret lives in source or in the settings of a forge: no Actions
  secret and no Actions variable.
- The store is the first step of the skeleton: `.sops.yaml`, a directory per scope, `secrets/README.md`, the check
  of the store and the infrastructure code it stands on (the bucket of the state, a KMS key per scope, the identity
  CI is trusted by). The inventories come before it, with the credentials the owner named when the project
  started. Verify the store and each consumer's access as described in the bootstrap.
- CI applies the infrastructure, wherever it runs, by an identity of its own. A person's login applies it once: the
  owner's, before CI can. The closed list of [the bootstrap](bootstrap.md) says how, and everything not on
  it is code.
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
  line's instruction. Until then the gate fails and names the key and the instruction: the work waits for the
  owner, and no placeholder value is invented. For the first apply, give the owner the reviewed
  infrastructure commit with the inventory and setup guide while this failure is visible. Resume
  verification on the owner's encrypted-value commit. Merge only after the full gate passes.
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

## <Data for agents>

<When the product puts data into an agent's context (a prompt, a tool result, the reply of a CLI an agent reads):>
it is written as TOON, not JSON, for fewer tokens. JSON stays for programs that parse it, behind an explicit flag.

## <Releasing>

<A part released on its own (a package, a plugin) has its SemVer, a `CHANGELOG.md` and tags `<tag format>`.>

- Each change a user sees adds a note under `## Unreleased`: its effect and how to migrate.
- The version follows from the notes: patch for a compatible fix, minor for a compatible feature, major for an
  incompatible change. In 0.x an incompatible change bumps minor.
- The release commit sets the version and renames `## Unreleased` to it. The tested commit gets the tag.
- A release is checked the way a user gets it: installed from the published artifact.
- A published tag never moves: a correction is a new version.
