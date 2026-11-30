# Test rules

## What to run, and when

| When | What | Command |
|---|---|---|
| while you work | the tests and the lint of what you touch | `<targeted tests>`, `<targeted lint>` |
| once, on the committed HEAD, before the work is handed over | **the gate** | `mise run ci` |
| only when the owner asks | <the expensive runs> | `<command>` |

- A change is done when the gate is green on the HEAD that is handed over. It is not run after every edit: targeted
  tests are the everyday loop.
- Fast tests come before new features: a slow or flaky suite is fixed before anything is built on it. A test that
  grows the time of the gate without a reason is a defect.
- A command that may not return (a build, tests, a server, the network, a wait for a file or a port) runs with an
  explicit limit: the tool's own timeout or `timeout <seconds> <command>`. A limit that fired is a finding: write
  down what hung, and do not repeat the command without a limit.
- A fact about the environment ("not logged in", "not installed", "the port is taken") is reported only with the
  command that showed it.
- A report names the checks that ran, the revision they ran on, and what was skipped or cut short. A green part says
  nothing of a check that did not run.

## <Expensive runs>

<Acceptance scenarios, live models, demos, load tests.>

- They run when the owner's request names them, and only the part it names, however large the change. A report may
  say that a change deserves one. The one exception is a scenario you edited: run that one alone.
- A slow check does not move into the gate, and a test of the gate is not made slow to cover what an expensive run
  covers.
- <`<frozen directories>` change only on the owner's request. A change that breaks one is reported, not repaired
  there.>
- <A run on a live model uses the cheapest model, for one named check; the report records the check, the number of
  runs and the result. Spending quota on purpose for a check is forbidden.>

## How tests are written

- A user path that changes has a test; one that has none gets it in the same change.
- An integration is tested against the real thing where that runs locally. A fake stands in only for what is
  unavailable, costly or has to fail on demand: it is scripted or replays real recordings, and does nothing the real
  system does not do. A test asserts the behaviour of the component, not the script of its fake.
- A test waits for an event, not for time. A flaky test is a defect, fixed by its cause and never by a longer timeout.
- A test keeps away from a developer's real state: the home directory, real configuration, the repository's own
  data, running services. It makes its own, and a temporary directory is not enough: the credentials, endpoints and
  variables the test would inherit and follow to a real account or service are cleared.
- A test that moves or is renamed keeps every filter and CI job that names it selecting it.
- Where it is in doubt that a guarantee is covered, a mutation shows it: break the line, see the right test go red,
  put the line back.
- <A randomized test takes a new seed on every run and prints it; a failed run is replayed by that seed. No seed is
  fixed and no range is picked for a green run: a failing seed is a bug of the code.>
