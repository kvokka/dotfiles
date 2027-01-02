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

Run these commands beside the project's `fnox.toml` in an interactive Claude Code or Codex session.
Use the exact HTTPS address in the project's `[proxy].rules`.

```sh
fnox -c ./fnox.toml -P agent proxy rules
agent-request GET https://docs.example.org/private
```

The GET prints the status and the UTF-8 page. fnox masks the header values it inserted. Trust the site.
It can send them back in another encoding.

**The next command replaces the named build secrets.** Set `card` to the path of the
[T3 file](sandbox.md#t3-secret-cards) with the API bearer and `url` to the approved build variables URL.

```sh
agent-request PATCH "$url" < "$card"
```

The PATCH sets `is_secret` for each variable and keeps its name. It prints the status alone and requires
both a 2xx response and `success: true`. After a lost reply, check the build settings before you retry.
Neither command follows redirects. They exit with 0 on success and 1 on failure.

**Decision (owner, 2027-01-01):** Use the project's fnox rules and secrets for interactive requests.
**Why:** Agents can restore an approved route themselves without keeping a second list of paths and fingerprints.
**Reopen when:** fnox ships either [trusted project policies (#1539)](https://github.com/jdx/fnox/discussions/1539)
or [credential substitution in JSON fields (#1540)](https://github.com/jdx/fnox/discussions/1540).

Replace the local rule comparison with the trusted policy and the custom PATCH code with JSON substitution.
Remove the GET and PATCH handlers once both clients pass the delivery and refusal tests with fnox alone.
Keep the helper for the [T3 CLI](t3-server.md#cli-in-agent-sessions).

If fnox adds [secret name patterns with zero matches (#1542)](https://github.com/jdx/fnox/discussions/1542),
move repeated account routes into a shared rule. Check that the proxy starts without a matching key and that
each account's placeholder selects only its own token.

### Approve a project

1. Define the age provider and encrypted values in one `fnox.toml`, with the keys in `[profiles.agent.secrets]`.
   Add a rule per key and operation, with one exact method and path. For example, in `[proxy]`:

   ```toml
   rules = [
     { secret = "TOKEN", domain = "docs.example.org", methods = ["GET"], paths = ["/private"], header = "X-Test" },
     { secret = "TOKEN", domain = "api.example.org", methods = ["PATCH"], paths = ["/client/v4/accounts/example/builds/triggers/sample/environment_variables"] },
   ]
   ```

2. Review the entire file, including every provider. Outside the sandbox, save a regular copy of this revision
   as `~/.config/fnox/projects/sample.toml`. Use a distinct name per project. Keep it private. Imports, symlinks
   and hard links don't work. Never automate approval from a writable checkout.

3. Try the GET in an interactive session. Expect `HTTP 200` and the page.
   In the dotfiles checkout, `mise exec -- python3 -B tests/test_agent_proxy.py Requests` tests both methods and
   both coder refusals against a local HTTPS site.

Each request compares the matching rules and their secret entries with one approved copy. The same entries work in
other worktrees. Comments and unrelated changes don't matter. Restore a missing rule in the project. A new destination,
a new operation or a rotated value needs a new review. Replace the approved copy to update it, or remove it to revoke it.
A request already in flight can finish.

### Apply the change

After the [T3 runs finish](t3-server.md#update-or-restart), close the clients. From a personal shell in the container,
deploy the merged checkout with `dotfiles-apply` and run `mise install fnox`. Check `fnox --version`, then run
`pitchfork restart agent-fnox` and `pitchfork restart t3` in order. Start new sessions.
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

[fnox 1.59 replaces the entire proxy table](https://github.com/jdx/fnox/blob/v1.59.0/docs/reference/configuration.md#merge-rules)
but merges secrets by name. A project can redirect a global agent key even with `--no-defaults`.
The shared proxy therefore reads only the installed configuration.

The interactive launcher starts one [helper](../../linux/dot-local/bin/agent-request) outside Landlock for the
lifetime of the session. The [T3 CLI](t3-server.md#cli-in-agent-sessions) uses it even without an approved project.
Keep its private socket credentials in `AGENT_REQUEST` out of logs. For project requests the helper runs fnox on the
approved configuration in an isolated home. GET uses `fnox proxy run`.
The proxy leaves JSON untouched and [fnox push](https://github.com/jdx/fnox/blob/v1.59.0/docs/targets/cloudflare-workers.md)
writes Worker secrets. For build variables the helper reads `fnox env --json --keys` through a pipe and sends the PATCH.
It handles one request at a time with a 15 second deadline and a 128 KiB limit per message, including the project file.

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
