# System rules

What holds in every repository of <system>. These rules and [the overview](overview.md) are written in the root,
`<root>`, and read from there: no repository keeps a copy.

## Who owns what

- Every repository owns one area of the system, and no area belongs to two.
  [The map](overview.md#the-repositories) names each repository and its area.
- A change that would give one subject to two repositories waits until the boundary is settled.
- A repository refines its own implementation. It does not redefine what it does not own: what the product
  requires, what holds across the system, the interface a neighbour serves, the names of shared resources, the
  criteria the system is accepted by.
- An interface is changed by the repository that serves it. A repository that needs more from a neighbour asks for
  it and builds on what the neighbour then publishes.
- A new repository needs a boundary of its own: its own people, its own rhythm of releases, its own requirements of
  security, its own runtime or scale. A subject that only grew large stays where it is.

## What several repositories need

- What two or more repositories need has one owner: a part of the system of its own, which the others use through
  its interface, at a version. Nobody writes it a second time and nobody copies it. <The setup of telemetry is the
  example: one package, which every service calls.>
- Two things bring a part out: the same thing written in several places, and a component that carries a complexity
  which is not its subject. Often it is both. An extraction is measured by what stays behind: the components it was
  taken from are simpler after it.
- The boundary is one of responsibility, and it is settled before the place. A module of its own inside a
  repository is often enough; a repository of its own needs [more than that](#who-owns-what).
- Whoever plans work across repositories looks for both, and gives the shared thing to its one owner in the plan
  instead of a copy to each repository.

## A task and its repository

- A task changes one repository, and a pull request carries no change of another.
- An outcome that fits in one repository is a task there. One that needs several is given at the root, which
  splits it into a task per repository.
- Work that turns out to need a neighbour does not widen. Read the neighbour's code first: most questions end
  there. What the neighbour has to do is a request to it (<the board of an epic | an issue in that repository>),
  never an edit of yours there, and the work that does not wait for the answer goes on.
- A neighbour's code is read to write your side for it, not to debug or repair it. A task that reaches for a
  neighbour's tests, CI or deployment has left its repository: it stops there and tells whoever gave it.
- The system is put together last, as a step of its own, once the work in every repository has ended (<the stand
  of an epic>). A task of one repository builds up to its interfaces and brings no neighbour up to try its part
  against it: the run is left to finish, and what the whole shows comes back as tasks. <The repository that holds
  the stand is the exception: a start of the whole is its own end-to-end test, under a stand name of its own.>

## The root

- The root composes the system: it names the repositories and holds what they share (these rules, the map, the
  design, the roadmap, the shared checks). It holds no code of a service.
- It holds only what two or more repositories need. What one repository needs lives in that repository.
- <The roadmap (`<docs/roadmap.md>`) is the memory of a program between its milestones: those done, with what
  each gave and taught, and those ahead. It alone holds a plan and its history, and no other document names a
  milestone.>
- A defect of a service found from the root becomes a task in the repository that owns it, not a fix from the root.
- <A new system starts in the root. The first step of its skeleton is the root's: the commands of the stand, the
  shared checks, what a service provides to be started. Each repository builds its thinnest path on that.>
- <The root's own code (the stand, the shared checks) is changed like any repository's: under an epic the root is
  one of the repositories, `root` in `epic.json`, with a task and its gate. The architect of an epic changes only
  the root's documents.>

## Acceptance

- The criteria the system is accepted by are the root's [`docs/acceptance.md`](../acceptance.md): numbered, one
  outcome each, as a user checks it on the system running whole.
- A criterion there names the repositories that own the behaviour. Their end-to-end tests hold it, and each names
  the scenario in its own `docs/acceptance.md`.
- <An epic is planned, walked by QA and reported by these criteria, under their numbers: its architect adds the
  criteria of its feature there before the work starts.>

## Shared rules and documents

- A rule or a fact that holds across repositories is written once, in `docs/system/` of the root. A repository
  links to it and does not retell it in its own files.
- A repository's own rules add detail inside the shared ones and never change what they decide.
- Where two documents disagree, the report names both statements and the case in which they give different answers.
  A repository's document that contradicts a shared rule is the one corrected. Between two documents of equal
  standing no order of precedence is invented: it is a question to the owner.

## Shared checks

- A check that has to give the same answer in several repositories lives once, in the root. Each repository calls
  it there and holds no copy, and no workflow restates its rule.
- What differs between repositories is an input of the check. A call that gives none fails: it does not skip.
- A repository holds the workflows it runs and calls no workflow of another repository.

## Secrets and access

- <The system has one store of secrets, in `<repository>`: a repository adds its keys there and keeps no store of
  its own. The rules of the store are in that repository's `docs/agents/rules-code.md`.>
- A credential a task needs is a task of the store's repository, for its structure: the line of the inventory, the
  mirror. The owner putting in its value is a question at the root, never a criterion of a task's acceptance.
- A new environment variable comes in one change with the code that reads it, in the repository of its consumer.
- CI reads another repository of the system by one read-only identity, through one shared action. The identity of a
  service is never that one.
- A request for more access is a question to the owner, unless the root's `decisions.md` already holds the owner's
  answer to it.

## <Infrastructure>

<When the system runs on resources of its own (a cloud, servers):>

- Infrastructure is code, and a layer of the system like any other: every resource is described in a repository and
  changed through it. Work on it is routine, given and done as tasks like the rest, not a one-off by hand.
- [The overview](overview.md) says who owns the infrastructure and where it is applied from. A service owns the code
  of its own resources, in its repository. What the system shares is in `<the root | the infrastructure repository>`.
- It is applied from that one place, by the commands of its code, which an agent runs like any other. Nothing is
  changed in a console. <What has to be done by hand is a closed list in `<document>`.>
- The gate checks the code without applying it: its format and its validity. Applying it is the step of the
  stand.
- It is built to move: the code alone brings the whole of it up on other hardware, at least at the same provider.
  Nothing it needs exists only in a console or on one machine.
- A secret the infrastructure code passes on stays out of its state and its plans. Its identities need no key: CI is
  trusted by the provider through OIDC, and no key of a service account exists.
- What assembles the system (an environment) names each service by a commit, never by a branch.

## <The stand>

<When the system is brought up whole (after the work of an epic):>

- What the system must do is held by end-to-end tests, in the repository that owns the behaviour. The stand holds
  nothing: it is where the report of the work is gathered and where the cause of a failure is found.
- QA is the gathering of that report, not manual testing: it walks the criteria as a user would and records what
  the running system shows, in pictures and recordings, for the architect and the owner. What it finds is feedback.
  What has to hold from then on gets an end-to-end test in the repository that owes the fix.
- One command brings the whole system up and one takes it down (<`stack-up` and `stack-down` of the root's
  `t3.json`>). Deploying is the work of that code, kept by whoever owns the infrastructure.
- <The stand is a deployment by the infrastructure code: the command applies it under the stand's name, with a
  state of its own, and taking it down destroys what it applied.>
- Whoever needs a stand pulls that handle and takes no other step to deploy: it gets a running system, the
  addresses and the logins. Code is prepared for that: what a deployment needs is in the command, not in an
  instruction to its caller. The command prints the addresses and the logins last: the end of its output is all
  its caller reads.
- <The command starts in the root's worktree with a bare environment: the name of the stand, the worktree of the
  root and of every repository (`EPIC_ROOT`, `EPIC_REPO_<NAME>`) and a folder for the evidence (`EPIC_EVIDENCE`).
  It runs each service from the worktree it is given, as it is, and loads itself what else it needs, a secret
  included.>
- A stand carries synthetic data only: no data and no credential of production reaches it.
- A stand is made for one run and goes with it. Its caller names it (<`EPIC_ID`>), and everything it creates
  carries that name (the ports, the processes, the data), so two stands run at once and neither meets the other.
  Taking it down removes all of it.
- A stand that shows a failure is not taken down and built again for a guess: it goes as it is to the architect,
  who finds the cause on it before any fix is given.
- The command returns when the system answers from outside (a health check, the first page), not when its own steps
  have returned. The wait has a limit; reaching it fails the command, which names what did not answer.

## Checkouts

- The checkout of a repository stays on its default branch: no branch is checked out in it, and nothing is merged,
  reset or stashed there. A branch lives in a `git worktree`.
- The neighbours read that checkout, and so does what starts the system: one that moved shows them a state nobody
  chose.
