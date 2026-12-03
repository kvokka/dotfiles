# The bootstrap: `docs/guide/bootstrap.md`

Written for a product that runs in a cloud, in the repository that holds its infrastructure. The run fills in the
places and the commands of the owner's provider and of the tools the machine has.

```markdown
# The bootstrap

What the owner does by hand, once, before the infrastructure code can apply itself. Everything else is code, in
`<infra/>`, and CI applies it. The list is closed: a step that is not on it is done by code, and a step added to it
needs the owner's word.

## 1. The account of the cloud

<Where the owner makes it and links its billing.> It holds the state of the infrastructure, so it exists before any
state does. Its id goes into the code: it grants nothing and is no secret.

## 2. The age keys

Two keys, made on the owner's machine: the working key, where SOPS looks for it, and the reserve key, kept offline
and never on a machine that works with the repository. <The commands.> Their public keys go to the agent, which
writes them into `.sops.yaml`: a public key grants nothing. The private keys never leave the owner, and no code
makes them: a key the infrastructure code made would lie in its state.

## 3. The first apply

The owner logs in (<the commands>) and runs `mise run infra:bootstrap` once. It makes what CI needs to apply by
itself (the store of the state, the KMS key of each scope, the identity of CI with its rights) and moves its local
state into that store. From then on CI applies, and the owner's login applies nothing again.

## 4. The first value

The owner puts in the first value of `secrets/<scope>/inventory.toml` by the command its line gives. The bootstrap
is done when the check of the store passes and the smoke test shows that each consumer's identity holds the right to
decrypt its scope, with nothing decrypted: criterion <N> of [the acceptance](../acceptance.md).

## Later

- A new value: an agent adds its line to the inventory, and the owner puts the value in by that line.
- A new scope, a new key, a new right: a change of the infrastructure code, applied by CI.
- Reading, changing and rotating a value, adding a recipient: [the store's runbook](../../secrets/README.md).
```
