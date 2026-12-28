---
name: docs-writing
description: Write, revise or prune English product and engineering documentation. Use for a documentation task or to check a change against its guides, reference and examples before commit.
---

# Write for the reader's next decision

Identify the reader, what they can see and what they want to do. Read the project's rules and the relevant diff,
including staged changes and new files. Trace each changed claim to the implementation, schema, test or observed
output. A plan describes intent. If the code contradicts a requirement, report both sources to the coder and
preserve the requirement. Keep the owner's decisions and the force of words such as *must* and *may*.

## Decide what earns a place

- Edit the existing answer when the behaviour or the reader's task changes. Leave accurate text alone.
- Delete instructions for removed behaviour, dead links and duplicate explanations. Move any unique fact to its
  source first. Link there from other pages. Search for the old term, path or flag after a rename.
- Add a page only for a question readers would look up separately. Give it a heading they can search for.
  Keep a rule beside its exceptions. Leave one-off observations in the working conversation.
- Keep one source for each fact. Link to a generated reference or schema for details it already provides.
  Describe what the reader needs to decide, including consequences the schema cannot show.

## Choose the destination

Follow the project's map. In a project with this layout, keep `AGENTS.md` short. Say when to open a document
and link to it. Use [Diátaxis](https://diataxis.fr/) to choose the purpose of a product page.

| Reader's question | Place | What to write |
| --- | --- | --- |
| Can I try it? | `docs/tutorials/` | Guide a beginner through a safe first success with sample data and checkpoints. |
| How do I finish this task? | `docs/how-to/` | Give prerequisites, actions, a success check and recovery for likely failures. |
| What does this accept or return? | `docs/reference/` | Give exact names, types, constraints, defaults, results and errors. |
| Why does it work this way? | `docs/concepts/` | Explain the model, relationships and trade-offs with an example. |

Use the root `README.md` for a working first example and a link to the book. Introduce the book in
`docs/index.md`, list its pages in `docs/SUMMARY.md` and keep its settings in the root `book.toml`.
Link to pages relative to the file that contains the link. Check the links from the built landing page.

Keep contributor material outside the book. Use `engineering/system/overview.md` for architecture, `engineering/system/rules.md`
for the rules map and `engineering/system/rules/<topic>.md` for a rule with a `When:` line that says when it
applies. A repository's own rule of that kind goes in `engineering/rules/<topic>.md`. Record decisions in `engineering/decisions.md` and only the current plan in `engineering/roadmap.md`.
Reserve `skills/` for skills the product ships. In `skills/<name>/SKILL.md`, state when to use the skill,
give the steps an agent needs and link to the reference for shared facts.

The root `PRD.md` guides work until its goal is complete. Transfer lasting requirements and decisions to their
proper homes as the work lands. At completion, check coverage and retire the brief within the agreed scope.
Flag unresolved requirements before removing their only record.

## Write precise English

Use the project's term consistently. Copy command names, flags, UI labels and errors exactly. Name the actor
and use a concrete verb. Prefer short sentences in the present tense. Omit sales claims, filler, release history,
version labels and counts that merely repeat a list.

Give one action per step. Show where to run a command, what changes and how to recognise success. Put a warning
before an irreversible step. For a likely failure, connect the visible symptom to a check and a safe next action.
Use portable examples with invented data.

For data crossing a boundary, say who writes it, where it goes, who can read it and how long it persists when
that matters. Distinguish public output from operator logs and private state. Specify units and distinguish
omitted, null and empty values when they have different effects. Keep secrets and internal identifiers out of
public examples.

| Before | After |
| --- | --- |
| Configure retries as needed. | Set `retries` to an integer from 0 to 5. Omit it for two retries. Set it to 0 to disable retries. |
| The report is available. | The owner can download the CSV from **Reports**. Other members see only the row count. |
| Verify the export worked. | Open `report.csv`. The first line should be `id,total`. If you see only the header, widen the date range and export again. |

## Verify the result

Read the final diff against the code. Try the changed steps with disposable data where safe. Compare the result
and error text with the page. Check affected links, anchors and examples within the project's test budget.
In a review loop leave lint, full suites and `docs:check` to the external gate. Use its log for those results.
Paid, live or load scenarios require an explicit owner request, including after edits.
Return evidence for any discrepancy and name what you could not verify.
