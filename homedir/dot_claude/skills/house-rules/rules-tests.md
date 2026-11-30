# Test rules

## What to run, and when

| When | What | Command |
|---|---|---|
| while you work | the tests of what you touch, the lint of that part | `<targeted tests>`, `<targeted lint>` |
| once, on the committed HEAD, before you hand the work over | **the gate** | `<gate>` (<locally / CI on the pull request>) |
| only when the owner asks | <expensive runs: acceptance, live models, demos> | `<command>` |

- `<gate>` is the whole gate. A change is done when it is green on the HEAD you hand over. Do not run it after every
  edit: targeted tests are the everyday loop.
- Expensive runs are never a condition of "done" and are never run on your own judgement, however large the change.
  They run when the owner's request names them, and only the part it names. You may say in your report that a change
  deserves one; you do not run it. The one exception is a scenario you edited yourself: run that one alone, as the
  test of what you touched.
- Do not move a slow check into the gate, and do not make a gate test slow to cover what an expensive run covers.
- Fast tests come before new features: a slow or flaky suite is fixed before anything new is built on it. A test that
  grows the time of the gate without a reason is a defect.
- Every command that may not return (a build, tests, a server, the network, a wait for a file or a port) runs with an
  explicit limit: the tool's `timeout` or `timeout <sec> <command>`. A timeout that fired is a finding: write down what
  hung, do not repeat the command without a limit.
- Command output is always cut: `<tests> 2>&1 | tail -80`.
- Two runs that rebuild the same artifact do not run side by side.
- Do not report a fact about the environment ("not logged in", "not installed", "the port is taken") without the
  command that checked it.

## Frozen areas

`<frozen dirs>` change only on the owner's request: a finished one is not reworked, re-run or re-recorded because the
code changed. If your change breaks one, say so in your report; do not edit it.

When the owner does ask for an example or a demo: its config is a sample a user writes their own from, so it holds
nothing extra or unclear; everything a run creates is in `.gitignore`; the recorded result lies beside it with the
suffix `-example` and a `MEASURE` marker (date, versions, models).

## Live models

- A run on a real model happens only on the owner's request, on the cheapest model, narrowly, for a specific check.
  Record the check, the number of runs and the result in the report.
- Burning quota on purpose for the sake of a check is forbidden.

## How tests are written

- A changed user path gets a test if it has none; this binds the author, the reviewer and subagents alike.
- Tests run against the real binaries and services. A fake is only a scripted one (a delay, an error, a hang, a cut
  channel) or a replay of real recordings.
- Wait for an event, not for time. A flaky test is a defect and is fixed by its cause, not by a longer timeout.
- No locked seeds. A test passes on any seed; a random stand takes a new seed on every run and prints it; a failed run
  is replayed by the printed seed. A range of seeds picked for a green run is forbidden. A failing seed is a bug of the
  code, not of the test.
- A virtual clock does not drive a test that starts a real process: while the runtime waits for the process the clock
  jumps to the next timer. Such a test runs on real time with short intervals.
- The repository's own data (its tracker, its database, its config) is not a fixture: tests make their own temporary
  copies.
- A test that moves or is renamed keeps every filter and CI selector that names it in step, or the filter silently
  selects nothing.
- <For a stateful part:> invariants are checked deterministically: a managed clock, a seed, a check after every step.
  Failure injection: `kill -9` at every transaction boundary; recovery must converge. Idempotency: any operation
  applied twice, any event delivered twice or not at all, gives the same final state.
