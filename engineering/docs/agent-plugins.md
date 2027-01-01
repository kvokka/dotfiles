---
type: Guide
title: Plugins of the agent clients
description: Install and check the plugins of Claude and Codex on a machine, and recover when Codex refuses a plugin's hooks.
tags: [plugins, hooks, claude, codex, setup]
---

# Plugins of the agent clients

The [settings](../../home/dot-t3) choose the plugins of each client. On Linux the bootstrap installs the video plugin.
Install the others once per machine.

| Plugin | Main clients | `claude-coder` | `codex-coder` |
| --- | --- | --- | --- |
| `engineering-principles` | On | On | On |
| `before-after` | On | On | On |
| `project-video` | On | On | On |
| `hyperframes` | Off | Off | Off |

You can enable an optional plugin for a chat. The next deployment restores the table.

- **Decision (owner, 2026-12-29):** the main clients have no plugin for questions.
- **Decision (owner, 2026-12-21):** all required reading and writing rules come from Engineering Principles. **Why:** its
  hooks also credit rules delivered at session start. A separate skill repeated and contradicted them. **Reopen when:**
  the hooks can't verify delivery for a required file.

## Screenshots in chat

**Decision (owner, 2027-01-02):** Use Engineering Principles for the final answer and `before-after` for inline images.
**Why:** The owner switches tasks on a phone and a computer. Reading the screenshots again wastes the lead agent's context.

T3 displays Markdown images by path. For publication, have a helper check the pair for private data and return
only the paths and a verdict. Workers keep their own output format.

## Claude

Both Claude clients share `~/.claude/plugins`.

```sh
claude plugin marketplace add kvokka-agent/engineering-principles
claude plugin marketplace add kvokka/kvokka-harness-plugins
claude plugin install --scope user engineering-principles@engineering-principles
claude plugin install --scope user before-after@kvokka-harness-plugins
```

## Codex

Each Codex home has its own installation. Run this for `codex-coder`, then without the line `export` for main Codex:

```sh
(
export CODEX_HOME=~/.t3/codex-coder
codex plugin marketplace upgrade engineering-principles
codex plugin marketplace upgrade kvokka-harness-plugins
codex plugin add engineering-principles@engineering-principles
codex plugin add before-after@kvokka-harness-plugins
)
```

Review the image hook of `before-after` under `/hooks` in both Codex homes. It has no automatic approval.

## Video on demand

**Decision (owner, 2027-01-02):** Enable only `project-video` for video in all four Linux profiles.
**Why:** Films are rare. The agent can read the HyperFrames guides in the same session when it needs them.
**Reopen when:** The clients can load a plugin on demand without adding its skills to other sessions.

**Decision (owner, 2027-01-02):** Install Claude Code, Codex and FFmpeg on Linux only.
**Why:** The owner wants to keep both clients off the Mac, including during repository checks.
**Reopen when:** The owner wants them on the Mac.

The Linux [bootstrap task](../../home/dot-config/mise/config.toml) updates both Codex homes and the shared
Claude installation. On Linux arm64, check
`HYPERFRAMES_BROWSER_PATH`. If it is empty, run `agent-browser install` in a personal terminal.

On a machine with the old video plugin, keep HyperFrames until the upgrade.

1. Wait for the [release](https://github.com/kvokka/kvokka-harness-plugins/releases) of `project-video`
   with `prepare.py`. Refresh the marketplace and update the plugin in each home that has it
   [as the plugin describes](https://github.com/kvokka/kvokka-harness-plugins/tree/main/plugins/project-video#install).
2. Check for `prepare.py` in each updated copy. Then deploy the dotfiles and run the bootstrap.
   The profiles disable old copies of HyperFrames. The task leaves them on disk.
3. If the check for `prepare.py` fails, the marketplace lacks the new plugin. Earlier installs can remain.
   Fix the error and run `mise run --global bootstrap:video` again. Start new sessions after the upgrade.

A video request reads the guides in `~/.cache/project-video/<commit>/`. The plugin owns the release pin.
To rebuild an existing film, run `bun ci` and `bun run update` in its directory. Neither command needs a plugin.

## Check the installation

```sh
claude plugin list --json
claude --settings ~/.t3/claude-coder/settings.json plugin list --json
CODEX_HOME=~/.codex codex debug prompt-input
CODEX_HOME=~/.t3/codex-coder codex debug prompt-input
CODEX_HOME=~/.t3/codex-coder codex
```

Compare the result with the first table. Both Codex prompts should list `project-video:project-video`
and no `hyperframes:` skills. Both should list `before-after:before-after`.
In the last session, `/hooks` must list `engineering-principles`
as enabled and trusted. If an installation fails after a refresh, check that the marketplace has published the plugin.

`before-after` also needs its
[browser setup](https://github.com/kvokka/kvokka-harness-plugins/tree/main/plugins/before-after#setup) once per host.

## Hooks that Codex refuses

[`codex-trusted`](../../home/dot-local/bin/codex-trusted) verifies the plugins you trust and approves their hooks. Interactive zsh and T3 run Codex through it. In other shells, use `agent-codex` in the container and `codex-trusted` on macOS. It checks at startup, after `plugin add` and `plugin marketplace upgrade`, and before a
client of the app server lists hooks or starts, resumes, or forks a thread or a turn. A failed check blocks the request.
After an update from outside, reopen a running session.

**After a refusal,** check access to GitHub, the signature of the commit, and the installed files. Reinstall a clean copy if
you find unexpected files, links, or generated ones. For a manual review, run `command codex` and `/hooks`.

**To trust a plugin,** add it to `trusted-marketplaces.toml` of its Codex home ([main](../../linux/dot-codex/trusted-marketplaces.toml), [coder](../../home/dot-t3/codex-coder/trusted-marketplaces.toml)). **An entry authorizes all enabled hooks of the plugin,
including future commands.** Review who can publish to `main`, and pin the ID from `gh api repos/OWNER/REPO --jq .id`. Update both if the repository moves. Past approvals remain when you remove a pin.

- The plugin needs a full HTTPS checkout of `main` from GitHub, local entries in the marketplace, and `hooks/hooks.json`.
- The launcher rejects an older revision and a divergent history. It records verified ones in
  `.verified-plugin-revisions.json` of the Codex home.
- It needs Python 3.11, the native `codex` on `PATH` or in `CODEX_TRUSTED_REAL`, and `gh` with access to the repositories.
- To test it, run `mise exec -- python3 -B tests/test_codex_trusted.py`.

**Decision (owner, 2026-12-31):** trust verified updates of the configured publishers. **Why:** a pin for each hook
would interrupt the workflows on every plugin update. **Reopen when:** publishers can no longer approve commands on the
owner's behalf, or Codex supports such rules itself.
