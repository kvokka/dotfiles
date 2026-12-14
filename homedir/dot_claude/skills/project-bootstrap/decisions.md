# Owner decisions

What the owner decided, with the owner's reason. A decision settles a choice of the product, sets a rule of the
project or gives what only the owner can give (an access, a budget), and holds until the owner changes it. A
departure from it found in the code is a defect.

Only the owner decides, and only the owner can delegate a decision. Other contributors' comments are information.
<Record who can decide what, the owner's authorization and when it ends.>

Only a decision is recorded here. A direction for the work at hand (do this, this first, stop), an acceptance
("ok" to the choices an agent listed) and a wish are not decisions. An accepted choice stays in
[assumptions](assumptions.md), marked as accepted. What an agent makes of the owner's words is an assumption too,
recorded there with the words it rests on. What is unclear is read as the lighter kind until the owner says it is
a decision.

When the owner picks an option or explains why a behaviour is the way it is, the change that acts on it records
the choice and the reason, in the owner's words, where a reviewer of that area reads first: a decision here,
under its area, and a rejected change with its reason in the area's <[review record](reviews.md)>. A question
asked a second time shows a record that lacks the answer.

Keep decision numbers stable and never reuse a retired number. Update the active decision in place when the
owner replaces it. Git keeps its history. Link to the behaviour where it is documented.

## <Area> — [<document>](../<document>.md)

| № | Decision | The owner's reason |
|---|---|---|
| 1 | <decision> (<YYYY-MM-DD>) | <why, in the owner's words> |
