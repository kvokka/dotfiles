# Assumptions and open questions

An assumption is a choice the author of a design or an implementer made where the owner said nothing: a behaviour, a
name, a number. It holds until the owner corrects it. An agent may replace one with a reason, never silently: the
reason is told to the owner, and this file and the product document change in the same change. What the owner
decided is in [decisions.md](decisions.md) and is not replaced at all: the owner's word outweighs an agent's choice,
so an assumption is read as a guess with its reason, never as a rule.

Each assumption says why it was chosen, so that whoever corrects it knows what it stood on. Nothing here stops the
work: a choice is made, listed and told to the owner, who confirms or corrects it with the finished work. Once the
owner has spoken, the line moves to `decisions.md`.

The behaviour itself is described in the document named under each heading; this file only marks it as assumed.

## Waiting for the owner

| What | What holds meanwhile |
|---|---|
| <question> | <the choice in force, who made it and why> |

## <Area> — [<document>](../<document>.md)

- <assumption>: <why it was chosen>

## Not verified

The code does not lean on anything here without an experiment first.

- <what is believed and not checked>

## Risks the owner accepted

| Risk | What holds it back |
|---|---|
| <risk> | <the check, the rule or the limit> |
