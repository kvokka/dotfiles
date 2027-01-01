---
type: Guide
title: Plugins of the agent clients
description: Install and check the plugins of Claude and Codex on a machine, and recover when Codex refuses a plugin's hooks.
tags: [plugins, hooks, claude, codex, setup]
---

# Plugins of the agent clients

The [settings](../../home/dot-t3) choose the plugins of each client. Install them once on each machine.

| Plugin | Main clients | `claude-coder` | `codex-coder` |
| --- | --- | --- | --- |
| `engineering-principles` | On | On | On |
| `session-hold` | Off | Off | Off |
| `before-after` | Installed, off | On | On |
| `user-report` | Installed, off | Off | |
| `project-video` with `hyperframes` | Installed, off | Off | On, Linux alone |

Turn a plugin on for a chat that needs it. The next deployment turns it off again.

- **Decision (owner, 2027-01-02):** keep `session-hold` off in all four profiles. **Why:** T3 workflows don't use
  the [disk guard's messages or holds](disk-guard.md#inspect-it). **Reopen when:** a workflow needs them.
- **Decision (owner, 2026-12-29):** the main clients have no plugin for questions.
- **Decision (owner, 2026-12-21):** all required reading and writing rules come from Engineering Principles. **Why:** its
  hooks also credit rules delivered at session start. A separate skill repeated and contradicted them. **Reopen when:**
  the hooks can't verify delivery for a required file.

## Claude

Both Claude clients share `~/.claude/plugins`.

```sh
claude plugin marketplace add kvokka-agent/engineering-principles
claude plugin marketplace add kvokka/kvokka-harness-plugins
claude plugin install --scope user engineering-principles@engineering-principles
for plugin in before-after user-report project-video; do
  claude plugin install --scope user "$plugin@kvokka-harness-plugins"
done
```

Claude installs `hyperframes` with `project-video`.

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

For main Codex, also add `user-report@kvokka-harness-plugins`, `project-video@kvokka-harness-plugins`, and
`hyperframes@hyperframes`. Codex doesn't install dependencies.

### Video on Linux

The bootstrap task `bootstrap:video` installs `project-video` and `hyperframes` for `codex-coder`. To retry it, run
`mise run --global bootstrap:video` in a personal terminal. A failure stops the task and can leave earlier installs in place.

- Keep the tag and sparse paths in [the profile](../../merge/codex-coder.toml.tera) in sync with the
  [plugin's instructions](https://github.com/kvokka/kvokka-harness-plugins/tree/main/plugins/project-video#install), by hand.
- On Arm64, run `agent-browser install` in a personal terminal before you render, and check `HYPERFRAMES_BROWSER_PATH`.
  HyperFrames has no browser for it.

## Check the installation

```sh
claude plugin list --json
claude --settings ~/.t3/claude-coder/settings.json plugin list --json
CODEX_HOME=~/.t3/codex-coder codex debug prompt-input
CODEX_HOME=~/.t3/codex-coder codex
```

Compare the result with the first table. Look for `before-after:before-after` in Codex's skills, and on Linux for
`project-video:project-video` and `hyperframes:hyperframes`. In the last session, `/hooks` must list `engineering-principles`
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
