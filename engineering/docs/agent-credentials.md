---
type: Guide
title: Agent credentials
description: Give the agents in the container a credential through the fnox proxy, find its placeholder and withdraw it.
tags: [secrets, fnox, proxy, agents]
---

# Agent credentials

For shared credentials from fnox, agents send a placeholder. The proxy puts the value in on approved routes alone.
[T3 secret cards](sandbox.md#t3-secret-cards) can give interactive agents the value itself.

Start a client with `claude` or `codex` in personal zsh and with `agent-claude` or `agent-codex` elsewhere, as T3 does. A
vendor binary started directly skips the proxy and the [sandbox](sandbox.md).

## Project credentials

In an interactive Claude Code or Codex session, run these commands beside the project's `fnox.toml`.
List the approved operations with `ls ~/.config/fnox/requests`. Use the file name without `.toml`.

```sh
agent-request read
agent-request build < "$card"
```

Here `read` sends a GET and prints the HTTP status and the page. fnox masks the values it inserted in headers.
Trust the recipient. A site can return the values in another encoding.
**The second command replaces the named build secrets.** Set `card` to the path of a
[T3 file](sandbox.md#t3-secret-cards) with the API bearer. The command prints the status alone.
It requires both a 2xx response and `success: true`. After a lost reply, check the build settings before you retry.
Both commands exit with 0 on success and 1 on refusal or failure. Neither follows redirects.

**Decision (owner, 2027-01-01):** Interactive agents handle delivery within an approved operation themselves.
**Why:** A missing placeholder used to leave the owner a script to run.
**Reopen when:** fnox can send build secrets in JSON with the same restrictions.

### Approve an operation

Each grant binds the encrypted values to one exact HTTPS request. It covers every interactive session with those
ciphertexts, including other worktrees. A project can't approve itself. A chat message alone creates no file.

1. Check the keys in `[profiles.agent.secrets]` of the reviewed project revision. Only inline age ciphertexts work.
   Get their fingerprints with `agent-request --fingerprints CLIENT TOKEN`. This needs no decryption key.

2. Outside the sandbox, install the grant in `~/.config/fnox/requests`. Keep private addresses and fingerprints out
   of the dotfiles. Use a regular file, with the output of the previous command under `[sha256]`.
   For example, in `read.toml`:

   ```toml
   url = "https://docs.example.org/private"
   headers = { X-ID = "CLIENT", X-Test = "TOKEN" }
   [sha256]
   # Paste both lines here.
   ```

   For `build.toml`, use the exact environment variables URL of the approved build trigger and replace the
   `headers` line with `builds = true`. Each key keeps its name. The PATCH sets `is_secret` to true for every value.

3. Run the GET in a new interactive session. Expect `HTTP 200` and the page. A coder gets
   `interactive grant required`. Test both operations without contacting a service with
   `mise exec -- python3 -B tests/test_agent_proxy.py Requests` in the dotfiles checkout.

Replace the file after rotation. Remove it to withdraw the grant. The next request reads the change.
A request already in flight can finish. The command accepts a local message of at most 128 KiB and a UTF-8 page
smaller than that. The service handles one request at a time with a 15 second deadline.

### Apply the change

After the [T3 runs finish](t3-server.md#update-or-restart), close the old clients. From a personal shell in the
container, deploy the merged checkout with `dotfiles-apply`, then run `mise install fnox`.
Check `fnox --version`, restart `agent-fnox` with `pitchfork restart agent-fnox`, run
`pitchfork restart agent-requests`, then `pitchfork restart t3`. Start new sessions.
The old proxy password and certificate no longer work.

## Add a credential

1. Add the secret to the installed fnox configuration, in the default or the `agent` profile, with `--env exec`.

2. Add a row to `[proxy].rules` for each route. Without a rule the secret stays out of the proxy.

   ```toml
   { secret = "FRUIT", domain = "api.example.org", header = "X-Key", methods = ["GET"], paths = ["/prices/**"] },
   ```

   Without a field, the rule uses `Authorization`, including Basic. `query` names a query parameter. **A rule without
   methods or paths permits everything on that host.**

3. List the names with `fnox -c "$HOME/.config/fnox/config.toml" -P agent list`. Ask the tool `get_secret` of the Model Context Protocol (MCP) server `fnox` for the
   placeholder and pass it to the command.

The proxy reloads a valid edit without a restart. Clients keep their address, certificate authority (CA), and placeholders.
An open session can't read the replaced file and so can't list the new names, but `get_secret` works. A change in a remote vault alone doesn't trigger a reload. The environment of all sessions keeps the names from the start of the daemon.

**Decision (owner, 2026-12-30):** agents look up new names themselves. **Why:** no known consumer needs a refresh before
every command. **Reopen when:** an unattended tool needs a new variable in the middle of a run.

## Withdraw a credential

Remove its rules. The proxy then stops replacing the old variable. A session can still have it and send the placeholder to a server.
**An invalid edit leaves the old rules in force.** Check `pitchfork logs agent-fnox` for a warning and test the route.

## Failed requests

- **403 with `is not set yet`:** the proxy looks up a rotated key. Retry a safe read. The owner accepts this brief
  refusal, because the old key must not serve on. Reopen this if it persists or interrupts workflows.
- **`agent-fnox` restarted:** start new sessions, and restart T3 after [its workflows finish](t3-server.md#update-or-restart).
- **A client that ignores the HTTPS proxy or its CA** gets nothing replaced.

## How it works

The daemon `agent-fnox` runs `fnox proxy run --reload` with the installed configuration in a clean environment, and
`mcp-proxy` with the relay `fnox mcp` under it. Both use fnox 1.59.0. **Never run a standalone fnox MCP server for the agents.** It
could return real values.

[`agent-env`](../../linux/dot-config/docker-compose/local-dev/agent-env.tera) saves the environment of the proxy in
`~/.local/state/agent-fnox`. Each client loads it at launch and drops all but a fixed list of its parent's variables. The
file contains the proxy's password, so keep it and the proxy address out of logs.

The [agent-requests daemon](../../linux/dot-local/bin/agent-request) checks a read descriptor for the current grant
on each request. It passes only the matching encrypted values to fnox in a private home. Project providers, imports
and proxy rules stay out. The GET uses `fnox proxy run` with the approved headers.
[fnox 1.59](https://github.com/jdx/fnox/blob/v1.59.0/docs/guide/proxy.md) leaves request bodies unchanged.
Its [push target](https://github.com/jdx/fnox/blob/v1.59.0/docs/targets/cloudflare-workers.md) writes Worker secrets.
For build variables, the daemon takes `fnox env --json` through a pipe and sends the PATCH itself.
No client receives the decryption key or the output of `fnox env`.

Atuin, tokscale, the T3 identity, and the signatures of workflows run outside the agents.

## Decisions

- **Decision (owner, 2026-12-31):** the T3 server contacts CLIProxy directly, with its own saved keys. GitHub still goes
  through fnox. **Why:** T3 checks quotas through the management API, which lists accounts. The agents' rule for
  `/v1/**` excludes it. **Reopen when:** the server needs an agent credential on that host.
- **Decision (owner, 2026-12-31):** `HF_TOKEN` serves GET and POST under `/api/spaces/` in every account, GET for the
  identity and the list of Spaces, and POST to create a repository. **Why:** agents manage Spaces. The creation route
  also covers models and datasets, so check the target account and repository before you write. **Reopen when:** the
  agent stops managing Spaces.
- **Decision (owner, 2026-12-31):** GET works on every path of `github.com` and `huggingface.co`, settings and API pages
  included (`PUBLIC_GET`). Redirects go through the rules again. **Why:** agents check links and download public models
  without a new rule each time. The marker doesn't contain a token. The proxy still forwards cookies and authorization
  headers of the client, so send public requests without credentials. **Reopen when:** a client sends session cookies,
  or a service adds a GET with side effects.
- **Decision (owner, 2026-12-30):** interactive Claude and Codex can use the full local T3 CLI. That includes its
  signing key and database. Coder sessions can't. **Why:** the owner operates T3 through them and accepts that the CLI
  can change workflows and reveal T3's own secrets. **Reopen when:** T3 changes its local authentication.
