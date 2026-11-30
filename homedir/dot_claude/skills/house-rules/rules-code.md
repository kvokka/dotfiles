# Code rules

## Less code

- Write only what the asked result needs. No stubs and no code "for later": no empty implementation, no
  not-implemented marker, no unused parameter, field, flag or extension point for a future feature, no
  generalization over a single case.
- No mechanism without a use: every function, setting, dependency and exported name serves work that exists today.
  An operation enters an interface when a caller needs it.
- Before a new mechanism, check whether the platform, the framework or the vendor of a tool already has it.
- Use the current interfaces of the tools the project works with. A format or a method its vendor marks as legacy is
  used only on the owner's request.
- <While the owner holds that nobody depends on the product yet:> nothing is kept for compatibility. What is retired
  is removed whole, code and documents in one change, with no transition layer; a user who still writes the old form
  gets one line that names the new one.

## Checks

- A rule a script can check is checked by a script in the gate, not left to the review.
- The formatter and the linter of the project run with their defaults, and a warning fails the gate. Fix every
  diagnostic, those present before your work too.
- A generated file is written by its tool and never edited by hand; the gate checks that it is fresh. It may be
  excluded from the commit hooks by its exact path. Hand-written files keep every check.

## Tools and dependencies

- mise manages the external runtimes and tools of development: each has its exact version in `mise.toml`
  (`mise use <tool>@<x.y.z>`). The packages of the language come from its own package manager.
- Every check is a mise task, a list of plain commands. `mise run ci` is the gate, and CI runs that same task. mise is
  a convenience of development, not a requirement of the product: the commands of a task run by hand as well.
- `<docs/guide/development.md>` lists the toolchain and the tasks: what each checks, when it runs, how long it takes.
- A dependency is at its latest release when added, by the package manager with no version given, and the lock file
  is in git. No update without a reason; an update is a commit of its own.

## <Integrations>

<When the product calls tools or services it does not own:>

- A part declares the external tools it needs. One part owns each integration and holds all knowledge of that tool;
  the rest go through it.
- Read a tool's structured output with a parser, not by matching its text, and wait for the signal it gives, not for
  a timer.
- An update of such a tool is accepted by the tests of its contract, and the supported range in the documents widens
  only on that evidence.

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
