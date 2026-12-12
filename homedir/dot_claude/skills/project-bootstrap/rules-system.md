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
  [end-to-end test](../rules-tests.md) the owner asked for is written then, in the repository that holds
  the stand, and run on that stand: no task of another repository writes or runs one.>

## The root

- The root composes the system: it names the repositories and holds what they share (these rules, the map, the
  design, the roadmap, the shared checks). It holds no code of a service.
- It holds only what two or more repositories need. What one repository needs lives in that repository.
- <The current plan is in `engineering/roadmap.md`; completed work leaves it. Owner decisions are recorded in
  `engineering/decisions.md`, and the plan links to them. A direction stays only while it applies.>
- A defect of a service found from the root becomes a task in the repository that owns it, not a fix from the root.
- <A new system starts in the root. The first step of its skeleton is the root's: the commands of the stand, the
  shared checks, what a service provides to be started. Each repository builds its thinnest path on that.>
- <Changes to the root's own code or manual go through its task and gate as `root` in `epic.json`.
  The epic architect edits only the shared rules, map, glossary and owner decisions.>

## Acceptance

- For each behaviour, name the owning repository and its acceptance scenario. For instructions, say who
  must be able to do what and which steps or results change. Preserve the outcome the owner requested.
  QA reports what it saw and never replaces an acceptance check.

## Shared rules and documents

- Keep shared engineering rules and the map in `engineering/system/` of the root. Link to them from each member.
- [The overview](overview.md) maps repository areas and shared terms. Each repository's `AGENTS.md` maps its areas.
  The repository that owns a feature documents it in the same change. The provider documents an interface.
  Assign a cross-repository guide to one repository and link to it from the others. Give that repository a
  task even when only the guide changes. Its loop and writer own the text. Request changes from a neighbour
  through the same channel as an interface change.
- A shared rule that every task needs is in this file. One that binds only work of a kind (secrets, the stand) is a
  topic of `rules/`, with its line `When:`: a task carries the rules it comes under, and no more. A rule only the
  root needs is in the root's own `engineering/`, not here.
- This file and the overview go whole into every task, so a line in either costs every session its reading: they
  hold what binds and the map, and the detail is in a topic or in the document of the repository that owns it.
- A repository's own rules add detail inside the shared ones and never change what they decide.
- Where two documents disagree, the report names both statements and the case in which they give different answers.
  A repository's document that contradicts a shared rule is the one corrected. Between two documents of equal
  standing no order of precedence is invented: the reading taken meanwhile is an assumption, listed for the owner.

## Checkouts

- The checkout of a repository stays on its default branch: no branch is checked out in it, and nothing is merged,
  reset or stashed there. A branch lives in a `git worktree`.
- The neighbours read that checkout, and so does what starts the system: one that moved shows them a state nobody
  chose.
