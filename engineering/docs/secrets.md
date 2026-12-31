---
type: Guide
title: Secrets in a personal shell
description: Add a personal credential to fnox and pass it to one command without exposing it to the rest.
tags: [secrets, fnox, credentials]
---

# Secrets in a personal shell

The secret manager fnox keeps each secret encrypted in [its configuration](../../home/dot-config/fnox/config.toml). For the agents, see
[agent credentials](agent-credentials.md).

- Add a credential with `fnox set --global --env exec NAME`. A rotation keeps this setting, and a project-wide `env = true` can't
  override it.

- List each key a command needs. Its children inherit the value:

  ```sh
  fnox exec --only SERVICE_TOKEN -- my-command
  ```

- A project can set `env = true` on an entry that every command there needs.

**Decision (owner, 2026-12-30):** `env = "exec"` by default. **Why:** a new token stays away from programs that don't
need it.

| Consumer | Credential |
| --- | --- |
| `ag`, `aicommit2`, `cli_llm_proxy_models` | The key of the model provider |
| `gh`, and Git over HTTPS on Linux | The GitHub token of the agent profile, through `github-cli` |
| `mise`, when it contacts GitHub | A GitHub token of its own |
| Atuin sign-in, tokscale submission | Their own |

`github-cli` passes the explicit path of the fnox configuration, so a project can't substitute a key of the same name.

After you deploy a change of the secrets, close old shells and sessions and restart the container. They pass the old
environment on. [Check for running workflows](t3-server.md#update-or-restart) first.

A Git hook checks that age encrypted every secret for all recipients of its provider. It doesn't need a key.

## Key with a passphrase

Save the passphrase of the SSH key in the macOS keychain once:

```bash
ssh-add --apple-use-keychain ~/.secrets/ssh/id_rsa
```
