# Code rules

These rules bind every change. A topic of [`rules/`](rules/) binds only the work its line `When:` names.
The agent map lists the topics.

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
- Follow the [release and migration policy](rules/releases.md) when retiring a path.

## Parts and boundaries

- The product is built of parts (<a crate, a package, a member of the workspace>), and each owns one area: no area
  belongs to two. The [development guide](development.md) maps the parts: each part and the area it owns.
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

An interface at an edge may have a single implementation: the one place where code is written before a second
case. Inside a part everything stays under [Less code](#less-code).

## The length of a file

- A file written by hand holds at most <500> lines: code, tests, documents, prompts and skills alike. A longer one
  is split by what it holds, a file per concern (a module, a fixture, a section a reader needs alone), never cut at
  a line count.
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
- The linters and formatters of the language run with <every rule they carry, not only the recommended set>: <rumdl
  for Markdown, Biome and fallow for TypeScript, ruff (`select = ["ALL"]`) and ty for Python, rustfmt and clippy for
  Rust, `terraform fmt` and `terraform validate` for Terraform>. A rule in the way is first a sign that the code
  went the wrong way: the code changes. A rule is switched off, or suppressed on a line, only where no code could
  satisfy it here (two rules that exclude each other, a rule for a framework the project lacks, a shape a tool
  demands). A rule switched off is an assumption, listed in `engineering/assumptions.md`. It carries its reason
  where it is switched off; a suppression on one line names the rule and the reason. A warning fails the gate.
  Fix existing diagnostics too.
  <The exception is advisory Vale style feedback. Review it in context. Keep errors and any stricter
  project checks blocking.>
- The linter denies what [Less code](#less-code) forbids and a tool can see: a not-implemented marker, a debug
  print left behind.
- A generated file is written by its tool and never edited by hand; the gate checks that it is fresh. It may be
  excluded from the hooks by its exact path. Hand-written files keep every check.

## Tools and dependencies

- For a missing command in a shell, use `mise exec -- COMMAND`. Limit long output while keeping the exit status
  with `set -o pipefail` and `head` or `tail`.
- mise manages the external runtimes and tools of development: each has its exact version in `mise.toml`
  (`mise use TOOL@X.Y.Z`). The packages of the language come from its own package manager. Keep mise out of the
  product's runtime.
- A version is stated once: a tool's in `mise.toml`, a package's in the manifest of its package manager. No
  document, script, test or check repeats it or checks the version of the tool it finds. A project starts with no
  `mise.lock`.
- What a build writes stays small: every worktree keeps its own, and nothing removes it. The build configuration
  keeps the debug info to what a backtrace needs and links the tests into as few binaries as the runner allows:
  <for Rust, `[profile.dev] debug = "line-tables-only"` and `[profile.dev.package."*"] debug = false`, and the
  integration tests of a crate as one binary, `tests/it/main.rs` with a module per file>. Every build is one the
  gate makes too: while you work, the [filtered test tasks](development.md#tasks). Another selection
  (<`cargo test -p`>, another feature set, profile or flags) is a second copy of the whole build.
- A dependency is at its latest release when added, by the package manager with no version given, and the lock file
  is in git. No update without a reason; an update is a commit of its own.

## Errors

- An error says in one line what failed and what its reader does next.
- An error is not swallowed: it is handled where something can be done about it, or it reaches the user. No empty
  handler, and no default value in place of a failure.

## Security

- Input is checked where it crosses a boundary of trust (a request, a file, the answer of an external tool), by the
  part that receives it. Inside that boundary data is trusted and not checked again.
- The gate checks the dependencies against the known vulnerabilities.
- No secret is written to source, a log, a report or a command line. Work with a credential follows the
  [secret rules](rules/secrets.md).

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
  required by the [release and migration policy](rules/releases.md).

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

## <Data for agents>

<For a product that builds agent prompts, select instructions by role, provider and task before sending them.
Keep only common rules in shared prompts. Check the assembled inputs, including inherited context, to verify
that each agent and subagent receives its own instructions and no other role's.>

<For data in a prompt, tool result or CLI response an agent reads, use TOON to save tokens.
Keep JSON behind an explicit flag for programs that parse it.>
