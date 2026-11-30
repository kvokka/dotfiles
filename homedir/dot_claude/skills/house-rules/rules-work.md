# Rules of work

How an agent runs a session, uses subagents, talks to the owner and hands the work over.

## A session

1. Take stock: `git rev-parse HEAD` (the base of your session), `git status --short`, `git log --oneline -15`, and
   the latest notes of the task (`<where the owner's notes live>`). An uncommitted tree is the unfinished work of the
   session before you: look at `git diff --stat`, then finish and commit it, or take it back and say so in your
   report. Never drop it silently.
2. A review's mandatory items come first, in their order. A review that says to take something back is followed by
   `git revert --no-commit` and a commit of its own, never by rewriting history.
3. An answer of the owner is a decision: follow it.
4. Work in finished parts and commit step by step. A task that does not fit one session ends with what is whole
   committed and what is left written down.

- What is not committed or written to `<where the owner's notes live>` is lost to the next session. A scratch
  directory is no memory: a plan the next sessions need goes there too.
- Before a commit, run the formatter, the linter and the targeted tests of what you touched. Code that builds is
  committed; code that does not is left in the tree and named in the report.
- Before finishing, stop everything you started in the background (commands, subagents, watchers) and wait for it to
  end.
- A command piped into `head` or `tail` hides its exit code: use `set -o pipefail`.
- Use a tool's current interfaces. A format or method its vendor marks legacy or compatibility-only is used only on
  the owner's request.

## Hard parts

The critical parts of this project are `<critical parts>`. Their plan or design comes before their code. A disputed
design choice, or a bug after two failed attempts, gets a second opinion (a planning subagent, the owner) before the
third try. A plan is split into pieces that each fit one session, each with a checkable "done when"; of equal
variants take the simplest.

## Subagents

- A brief is self-contained: the goal, the files, the limits, the rules of the project that apply, where to put the
  result, the format of the answer.
- A subagent answers with a digest: what failed, where (file:line), the text of the error. A long result goes to a
  file the brief names.
- A subagent working in parallel changes only the files of its errand; an edit of another file is described, not made.
- An ambiguous errand: take the reasonable reading and say which. A design subagent decides by the project's
  documentation and writes down what it assumed.
- Subagents do not commit: you do, after checking their work.

## The owner

- A choice within the task and the owner's decisions is made, and work goes on. A debatable one is recorded for the
  owner as a decision: the issue, the options, the choice, why, its consequences. It is a notification, not a reason
  to wait, and finishing the task does not mean the owner accepted it.
- A question is asked only when no allowed choice unblocks the work. It reads on its own: the issue, what cannot
  proceed, the options. Finish all independent work before stopping on it.
- Each concern keeps one stable id while it is open; an id is never reused for another concern. Before carrying an
  old concern forward, look for its answer. Do not invent an answer.
- A finding that needs no answer is a separate note.
- Decisions, questions and notes go to `<where the owner's notes live>`, in `<the owner's language>`.

## The report

A handover report states:

```text
STATUS: done | partial | blocked
BASE: <HEAD at the start>
HEAD: <HEAD at the end>
## Done (commits)
## Not done, and why
## Started and not finished (files, where it stopped, the next step)
## Review items: what is closed, what is not
```
