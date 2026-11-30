# Code rules

## Less code

- Write only what the asked result needs. No stubs and no code "for later": no empty implementations, `todo!`,
  `NotImplementedError` or the like, no unused parameters, fields, flags or extension points for future features, no
  generalization over a single case.
- No mechanism without a use: every function serves real work that exists today.
- Before a new mechanism, check whether the platform, the framework or the vendor of a tool already has it.
- <Before the first release only:> nothing is kept for compatibility: a retired config key is an error in one line
  that says where it is written now; a design that turns out to be a placeholder is replaced whole, its code and docs
  cut in the same change, with no transition layer.
- The linter runs with its default thresholds and warnings denied (`<lint command>`). Fix every diagnostic, including
  those already present when the work began.

## Measurements

Any measurement (time, memory, size, count, share), wherever it appears (docs, a report, a comment on a threshold in
code), carries a visible date, a visible version or short sha of what was measured, and an invisible comment beside it,
in one format for the whole project:

```text
<!-- MEASURE id=<slug> date=<YYYY-MM-DD> ver=<version or sha> env=<OS and stand> src=<where from> note="<conditions; what to measure again>" -->
```

In code the same marker stands in the language's comment syntax. A measurement with no marker is for the review to
catch.

## Dependencies and tools

- Everything is at its latest release when added, and pinned: the package manager adds it without a version, the lock
  file is in git; tools have exact versions in `<tool manifest>`. No update without a reason; an update is a commit of
  its own.
- Dependencies have licenses compatible with the project's (`<license check>`).
- User documentation gives the dependency versions the project verified and the configuration needed to run it.
  Claim support for later versions only when the compatibility checks cover them. Keep developer-machine inventory,
  local installations and private settings out of public examples.
- Generated files owned by another tool can be excluded from the pre-commit hooks by their exact paths, and are
  validated with the tool that writes them. Hand-written configuration and source keep every check.

## Repository

The git rules are in `CLAUDE.md`.

- <Public:> no research reports and no name of another private project of the owner.
- Commit messages follow `<convention>`. Temporary logs of the work are not committed.
- Each of `experiments/*`, `demos/*`, `examples/*` has a short README: what is there and why.
- A cheap experiment comes before the code that leans on it. Its result is recorded in `<experiments doc>` with
  `MEASURE` markers, and the code of a recorded experiment is deleted.

## Releasing

A released part (a package, a plugin, an addon) has its own SemVer, a `CHANGELOG.md` and tags `<tag format>`.

1. Each user-visible change adds a note under `## Unreleased`: its effect on users and how to migrate.
2. The next version follows from those notes: patch for a compatible fix, minor for a compatible feature, major for an
   incompatible change of configuration, behaviour or requirements. In 0.x an incompatible change bumps minor and
   documents the migration.
3. The release commit sets the version in the manifest, renames `## Unreleased` to that version and updates the
   install example.
4. The tested commit gets an annotated tag. A published tag never moves: a correction is a new version. A part that
   moves keeps its old tags reachable at the old place.
