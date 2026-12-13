# Cloud setup guide for `docs/how-to/bootstrap.md`

Give the writer the provider links, verified project commands and expected output. Include only the manual
steps the owner agreed to. Keep real account details and credentials out of the guide.

```markdown
# Set up the cloud account for CI

As the infrastructure owner, complete these steps once. Only you can authorize additional manual steps.
CI applies subsequent changes from `<infra/>`.
<Where to run the commands, which tools and permissions you need and how to check them.>

## Create the account

<Where to create the account, link billing and find the account ID.>
<How to set the ID in the project and confirm which account is active.>

## Prepare the age keys

Keep both private keys under your control. Generating them in infrastructure code would expose them
in its state.

1. <Generate the working key on your machine and store it where SOPS reads it.>
2. <Generate the reserve key offline. Keep it off machines that work with the repository.>
3. <Extract the public recipients.> Give only those recipients to the agent for `.sops.yaml`.
4. <Check that the recipients in the file match your keys.>

## Verify the handoff

<Give the owner the exact fetch and checkout commands for the review branch or bundle.>
Compare `git rev-parse HEAD` with the supplied full commit ID. Inspect the infrastructure diff,
recipients, costs and account. Stop on a mismatch. At this point the gate reports missing required
values. Resolve any unrelated failures before creating resources.

## Run the first apply

<Sign in and check the target account before creating resources.>
Run `mise run infra:bootstrap` once. It creates the remote state store, a KMS key for each scope and
the CI identity with its permissions. It moves local state to the remote store.

<How to verify the transfer and CI access. If the apply stops partway, explain what to check before retrying.>
Leave all further applies to CI.

## Add the first value

Use the command for the first value in `secrets/SCOPE/inventory.toml`.
<Run the store check and verify each consumer's decrypt permissions without decrypting a value.
Show the expected result and how to identify a missing grant.>

Commit only the encrypted store changes and required inventory metadata on the review branch.
<Give the exact paths, commit and return commands for this project.>
Return the new SHA and permission results without credentials. Wait for the full gate on that commit.
If a required value is missing, follow the named inventory instruction and repeat the check before merge.

## Maintain access

For a new value, the agent adds an inventory entry and you follow its instructions. Change scopes,
keys and permissions through infrastructure code. For rotation and recipient changes, see the store
runbook in `secrets/README.md`.
```
