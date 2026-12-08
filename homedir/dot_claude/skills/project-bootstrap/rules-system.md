# System rules

What holds for every task in every repository of <system>. These rules, [the overview](overview.md) and the topics
of [`rules/`](rules/), each binding the work its line `When:` names, are written in the root, `<root>`, and read
from there: no repository keeps a copy. <Under an epic they come in the task: these and the overview whole, a topic
whole when the architect gives it to the task.>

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
  of a program's milestone>). A task of one repository builds up to its interfaces and brings no neighbour up to
  try its part against it: the run is left to finish, and what the whole shows comes back as tasks. <An
  [end-to-end test](../agents/rules-tests.md) the owner asked for is written then, in the repository that holds
  the stand, and run on that stand: no task of another repository writes or runs one.>

## The root

- The root composes the system: it names the repositories and holds what they share (these rules, the map, the
  design, the roadmap, the shared checks). It holds no code of a service.
- It holds only what two or more repositories need. What one repository needs lives in that repository.
- <The roadmap (`<docs/roadmap.md>`) is the memory of a program between its milestones: those done, one line
  each, what still binds the work ahead, and those ahead. It alone holds a plan and its history, and no other
  document names a milestone. A decision of the owner is recorded in [`decisions.md`](../agents/decisions.md): the
  roadmap links to the one that bounds a milestone and does not retell it. A direction of the owner to the program
  (an order of milestones, their size, how it reports) is kept in the roadmap alone, with what ends it, and goes
  when it ends.>
- A defect of a service found from the root becomes a task in the repository that owns it, not a fix from the root.
- <A new system starts in the root. The first step of its skeleton is the root's: the commands of the stand, the
  shared checks, what a service provides to be started. Each repository builds its thinnest path on that.>
- <The root's own code (the stand, the shared checks) is changed like any repository's: under an epic the root is
  one of the repositories, `root` in `epic.json`, with a task and its gate. The architect of an epic changes only
  the root's documents.>

## Acceptance

- The criteria the system is accepted by are the root's [`docs/acceptance.md`](../acceptance.md): numbered, one
  outcome each, as a user checks it through the system's ways in.
- A criterion there names the repositories that own the behaviour. Their acceptance tests hold it, and each names
  the scenario in its own `docs/acceptance.md`.
- <An epic is planned and reported by these criteria, under their numbers: its architect adds the criteria of its
  feature there before the work starts. Nobody walks them by hand: the acceptance tests hold them, and QA only uses,
  once and as a user would, what the work just built ([the stand](rules/stand.md)).>

## Shared rules and documents

- A rule or a fact that holds across repositories is written once, in `docs/system/` of the root. A repository
  links to it and does not retell it in its own files.
- [The overview](overview.md) is the map of the system and nothing else: the repositories and the area each owns,
  and the glossary of the terms that cross repositories. The documents of a repository are listed in its own
  pointer (`CLAUDE.md`), by its [`rules-docs.md`](../agents/rules-docs.md#documents-an-agent-reads), and not here.
  How a feature works (its messages, the order of its checks, the shapes it exchanges, a walk through it on the
  stand) is never in it, and the history of the milestones is the roadmap's.
- A feature is described in the documents of the repository that owns it, by that repository's
  [`rules-docs.md`](../agents/rules-docs.md#what-docs-holds) (its `docs/architecture.md`, guides and references),
  in the same change as the behaviour; where the root is the system's only repository, in the root's own `docs/`.
  A feature that crosses repositories is described by each in its part, an interface by the repository that serves
  it.
- A shared rule that every task needs is in this file. One that binds only work of a kind (secrets, the stand) is a
  topic of `rules/`, with its line `When:`: a task carries the rules it comes under, and no more. A rule only the
  root needs is in the root's own `docs/agents/`, not here.
- This file and the overview go whole into every task, so a line in either costs every session its reading: they
  hold what binds and the map, and the detail is in a topic or in the document of the repository that owns it. What
  one session ran into while it worked is no shared rule and is not added here: [the documents an agent
  reads](../agents/rules-docs.md#documents-an-agent-reads) say where it goes.
- A repository's own rules add detail inside the shared ones and never change what they decide.
- Where two documents disagree, the report names both statements and the case in which they give different answers.
  A repository's document that contradicts a shared rule is the one corrected. Between two documents of equal
  standing no order of precedence is invented: the reading taken meanwhile is an assumption, listed for the owner.

## Checkouts

- The checkout of a repository stays on its default branch: no branch is checked out in it, and nothing is merged,
  reset or stashed there. A branch lives in a `git worktree`.
- The neighbours read that checkout, and so does what starts the system: one that moved shows them a state nobody
  chose.
