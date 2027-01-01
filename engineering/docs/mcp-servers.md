---
type: Guide
title: Tool servers and hooks of the agent clients
description: Add a Model Context Protocol (MCP) server to the agent clients as a shared daemon, or a hook for more than one client.
tags: [mcp, hooks, pitchfork, claude, codex]
---

# Tool servers and hooks of the agent clients

The agent clients share the Model Context Protocol (MCP) servers of the container.

## Add a server

Run each MCP server as a daemon of pitchfork that every session reaches over HTTP. One process serves the
container, and no client configuration holds a secret. Write the server into the configuration of each client in this
repository.

- Put a server that speaks stdio alone behind `mcp-proxy` (`npm:mcp-proxy`). It runs one child for all sessions.
  `supergateway` starts one for each request.
- Pass `--host 127.0.0.1` to `mcp-proxy`. Its default, `::`, opens the server to the compose network.
- Run a daemon that needs a secret under `fnox exec`. The supervisor of pitchfork keeps the environment of the process
  that started it, which can lack the secrets.

Through mise, pitchfork starts each daemon with the current versions of the tools and the current `[env]`.
A variable you remove from `[env]` stays with the supervisor until it restarts. The next command of pitchfork starts a
stopped supervisor again with its own environment, and the shell hook of mise runs one at each prompt. Restart
the shells and agent sessions from before the change first, or the whole container.

## Changes to a client's configuration

An apply rewrites `~/.claude/settings.json` as a whole and drops what someone added there. It merges
`~/.codex/config.toml`, so an entry of `codex mcp add` stays.

**Decision (owner):** merge the file of Codex. **Why:** in that file, Codex records the trust in its hooks. **Reopen when:** servers
nobody wanted appear in it.

Both configurations of Codex, `merge/codex.toml.tera` and `merge/codex-coder.toml.tera`, set their own keys and keep the
rest, such as `[projects]` and `[hooks.state]`. They also pin the trust in the hooks they declare. Change a hook and its
hash together: `tests/test_coder_profiles.py` asks Codex whether it trusts each of them.

## Refusal of `t3_mcp_server_update`

The clients have no global MCP server. T3 gives every agent the tool `t3_mcp_server_update`, which adds a server to the whole
environment and bypasses the daemons. A `PreToolUse` hook refuses it in `~/.claude/settings.json`, which `claude-coder`
also reads, and in both configurations of Codex.

Keep rules for `mcp__` tools out of `ask` and `deny` in Claude's `permissions`. T3 applies such a rule to every MCP tool:
it asks before each call of an MCP app, and with a `deny` rule it refuses the call. Reopen this when T3 matches a rule to
the tool it names.

## Hooks for more than one client

- List the tool name of each client in the matcher, as in `Bash|run_command`. OpenCode takes no command hooks.
- The client agy treats a `PreToolUse` hook without output as a refusal. If a hook can end without output on its input, use
  the matcher `Bash` instead of `run_command`.
- After a change of `~/.codex/hooks.json`, Codex skips the changed hooks until someone approves them once in Codex.
