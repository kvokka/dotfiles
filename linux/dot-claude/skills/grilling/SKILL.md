---
name: grilling
description: Interview the user until they settle every design decision. Use when they ask you to grill them or explicitly request an exhaustive decision interview.
---

# Grilling

Start with the plan, decision, or idea the user wants to settle. This skill runs
an exhaustive interview. A request for an ordinary critique doesn't select it.

Interview the user until you reach a shared understanding, mapped as a **design
tree**: every decision branches into the decisions hanging off it.

Work the tree in **rounds**. The **frontier** contains every decision with settled
prerequisites: you can ask about it _now_ and don't have to guess at answers you
haven't heard. Ask a manageable group from the frontier, then wait for the
user's answers. Format each question:

```text
❓ **1** - **<question title>**: <question body, several paragraphs where it
needs them, multiple choices included>

➡️ <your recommended answer>
```

Each round of answers reshapes the tree: settled decisions push the frontier
outward and unblock the questions that depended on them. Recompute the frontier,
then start the next round. A question whose answer depends on another still open
in this round belongs to a _later_ round.

Find facts yourself and never ask the user for them. When a frontier question
needs a fact from the environment, such as the filesystem, a tool, or a running
service, inspect it directly. If you can delegate and that saves context,
delegate an independent investigation instead. A running exploration counts as an
unsettled prerequisite. Hold back the questions that depend on it and ask the
independent ones now. Leave the _decisions_ to the user. Put each one to them
and wait.

Finish when the frontier has no decisions left: you have visited every branch of
the design tree and stated each assumption. Don't act until the user confirms the
shared understanding.
