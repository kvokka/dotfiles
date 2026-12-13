# System rules: the topics

Each section below becomes a file of its own in the root, `engineering/system/rules/<name>.md`: the rules that bind only
work of one kind. Its line `When:` says which work, in the system's words: the T3 workflow `epic` gives the file
whole only to the tasks its architect names for it, and the other tasks see that line alone. A topic whose
condition in `<...>` the system does not meet is left out, and a topic of the system's own goes into a file of its
own the same way, with its `When:` line.

## `checks.md`

```markdown
# Shared checks

When: work on a check, a CI workflow or a commit hook that more than one repository runs.

- A check that has to give the same answer in several repositories lives once, in the root. Each repository calls
  it there and holds no copy, and no workflow restates its rule.
- A member runs shared checks from `EPIC_ROOT`. Verify that `git -C "$EPIC_ROOT" rev-parse HEAD`
  equals `EPIC_ROOT_SHA` before use. An epic supplies a temporary checkout of the wave's root commit
  to the member's fixer, fix commit hooks, CI and requested checks. Never infer it from the member's Git directory.
  In a Git hook run Git commands for the root in a subshell after `unset $(git rev-parse --local-env-vars)`
  so the member's index and worktree variables cannot redirect them.
- For manual commits and seam work use the explicit root path and full SHA from the epic brief.
  Outside an epic use the root checkout and selected commit from the project's base check.
  Clone that root into a temporary directory with `git clone --shared --no-checkout`, check out
  that SHA detached there and export the path as `EPIC_ROOT` and SHA as `EPIC_ROOT_SHA`.
  Verify a clean checkout at that commit before running hooks. Remove the temporary clone afterwards.
  If either input is missing, ask for it before committing.
- For hosted CI, pass that full SHA as a required input or pin it in the reviewed member change.
  Publish the root commit first. Fetch it into a separate checkout, set the same variables and fail
  if it cannot be fetched or verified. Record the SHA with the result.
- What differs between repositories is an input of the check. A call that gives none fails: it does not skip.
- A repository holds the workflows it runs and calls no workflow of another repository.
```

## `secrets.md`

```markdown
# Secrets and access

When: work that adds, reads or moves a secret, a credential or an identity, or that needs more access.

- <The system has one store of secrets, in `<repository>`: a repository adds its keys there and keeps no store of
  its own. The rules of the store are in that repository's `engineering/rules-code.md`.>
- A credential a task needs is a task of the store's repository, for its structure: the line of the inventory, the
  mirror. The owner putting in its value is a question at the root, never a criterion of a task's acceptance.
- A new environment variable comes in one change with the code that reads it, in the repository of its consumer.
- CI reads another repository of the system by one read-only identity, through one shared action. The identity of a
  service is never that one.
- A request for more access is a question to the owner, unless the root's `engineering/decisions.md` already holds the owner's
  answer to it.
```

## `infrastructure.md`

```markdown
# Infrastructure

When: work on a resource the system runs on, or on the code that describes or applies it.

<When the system runs on resources of its own (a cloud, servers):>

- Infrastructure is code, and a layer of the system like any other: every resource is described in a repository and
  changed through it. Work on it is routine, given and done as tasks like the rest, not a one-off by hand.
- [The overview](../overview.md) says who owns the infrastructure and where it is applied from. A service owns the code
  of its own resources, in its repository. What the system shares is in `<the root | the infrastructure repository>`.
- It is applied from that one place by CI, wherever it runs, by an identity of its own: no person's login applies
  it, and nothing is changed in a console. What the owner does by hand, once, before CI can apply (the account of the
  cloud, the age keys, the first apply) is the closed list of `docs/how-to/bootstrap.md` in
  `<the root | the infrastructure repository>`.
- The gate checks the code without applying it: its format and its validity. Applying it is the step of the
  stand.
- It is built to move: the code alone brings the whole of it up on other hardware, at least at the same provider.
  Nothing it needs exists only in a console or on one machine.
- A secret the infrastructure code passes on stays out of its state and its plans. Its identities need no key: CI is
  trusted by the provider through OIDC, and no key of a service account exists.
- What assembles the system (an environment) names each service by a commit, never by a branch.
```

## `stand.md`

```markdown
# The stand

When: work on how the system is brought up whole, on its stand, or on what a service provides to be started there.

<When the system is brought up whole (after a milestone of a program):>

- What the system must do is held by acceptance tests, in the repository that owns the behaviour. The stand holds
  no behaviour of the product: it is where the owner sees and tries the work.
- When the owner requests an end-to-end test for a path across repositories, follow the test
  rules of the repository that holds the stand. Keep these tests out of the gate. The command
  (<`stack-e2e` of the root's `t3.json`, the task `test:e2e`>) uses the running stand and leaves it up.
  For `none`, skip the command. For `named`, pass each requested name as a separate argument.
  For `all`, pass no arguments so the command discovers the suite on the built branch.
- QA uses on the stand, once and as its user would, what the work just built: it goes through the door a user
  goes through (a page in the browser, a command of the CLI, a call of the API), keeps what it saw as evidence, and
  says whether it is what the task asks. Its doors are those the stand's start printed, and its logins the
  stand's own. For that same check, QA follows changed instructions from the milestone's worktrees.
  A misleading step fails the check with the page, step and observed result. A guide grants no extra
  access. A text change alone calls for no stand.
  QA tests no code, goes behind the product nowhere (no console of the cloud, no tool of the
  provider), provokes no fault and waits for no timer. It revisits earlier work only when the task asks.
  The owning repository corrects misleading instructions and holds a behaviour fix with an acceptance test.
  Set no timer on a stand for someone to watch it fire.
- What QA is to do behind the product (run a pass now, read a setting of the deployment) is a script the stand's
  start names, which holds the narrow access it needs: QA runs the script and holds no access of its own.
- The document of the stand says how to bring it up and what it holds, not a script of walks by hand: a walk the
  whole system has to pass again and again is an end-to-end test, on the owner's request.
- One command brings the whole system up and one takes it down (<`stack-up` and `stack-down` of the root's
  `t3.json`>). Deploying is the work of that code, kept by whoever owns the infrastructure.
- The commands of the stand (<`stack-up`, `stack-down`, `stack-build`, `stack-e2e`>) and the code they share are
  the root's code, tested in the root's gate like any other; in a system of one repository, the root is that
  repository. Their tests hold how the system is brought up: what is started, in what order and with what
  environment, what is printed on the standard output and the standard error, the exit codes (<75> included), and
  that taking it down removes all. The acceptance tests hold the product's behaviour. Each test runs a command
  [as it runs](../../rules-tests.md#how-tests-are-written), against test doubles of what it starts, under
  the gate's budget.
- <The stand is a deployment by the infrastructure code: the command applies it under the stand's name, with a
  state of its own, and taking it down destroys what it applied.>
- Whoever needs a stand pulls that handle and takes no other step to deploy: it gets a running system, the
  addresses and the logins. Code is prepared for that: what a deployment needs is in the command, not in an
  instruction to its caller. The command prints on its standard output the addresses, the logins and each handle QA
  may use, and nothing else there: its log goes to the standard error and holds no login. Its caller keeps both
  apart: the output for whoever uses the stand, on the machine alone, the end of the log for whoever repairs it.
- <The command starts in the root's worktree with a bare environment: the name of the stand, the worktree of the
  root and of every repository (`EPIC_ROOT`, `EPIC_REPO_` with its name) and a folder for the evidence
  (`EPIC_EVIDENCE`).
  It runs each service from the worktree it is given, as it is, and loads itself what else it needs, a secret
  included.>
- A stand carries synthetic data only: no data and no credential of production reaches it.
- A stand's build runs where it costs nothing. A local stand builds on the machine that starts it. A stand in a
  cloud deploys what CI built of the commit it is given (<an image by its SHA>), pushed for that, and builds
  nothing in the cloud. A start whose code did not change since the last one builds nothing at all.
- A build is asked for only by a stand, and ahead of it. One command asks for the builds of every repository the
  stand deploys and returns at once (<`stack-build` of the root's `t3.json`: it pushes each commit to where that
  repository's CI builds it, with the GitHub token the program gives it alone>), so they run while other work goes on. The command that brings the stand up does not
  rely on it: it asks for what is not built, and waits for it.
- A stand is made for one run and goes with it. Its caller names it (<`EPIC_ID`>), and everything it creates
  carries that name (the ports, the processes, the data), so two stands run at once and neither meets the other.
  Keep stable resource identifiers and private connection details under `EPIC_STATE` for the next
  process. Stop from the start commit with those identifiers. Repeated stops after partial startup
  succeed only once all resources of that ID are gone. Test that a neighbouring ID remains intact.
- The command returns when the system answers from outside (a health check, the first page), not when its own steps
  have returned. The wait has a limit; reaching it fails the command, which names what did not answer.
- Reserve <exit 75> in <`stack-build`, `stack-up` and `stack-e2e`> for a missing prerequisite outside the system
  (access, budget or a host tool). End stderr with what is missing, the link or command to get it and the steps
  to enable it, without secrets. After a successful build the program asks the owner immediately. They can
  supply it and retry on the same commits or stop with the work unmerged. A product defect uses another
  failure code. A failed <`stack-down`> keeps the stand recorded for cleanup.
- The whole system starts for real only on the stand <of a program's milestone>. A start that fails there is a gap
  of the gate: its fix comes with a test of the gate that fails the same way first, never with a longer wait, a
  retry or a skipped step.
```
