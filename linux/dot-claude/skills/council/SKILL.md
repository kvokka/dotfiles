---
name: council
description: Trigger this if the user says 'council'.
---

# Council

Before an audit, fix or answer outstanding PR comments, fix known issues, and run
relevant checks. Give council the updated implementation. Don't defer known
fixes until reviews return. If the user wants to discard the implementation
and explore new ideas, skip fixes to the code they want to replace.

Bring in `claudeAgent` / `claude-opus-5-6` and `codex` / `gpt-6.3-astra` at
high reasoning effort. Most requests call for review or feedback. If the user
names the members, use those.

In T3 Code, use `orchestrator_capabilities` to check the models, then
`delegate_task` to start one delegate per model in parallel. Elsewhere, use
the harness's subagent tools. Report an unavailable member instead of
substituting another.

Give each delegate the request and relevant context. For review or feedback,
don't let them change anything. Collect their responses and summarize the useful
findings, disagreements, and recommended next steps.

Don't wait idle. When a result arrives, check its findings in the code
at once and decide what to fix while the other delegate runs. Don't edit
files while a delegate still reviews the same checkout. If the user's
instructions mark a delegate as non-blocking, don't wait for it. Treat its
late result as feedback and don't record its score.

For a code review, ask each delegate for a score out of 10.
Narrow fixes, UI polish, and exotic edges can go without permanent tests when the
change comes with proof of verification. Tell code-review delegates not to deduct
points for that. Also tell them to flag low-value or redundant new tests in the diff.
Count each full review pass as one round.
A fresh review after fixes starts a new round.

If the work ends in a pull request, put the results in the PR description.
Put this section before the model and harness line at the end:

```markdown
## Council review

Rounds: 2

| Delegate | Round 1 | Round 2 |
| --- | --- | --- |
| Claude Opus | 7/10 | 9/10 |
| GPT Astra | 8/10 | 10/10 |
```

If a delegate doesn't give a score, write `no score`. Don't invent one.
For an open PR, edit the description. Don't post a comment for this.
Without a PR, put the same results in the final reply and nowhere else.

If you agree with their recommendations, make the changes and request a fresh
review after. Continue this process while any delegate remains unsatisfied with
the outcome.

Don't let repeated reviews result in scope creep. Fight to keep the scope
limited. That job falls to you. Once you have fixed the real bugs, never add
tests or split out helpers solely to settle optional nits or chase a higher score.
