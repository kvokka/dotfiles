# Test rules

## What to run, and when

| When | What | Command |
|---|---|---|
| while you work | the unit and acceptance tests your change may affect | `mise run test:unit -- FILTER`, `mise run test:acceptance -- FILTER` |
| between runs: the review loop, CI | **the gate**, as [the table of the tasks](rules-code.md#tools-and-dependencies) makes it up | `mise run ci` |
| only when the owner asks: those named, or all of them | the end-to-end tests, where the project has them, on a stand that is up | `mise run test:e2e -- FILTER`, `mise run test:e2e` |
| only when the owner asks | <the expensive runs> | `<command>` |

- The tests you run while you work go through the tasks of the table, with a filter, never by a command of your own:
  that builds [a second copy](rules-code.md#tools-and-dependencies) of what the gate builds. You do not run the
  gate: what it finds on your commit is the next run's work. A red commit may reach the review; the reviewer reads
  why.
- Fast tests come before new features: a slow or flaky suite is fixed before anything is built on it. A test that
  grows the time of the gate without a reason is a defect.
- A CI that runs the gate elsewhere (a hosted one, on every push) is no second gate: nothing waits for it. A run
  there that is red where the local gate is green is an anomaly of the tests or of their environment (a cache,
  the host), reported and fixed like any defect.
- The gate prints the result and the time of each test, or of each suite where the runner gives no more. What a
  test did there, and how long it takes, is read in the gate's output, not found out by running it again.
- You wait for no run whose output you would only read. One that outlives your prompt cache and that the gate does
  not make is handed over, not waited for: in a review loop you name it in `checks` of your result, and the loop
  makes it between the runs.
- Time is a budget. The gate runs on every round of work, so a slow test is paid for again each round, and a test
  too slow to run while you work is no help while you work. Two variables of the project's environment set the
  budget, and the test runner, the gate, CI and the review loop all read them:

  | Variable | Default | What it limits |
  |---|---|---|
  | `TEST_BUDGET_SECONDS` | `20` | one test, in every run of tests: a test that reaches it is killed and fails |
  | `CI_BUDGET_SECONDS` | `300` | a whole run, its build included: the gate, and every run of `test:unit` and `test:acceptance`; a run that reaches it is stopped, and is red |

  The test tasks run through the gate's own runner, so the budget holds in every run of tests, not in the gate
  alone. What does not fit in one run is the gate's: the whole suites run only there, and `test:unit` and
  `test:acceptance` refuse a run without a filter.

  `mise.toml` sets one (`[env]`) only where the project departs from the default. The budget is the owner's: an
  agent never raises it. Work that does not fit makes the tests faster, or tells the owner what does not fit and
  why.
- A command that may not return (a build, tests, a server, the network, a wait for a file or a port) runs with an
  explicit limit: the tool's own timeout or `timeout SECONDS COMMAND`. A limit you wait out in the foreground is
  shorter than your prompt cache lives; a run that may take longer goes to the background, and one longer than the
  budget is the gate's. A brief you give a subagent asks for no longer limit. A limit that fired is a finding: write
  down what hung, and do not repeat the command without a limit.
- A fact about the environment ("not logged in", "not installed", "the port is taken") is reported only with the
  command that showed it.
- A report names the checks that ran, the revision they ran on, and what was skipped or cut short. A green part says
  nothing of a check that did not run.

## Kinds of tests

- Acceptance tests carry the weight: they run the scenarios a user goes through and hold the product's behaviour.
  A behaviour is covered there first. An acceptance test knows the product from inside: it assembles the product
  in its own process, drives it through its ways in (the handler of a request, a command), holds the clock, and
  gives it a test double for what outside it does not [run locally](#how-tests-are-written). So a scenario takes as
  long as its code takes, not as long as a deployment.
- An end-to-end test runs the product as it is deployed: its real processes, with the real tools and services
  around it. It is for what nothing cheaper shows: a feature that crosses several repositories and needs the
  whole system up, or what has to be checked and has no other check. It is slow, so it is never in the gate and
  never the first cover of a behaviour: a scenario an acceptance test can hold is not written as an end-to-end
  test.
- An end-to-end test is written and run only on the owner's explicit request: the goal names it, or the owner asks
  for it in a comment on the issue. The ones named run, or all of them when the owner asks for all. An agent may ask
  for one, saying what it would show that nothing cheaper shows; it never writes or starts one on its own. What is
  asked is written as code, a deterministic test kept in the repository and run again on the next request, never as
  a walk by hand.
- An end-to-end test is a test of the whole system, so it is written where the whole is known and run where it
  runs: <in the repository that holds the stand,> once the work it tests is built, against a stand that is up.
  `test:e2e` starts and stops no stand: it runs the tests its filter names on the one it is pointed at (<the
  stand's name, `EPIC_ID`>). <A task of one repository of a system writes and runs none: it knows its own part
  and has no system running.>
- A unit test has a reason, and coverage is not one: a defect that happened, a behaviour that was understood wrong
  and corrected, code whose intent a test has to explain or hold in place. No share of covered lines is a goal, and
  no test is written to raise one.
- A test is a signal to its reader: what it holds matters, or is so on purpose, however odd it looks. A test that
  holds nothing anyone needs weakens that signal and is not written.
- The kinds are run apart (`test:unit`, `test:acceptance`, `test:e2e`), so the loop of development never waits for
  the whole system.
- A load test is a kind of its own (`test:load`). It is never an acceptance test and shows no criterion: it runs
  only when the owner asks, and never in the gate.

## Acceptance

- `docs/acceptance.md` lists the criteria the product is accepted by, derived from its goal: numbered, one outcome
  each, as a user would check it. It is the map of what is done and of what a check holds. A criterion the owner
  did not state is recorded as an [assumption](assumptions.md).
- A criterion names the automatic check that shows it: a scenario of `test:acceptance`, or, for what only the real
  infrastructure shows, a smoke test against it, which is no part of the gate. One that has no check yet says so,
  and is not done. A look at the running system (QA on the stand, a demo) reports on a criterion and accepts none.
- The numbers are stable, so a note may say "criterion 8". A retired number is not reused.
- A criterion is not rewritten to fit what was built: the code changes, or the owner changes the criterion.
- A report of the acceptance tests has a line for every criterion, run or not.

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

- A user path that changes has an acceptance test; one that has none gets it in the same change.
- A fixed defect gets a test that fails on the code before the fix and passes after it. A behaviour the owner
  corrected gets a test that holds the correction.
- An integration is tested against the real thing where that runs locally within the limit of a test (a database,
  a file system). A test double stands in for what does not: what is remote, costs money, takes long (a build, a
  deployment, a cloud) or has to fail on demand. It is scripted from the documentation of the real thing or
  replays recordings of it, and does nothing the real thing does not do. A test asserts the behaviour of the
  component, not the script of its double.
- The real thing behind a test double is relied on to work as its documentation says: no test here shows that a
  container engine runs containers or that an infrastructure tool applies a plan. When a release of it works
  otherwise, the product and the double are brought to that release.
- A test double, a generated client or an interface that is only planned does not show that the parts work
  together: that is shown on the parts assembled.
- A script (a command, a hook, the entry of a CLI) is tested as it runs: by its real entry point, with the options
  it sets itself (<`set -euo pipefail`>), never as a function sourced into a shell of other options. A test double
  replaces what it starts (a service, the cloud's CLI, the network), never the script's own code.
- <What a user sees is checked as it renders: a claim about a page needs a look at the page, not only at its code.>
- <The data of fixtures and of a test environment is made up: nothing of a real person or a real account.>
- <A way in made for tests (a login for an automated caller, a test endpoint) exists only in the build of the test
  stand. The ordinary build has no such path at all, and the description of the interface does not name it.>
- Code takes the time from a clock it is given, and a test moves that clock. Every wait of the product reads it: a
  lifetime, an interval, a retry, a timeout, a schedule. A test never sleeps and never waits for real time to
  pass; code that a test could cover only by waiting is changed until the test can move its time.
- A test waits for an event, not for time. A flaky test is a defect, fixed by its cause and never by a longer timeout.
- A run of the tests is quiet: a passing test prints its result and its time, and nothing else. Debug output (a
  `print`, a `console.log`, a dump) is taken out before the commit, the product's own logs are captured and shown
  only for a test that fails, and a warning (of the compiler, of the runner, of a deprecation) is fixed at its
  cause. The gate's whole output goes to the reviewer and to the next agent: a line of noise there is read by
  them, or hides the line that matters.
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
