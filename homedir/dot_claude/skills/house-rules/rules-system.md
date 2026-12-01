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

## A task and its repository

- A task changes one repository, and a pull request carries no change of another.
- An outcome that fits in one repository is a task there. One that needs several is given at the root, which
  splits it into a task per repository.
- Work that turns out to need a neighbour does not widen. Read the neighbour's code first: most questions end
  there. What the neighbour has to do is a request to it (<the board of an epic | an issue in that repository>),
  never an edit of yours there, and the work that does not wait for the answer goes on.

## The root

- The root composes the system: it names the repositories and holds what they share (these rules, the map, the
  design, the roadmap, the shared checks). It holds no code of a service.
- It holds only what two or more repositories need. What one repository needs lives in that repository.
- A defect of a service found from the root becomes a task in the repository that owns it, not a fix from the root.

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
  its own.>
- A request for more access goes to the architect of the system, who may already hold the owner's decision on it and
  asks the owner where none exists.

## <Infrastructure>

<When the system runs on resources of its own (a cloud, servers):>

- Infrastructure is code, and a layer of the system like any other: every resource is described in a repository and
  changed through it. Work on it is routine, given and done as tasks like the rest, not a one-off by hand.
- [The overview](overview.md) says who owns the infrastructure and where it is applied from. A service owns the code
  of its own resources, in its repository. What the system shares is in `<the root | the infrastructure repository>`.
- It is applied from that one place, never from a developer's machine and never by an agent's hand. <What may be
  done by hand is a closed list in `<document>`.>
- It is built to move: the code alone brings the whole of it up on other hardware, at least at the same provider.
  Nothing it needs exists only in a console or on one machine.
- What assembles the system (an environment, a stand) names each service by a commit, never by a branch.

## <The stand for QA>

<When the system is judged while it runs (the QA of an epic):>

- One command brings the whole system up and one takes it down (<`stack-up` and `stack-down` of the root's
  `t3.json`>). Deploying is the work of that code, kept by whoever owns the infrastructure.
- QA pulls that handle and takes no other step to deploy: it gets a running system, the addresses and the logins,
  and judges what it sees. Code is prepared for that: what a deployment needs is in the command, not in an
  instruction to its caller.
- The command returns when the system answers from outside (a health check, the first page), not when its own steps
  have returned. The wait has a limit; reaching it fails the command, which names what did not answer.

## Checkouts

- The checkout of a repository stays on its default branch: no branch is checked out in it, and nothing is merged,
  reset or stashed there. A branch lives in a `git worktree`.
- The neighbours read that checkout, and so does what starts the system: one that moved shows them a state nobody
  chose.
