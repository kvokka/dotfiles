---
type: Guide
title: Agent credentials
description: Give the agents in the container a credential through the fnox proxy, find its placeholder and withdraw it.
tags: [secrets, fnox, proxy, agents]
---

# Agent credentials

For credentials from fnox, agents send a placeholder. The proxy puts the value in on approved routes alone.
[T3 secret cards](sandbox.md#t3-secret-cards) can give interactive agents the value itself.

Start a client with `claude` or `codex` in personal zsh and with `agent-claude` or `agent-codex` elsewhere, as T3 does. A
vendor binary started directly skips the proxy and the [sandbox](sandbox.md).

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
`mcp-proxy` with the relay `fnox-agent mcp` under it. The bootstrap builds `fnox-agent` from a pinned revision for the reload. Switch
to the regular binary once its release passes the proxy tests. **Never run a standalone fnox MCP server for the agents.** It
could return real values.

[`agent-env`](../../linux/dot-config/docker-compose/local-dev/agent-env.tera) saves the environment of the proxy in
`~/.local/state/agent-fnox`. Each client loads it at launch and drops all but a fixed list of its parent's variables. The
file contains the proxy's password, so keep it and the proxy address out of logs.

Atuin, tokscale, the T3 identity, and the signatures of workflows run outside the agents. Project fnox files can't add a
grant.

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
