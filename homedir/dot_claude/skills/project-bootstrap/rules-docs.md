# Documentation rules

## What `docs/` holds

| Document | What is in it |
|---|---|
| `docs/overview.md` | one page: what the project is, what shapes it, the glossary, what it leaves out and why |
| `docs/architecture.md` | the parts of the product: the area each owns, which depends on which, the path of a request through them |
| `docs/acceptance.md` | the criteria the product is accepted by, numbered, each with the check that shows it |
| the guides and references | how to use the product, how it works inside |
| `docs/agents/` | the rules of work on the repository |

- `docs/` says how the product works now, in the present tense. It holds no history: no "was", no "since", no
  number of an issue, an iteration or a commit. History is in git, in the changelog and in the record of
  experiments<, and a program's in its roadmap>.
- A document names nothing by the label of a plan ("D8", "Q3", "phase 2"): the plan goes, and the label points at
  nothing. A statement that needs its source links to it.
- Behaviour that changes is changed in `docs/` in the same commit.
- A fact is written in one place, next to what it describes; every other document links to it and does not retell it.
- A document is written so that an update edits only the line it changes: no sentence that restates what a list or
  a table beside it already says.
- A document, a comment or a prompt carries no label of the state it describes: no version or tag of the thing it
  documents ("the code, version 10", "as of v2"), no count of the items it goes on to list ("three options:", "the
  four hooks"). The text says what is there now: the version is in the code and the count is the list. A label of
  this kind tells a reader nothing and is one more place to edit with every change, which no search finds. A
  version is named only where behaviour depends on it (a tool whose older release lacks what the project uses), at
  the one place that enforces it, and beside [a measured number](#measurements), which is true of that version alone.
- An edit does not weaken a statement because that was easier: a statement goes when the behaviour went, and "must"
  does not become "may".
- A guarantee a document states names the test that shows it, or says that none does yet.
- What the project leaves out is listed in the overview with the reason, and is absent from the code altogether.
  A roadmap is a hint, not a list of work.
- The `README.md` at the top of the repository is held to the same rules: what it says the product does, the
  product does now. It says what the product is, shows one use that works, and links to `docs/overview.md` for the
  rest: it retells no document.
- User documentation gives the versions the project verified. Later versions are claimed only when a check covers
  them. Examples, logs and fixtures are portable: no inventory of a developer's machine, no private settings.

## Documents an agent reads

- `CLAUDE.md` holds what changes a decision in any task, and the map of the documents: a row for each, with when to
  read it in the words a task would use. A file name alone is no reason to open a file. Detail lives in the
  document next to what it describes.
- A document gets its row in the change that brings it, and loses it in the change that removes it. The map is in
  `CLAUDE.md` alone, the file every session starts with: no index file in `docs/`, and no table of the documents in
  another document.
- A document opens with one line that says what is in it.
- An answer a reader would open a document for by itself has a heading of its own. The heading names it by the
  project's term and, where it has one, by the literal name of its command, setting or error: the outline
  (`grep -n '^##'`) is what a reader searches first. A heading for each such answer, not for each paragraph.
- A document an agent reads holds rules and what the project is, not what a session ran into while it worked (a
  command a tool refused, a check that failed for a reason outside the task). A list of such findings is read by
  every session after and looked through by none: it only grows. What the code cannot show at the place it bites is
  [a comment](rules-code.md#comments) there. A trap of the tools is told in the session's report<: in a review
  loop as `til` of its result, and the loop shows the next sessions the traps that repeat>.
- A rule stays with its exception, and a term with its definition. A document is split where a reader needs one
  part without the other, and holds at most 500 lines as code does: [the length of a
  file](rules-code.md#the-length-of-a-file) names the exceptions.

## The project's words

- The glossary in `docs/overview.md` holds the project's terms. Identifiers, documents, the texts of the CLI and of
  errors, and commit messages use a term in exactly its meaning there.
- One thing has one name: no synonyms, and no second meaning for a word that is taken.
- A new concept gets its term in the glossary in the change that brings it.
- The project takes a word of its own where the word of a tool or of a vendor would mislead a reader or an agent,
  and translates at the edge where that tool is called.
- A rename is whole: code, documents and messages in one change, with no alias left behind.
- A name a user sees (a command, a setting, a term) is the owner's to give. One an implementer chose is recorded as
  an [assumption](assumptions.md).

## Measurements

Any measured number (time, memory, size, count, share), wherever it stands (a document, a report, a comment on a
threshold in code), carries a visible date and a visible version or short sha of what was measured, and beside it an
invisible comment in one format for the whole project:

```text
<!-- MEASURE id=SLUG date=YYYY-MM-DD ver=VERSION env=MACHINE src=COMMAND note="NOTE" -->
```

`ver` is the version or the short sha, `env` the OS and the machine, `src` the command that measured, `note` the
conditions and when to measure again. In code the marker stands in the language's comment syntax. A number an
implementer proposed and did not measure is an [assumption](assumptions.md).

## Experiments

- A cheap experiment comes before the code that leans on its answer.
- Its result is recorded in `<docs/design/experiments.md>` with `MEASURE` markers, and the code of a recorded
  experiment is deleted.
- Each directory of `experiments/` and `examples/` has a short README: what is there and why.
