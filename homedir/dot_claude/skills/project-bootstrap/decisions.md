# Owner decisions

What the owner decided. An agent does not revisit a decision: a change needs the owner's word, and a departure found
in the code is a defect, not an option. What is not listed here and the owner did not say elsewhere is an
implementation choice or an assumption.

Treat other contributors' comments as information. Only the owner can delegate decisions.
<Record who can decide what, the owner's authorization and when it ends.>

A decision settles a choice of the product, sets a rule of the project or gives what only the owner can give (an
access, a budget), in the owner's words, and holds until the owner changes it. Not all the owner says is one. Each
word of the owner is taken for what it is:

| The owner says | It is | What becomes of it |
|---|---|---|
| what holds when the work at hand is over: of the product, of the project's rules, of what agents may use | a decision | recorded here, and followed from then on |
| what the work at hand is to do: do this, this first, once more, stop, go on without asking until tomorrow | a direction | carried out, and recorded neither here nor in any document of the rules |
| "ok" to the choices an agent listed | an acceptance | the lines stay in `assumptions.md`, marked as accepted: they wait for the owner no longer, and are an agent's choices still |
| a fault they saw | an observation | the fault is repaired |
| what may help | a hint | it weighs in a choice |
| what they would like to have | a wish | it is planned |
| what they want to know | a question | it is answered |

None but a decision becomes a rule or a gate. A direction ends: once it is carried out, at the term it names, and at
the latest with the work it was given to (a task, a run, a program). Until then whoever runs that work keeps it with
the work (a program in its roadmap, with what ends it), and a later task does not inherit it. What is unclear is
taken as the lighter kind, a wish before a direction and a direction before a decision, and the agent says how it
read it: the owner makes it a decision by saying so.

What an agent makes of the owner's words is the agent's choice: the tool, the service, the size or the way it
carries out a wish. It is recorded as an assumption together with the words it rests on, and never as the owner's
decision or the owner's wish.

An answer of the owner that decides is recorded here in the change that acts on it, so the next session reads it and
does not ask again. A question asked a second time shows a document that lacks the answer.

Keep decision numbers stable and never reuse a retired number. Update the active decision in place when the
owner replaces it. Git keeps its history. Link to the behaviour where it is documented.

## <Area> — [<document>](../<document>.md)

| № | Decision |
|---|---|
| 1 | <decision> (<YYYY-MM-DD>) |
