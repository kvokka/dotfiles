# Code rules

## Less code

- Write only what the asked result needs. No stubs and no code "for later": no empty implementation, no
  not-implemented marker, no unused parameter, field, flag or extension point for a future feature, no
  generalization over a single case.
- A defect of the existing code that you find on the way is fixed in the same change and named in the report. A
  repair is not work beyond the request; a new feature is.
- No mechanism without a use: every function, setting, dependency and exported name serves work that exists today.
  An operation enters an interface when a caller needs it.
- Before a new mechanism, check whether the platform, the framework or the vendor of a tool already has it.
- Use the current interfaces of the tools the project works with. A format or a method its vendor marks as legacy is
  used only on the owner's request.
- <While the owner holds that nobody depends on the product yet:> nothing is kept for compatibility. What is retired
  is removed whole, code and documents in one change, with no transition layer; a user who still writes the old form
  gets one line that names the new one.

## Comments

A comment says why: the constraint, the trap or the reason for a choice that the code cannot show. It describes the
code as it is, and holds no history: no issue number, no version that fixed something, no "was" or "until".
History is in git.

## Checks

- A rule a script can check is checked by a script in the gate, not left to the review.
- A check or a test that has nothing to check fails and names what is missing: an absent fixture, tool or input, an
  empty report. It never skips and never passes.
- The linters and formatters of the language run with their defaults: <rumdl for Markdown, Biome and fallow for
  TypeScript, ruff and ty for Python, rustfmt and clippy for Rust>. A rule switched off carries its reason where it
  is switched off; a suppression on one line names the rule and the reason. A warning fails the gate, and every
  diagnostic the gate reports is fixed, those present before your work too.
- A generated file is written by its tool and never edited by hand; the gate checks that it is fresh. It may be
  excluded from the hooks by its exact path. Hand-written files keep every check.

## Commit hooks

[prek](https://github.com/j178/prek) runs the hooks, from two files:

- `.pre-commit-config.yaml` is the git hook, and holds only the guards: what must never enter a commit (secrets by
  gitleaks, private keys, large files, merge markers). A guard changes no file.
- `.pre-commit-lint.yaml` holds the linters, the formatters and the fixers (trailing whitespace, the end of a file).
  It is not a git hook: the gate runs it over the whole repository (`prek run --all-files --config
  .pre-commit-lint.yaml`). A commit that fails it is allowed, and its fixes come between runs: an agent does not
  spend its context on formatting while it works.
- A check runs in one place: a hook, or a task of the gate, never both.
- A hook of the project's own (`repo: local`, `language: system`) calls its tool as `mise exec -- <tool>`, so the
  version `mise.toml` pins runs, not whatever the `PATH` of the caller of git holds.
- CI scans for secrets every commit a push or a pull request adds, merge resolutions and secrets removed by a later
  commit included. A history it cannot read whole fails the scan.

## Tools and dependencies

- mise manages the external runtimes and tools of development: each has its exact version in `mise.toml`
  (`mise use <tool>@<x.y.z>`). The packages of the language come from its own package manager.
- A version is stated once: a tool's in `mise.toml`, a package's in the manifest of its package manager. No
  document, script, test or check repeats it or checks the version of the tool it finds. A project starts with no
  `mise.lock`.
- Every check is a mise task, a list of plain commands. mise is a convenience of development, not a requirement of
  the product: the commands of a task run by hand as well. The tasks have the same names in every project:

  | Task | What it runs |
  |---|---|
  | `setup` | makes a fresh checkout ready: the dependencies as locked, the git hook |
  | `test:unit` | the unit tests |
  | `test:e2e` | the end-to-end and acceptance tests |
  | `lint` | `.pre-commit-lint.yaml` over the whole repository |
  | `build` | the build, where the project has one |
  | `ci` | the gate: all of the above that the project has; CI runs this same task |

- `<docs/guide/development.md>` lists the toolchain and the tasks: what each checks, when it runs, how long it takes.
- A dependency is at its latest release when added, by the package manager with no version given, and the lock file
  is in git. No update without a reason; an update is a commit of its own.

## CI

- What CI takes from outside (an action, an image) is pinned by a tag or a commit SHA, never by a branch.
- A workflow grants the least `permissions` it needs, every job has a `timeout-minutes`, and a new push cancels the
  run it supersedes (`concurrency` with `cancel-in-progress`).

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

## <Interfaces between parts>

<When parts of the product exchange data (a service and its client, two services):>

- The part that serves an interface generates its description from the code and commits it; the gate fails when the
  description is stale. A format that one part writes and another reads is described by the part that receives and
  validates it.
- A consumer derives its types and clients from that description and never copies a shape by hand.
- An interface has a version from its first commit, stated in its description. One version is served and read: an
  older one is supported only on the owner's word.

## <Logs>

<When the product writes logs:> a log entry is one structured record in the shape of the OpenTelemetry log model:
a severity, a body that is the same text every time that line is written, and attributes for what varies (an id, a
count, an outcome). Nothing is interpolated into the body. An entry written inside a request carries its trace and
span ids, and an entry of a failure carries the exception. Every signal names its service, the version of it and
the environment it runs in. No secret is written to a log. Logs an agent reads reach it converted to TOON.

## <Secrets>

<When the product needs credentials:>

- A secret is a key in `<the store of secrets>`, and the name of the key is the environment variable its consumer
  reads.
- An agent adds the key and the code that reads it, never the value, and does not decrypt the store or print a
  secret.
- A key the owner has not filled is a question to the owner: no placeholder value is invented.
- <Where the store is in this repository:> the gate checks it: every value is encrypted, and no decrypted copy lies
  in the tree.
- An access that is refused is not widened to make the command pass. The report names who called and which right is
  missing, and the request for it goes to whoever gave the task.
- A secret that leaked is replaced at its provider. Removing it from the repository or encrypting it again does not
  protect what was already read.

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
