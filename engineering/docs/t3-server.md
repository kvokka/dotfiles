---
type: Guide
title: T3 server
description: Restart or update the T3 server without losing runs, change its settings and bring an environment back on a new volume.
tags: [t3, server, workflows, identity]
---

# T3 server

- **Container:** the daemon `t3` of [`config.devcontainer.toml`](../../home/dot-config/mise/config.devcontainer.toml)
  runs the server on port 3773 once `agent-fnox` reports ready. Pair a client with `t3 pair`. Never run `t3 up` or `t3
  service install`, which need systemd, or `t3 update`, which installs a copy the daemon doesn't run.
- **macOS:** the desktop app `t3-code` runs its own server on the same `userdata/`.

## Update or restart

**A restart stops running turns, and ends every run whose workflow version no longer exists.** A change of the T3 binary
restarts the server too. List the unfinished runs first:

```sh
for state in running waiting paused; do t3 workflow list --status "$state"; done
```

Name them for the owner and wait until the lists come back empty. Then update the workflows by hand:

```sh
git -C ~/.t3/workflows pull --ff-only
mise exec bun -- ~/.t3/workflows/install.sh
pitchfork restart t3
```

`pitchfork logs t3` shows `Workflows registered` with the versions.

## CLI in agent sessions

**Decision (owner, 2027-01-02):** Reuse the interactive session's `agent-request` helper to start the T3 CLI in a
fresh sandbox for each request. **Why:** T3 replaces `server-runtime.json` and the SQLite side files. Landlock
retains grants on the old files, so even a running server can look stopped.

After `dotfiles-apply`, open a new interactive Claude, Codex or T3 terminal session. Run `t3 workflow questions`
as usual. A client in a T3 terminal shares the terminal's helper. Neither coder gets it.

The [launcher](../../linux/dot-config/docker-compose/local-dev/agent-env.tera) puts a
[wrapper](../../linux/dot-config/docker-compose/local-dev/agent-bin/t3) first on the session's `PATH`.
The [helper](../../linux/dot-local/bin/agent-request) checks the command again and runs the installed binary with
[its own profile](../../linux/dot-config/nono/profiles/agent-t3.json) and a clean environment. It keeps the
launcher's thread ID. No project chooses the binary, the profile or the address of the server.

**Decision (owner, 2027-01-02):** The CLI reads and writes Node's compile cache in `~/.cache/t3code`, although agents can
change it. **Why:** The container is a place to work, not a defence against hostile agents, so speed comes first. On
2027-01-02 `t3 workflow questions` of T3 0.1.18 took a median of 351 ms with the cache and 417 ms without it, in 12 runs
each in the container. **Reopen when:** untrusted code enters the container.

- The helper handles `workflow` commands except `hooks`, plus `usage`, `environment list`, `theme show`,
  `thread show` and `mcp url`. It forwards both output streams and the exit status.
- Other commands, an explicit `--base-dir`, a custom `T3CODE_HOME` or a development server use the CLI in the
  caller's sandbox. A plugin that opens T3 files itself still needs a new session after T3 replaces them.
- The helper handles one request at a time, including [project credentials](agent-credentials.md#how-it-works).
  It accepts up to 128 KiB per request and streams larger replies. If a call times out after 15 seconds or loses
  its reply, check the run before trying again. A write may have reached the server.

## Workflows

`review-loop`, `epic`, and `program` come from [kvokka/t3-workflows](https://github.com/kvokka/t3-workflows), which describes
them. They need Linux. The dotfiles add:

- The clone `~/.t3/workflows`, the default path of T3. The bootstrap creates it and runs its `install.sh`. Development
  happens in another clone.
- `~/.config/t3-workflows/settings.toml` with the coder profiles, the owner's language, and the signing key. It says how to
  connect a repository to the `/t3` commands on issues.
- The hook `read-only.mjs` in `codex-coder`, which stops writes in sessions that a workflow starts for reading.

## Settings

T3 rewrites `userdata/settings.json` itself, so mise merges the pinned keys of
[`t3-settings.json.tera`](../../merge/t3-settings.json.tera) into it. T3 expands no variables there. The addresses and IDs
of the proxy entries come from `[vars]` in `home/dot-config/mise/config.toml`, and mise also names the files in
`userdata/secrets` by them. To rename an entry, change `t3_generator_id` or `t3_usage_id`. Leave the `_field` variables
alone unless T3 renames the secret field.

A new `binaryPath` of a provider can interrupt turns. Wait for its sessions to end and deploy from a separate terminal.

The deployment writes the keys of the text generator and of the usage limit source from fnox (`MY_CLI_LLM_PROXY_API_KEY`,
`MY_CLI_PROXY_MANAGEMENT_PASSWORD`). Without a key in fnox, it keeps the file. Enter a new one in T3's Settings.

## Environments and new volumes

A new container on the old `home` volume keeps everything. A new volume (`dcrebuild`, a new computer) starts without
threads, projects, and clients. With a saved identity, the devices of the owner's T3 Connect account find the
[environment](container.md#named-environments) again. A client paired with `t3 pair` has to pair again.

An identity consists of the environment's ID, its key pair, and the credential of its T3 Connect link. The fnox profile `t3`
stores one under the name of each environment in capitals.

- **Save** it after **each** `t3 connect`, which revokes the saved credential. Then commit the configuration it names:

  ```sh
  t3 connect
  bun ~/.t3/identity.mjs save
  ```

- **Restore:** the daemon does it before the server starts, on a T3 without an ID alone.

- **No usable identity:** T3 starts as a new environment, and `pitchfork logs t3` says why.

- **Run one container for each name.** Otherwise they take the tunnel from each other.

- **Webhooks** of the workflows go to the environment with T3 Connect whose daemon started last.

- Sign in to the account again on a new volume. A saved refresh token would expire.

- **Decision (owner, 2026-12-25):** the identity alone outlasts the volume. **Reopen when:** the threads must outlast it
  too. `userdata/` then needs a volume of its own.

- **Decision (owner, 2026-12-25):** missing secrets never stop T3 or the container. **Why:** the owner can set up an
  environment without them. A forgotten key then gives a new environment. **Reopen when:** that happens unnoticed.
