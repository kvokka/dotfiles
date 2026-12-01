# Test rules

## What to run, and when

| When | What | Command |
|---|---|---|
| while you work | the unit tests your change may affect | `mise run test:unit -- <filter>` |
| between runs: the review loop, CI | **the gate**: lint, the unit, end-to-end and acceptance tests | `mise run ci` |
| only when the owner asks | <the expensive runs> | `<command>` |

- While you work you run the unit tests your change may affect, and fix what they show. You do not run the gate: it
  runs between runs, and what it finds on your commit is the next run's work. A red commit may reach the review; the
  reviewer reads why.
- Fast tests come before new features: a slow or flaky suite is fixed before anything is built on it. A test that
  grows the time of the gate without a reason is a defect.
- The suite and each test have a time limit in the configuration of the test runner; a test that reaches it fails.
- A command that may not return (a build, tests, a server, the network, a wait for a file or a port) runs with an
  explicit limit: the tool's own timeout or `timeout <seconds> <command>`. A limit that fired is a finding: write
  down what hung, and do not repeat the command without a limit.
- A fact about the environment ("not logged in", "not installed", "the port is taken") is reported only with the
  command that showed it.
- A report names the checks that ran, the revision they ran on, and what was skipped or cut short. A green part says
  nothing of a check that did not run.

## Kinds of tests

- End-to-end and acceptance tests carry the weight: they run the scenarios a user goes through, on the product
  assembled, and hold its behaviour. A behaviour is covered there first.
- A unit test has a reason, and coverage is not one: a defect that happened, a behaviour that was understood wrong
  and corrected, code whose intent a test has to explain or hold in place. No share of covered lines is a goal, and
  no test is written to raise one.
- A test is a signal to its reader: what it holds matters, or is so on purpose, however odd it looks. A test that
  holds nothing anyone needs weakens that signal and is not written.
- The two kinds are run apart (`test:unit`, `test:e2e`), so the loop of development never waits for the whole
  system.

## <Expensive runs>

<Live models, demos, load tests.>

- They run when the owner's request names them, and only the part it names, however large the change. A report may
  say that a change deserves one. The one exception is a scenario you edited: run that one alone.
- An expensive run does not move into the gate, and a test of the gate is not made slow to cover what an expensive
  run covers.
- <`<frozen directories>` change only on the owner's request. A change that breaks one is reported, not repaired
  there.>
- <A run on a live model uses the cheapest model, for one named check; the report records the check, the number of
  runs and the result. Spending quota on purpose for a check is forbidden.>

## How tests are written

- A user path that changes has an end-to-end or acceptance test; one that has none gets it in the same change.
- A fixed defect gets a test that fails on the code before the fix and passes after it. A behaviour the owner
  corrected gets a test that holds the correction.
- An integration is tested against the real thing where that runs locally. A fake stands in only for what is
  unavailable, costly or has to fail on demand: it is scripted or replays real recordings, and does nothing the real
  system does not do. A test asserts the behaviour of the component, not the script of its fake.
- A fake, a generated client or an interface that is only planned does not show that the parts work together: that
  is shown on the parts assembled.
- <What a user sees is checked as it renders: a claim about a page needs a look at the page, not only at its code.>
- <The data of fixtures and of a test environment is made up: nothing of a real person or a real account.>
- <A way in made for tests (a login for an automated caller, a test endpoint) exists only in the build of the test
  stand. The ordinary build has no such path at all, and the description of the interface does not name it.>
- A test waits for an event, not for time. A flaky test is a defect, fixed by its cause and never by a longer timeout.
- The test runner runs the files in a random order and prints the seed. A suite that fails in one order only has a
  test that leaves state behind: that test puts it back, and no seed is pinned.
- A test keeps away from a developer's real state: the home directory, real configuration, the repository's own
  data, running services. It makes its own, and a temporary directory is not enough: the credentials, endpoints and
  variables the test would inherit and follow to a real account or service are cleared.
- A test that moves or is renamed keeps every filter and CI job that names it selecting it.
- Where it is in doubt that a guarantee is covered, a mutation shows it: break the line, see the right test go red,
  put the line back.
- <A randomized test takes a new seed on every run and prints it; a failed run is replayed by that seed. No seed is
  fixed and no range is picked for a green run: a failing seed is a bug of the code.>
