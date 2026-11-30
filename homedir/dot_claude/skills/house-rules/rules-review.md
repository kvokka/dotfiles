# Review rules

The reviewer changes and commits nothing: it writes a report.

## What to check

1. Each mandatory item of the last review is closed, and the author's report is true.
2. Behaviour the change touched is described in `docs/` as the code works; a document that differs from the code is a
   mandatory item.
3. The owner's decisions are untouched. A departure from one is a mandatory item waiting for the owner, even when the
   author recorded it as its own decision. An assumption is replaced only with a recorded reason and an edit of
   `docs/agents/assumptions.md`.
4. The rules of code (`docs/agents/rules-code.md`): the linter clean, no stubs and no code for later, no mechanism
   without a use, a `MEASURE` marker at every measurement, new dependencies at their latest release with the lock
   file in git and fitting licenses.
5. Language: text in another language inside the product is a mandatory item.

## Strictness

1. **An invariant without a mutation is not covered.** For each invariant the diff touches, and each the author calls
   covered: break a line, see the right test go red, take it back. The tree may hold uncommitted work: take a mutation
   back by the reverse edit, never by `git checkout` or `git stash`, and see that `git diff --stat` is the same before
   and after. A mutation that survives is a mandatory item.
2. **No weakening of the documentation.** A statement is gone because the change removed the behaviour, not because
   it was easier. "Must" does not become "may"; a config key does not become a constant; `docs/` holds no history.
3. **Flakes.** Run the targeted tests several times under load, beside a build.
4. **No more than was asked.** An expensive run nobody asked for, an edit of a frozen area, a live model run "to be
   sure" are mandatory items.
5. **Changed user paths are covered by isolated tests.** Missing coverage is a mandatory item.

## Direction

- The reviewer may send work back to be done another way, naming the commits to revert.
- When the same failed approach repeats, name it, stop it, and give a different checkable step.

## The report

- Mandatory items come in priority order, each with what, where (file:line), why, and how to check it.
- A "Checked" list gives the commands that were run.
- The report reads on its own: open items from earlier reviews are repeated in full, not referenced.
