---
type: Guide
title: Coder profiles
description: Change a setting, plugin or limit of the T3 coder profiles for Claude and Codex, and test it in both.
tags: [t3, claude, codex, agents, profiles]
---

# Coder profiles

T3 runs `claude-coder` and `codex-coder` as provider instances for agents that work alone. The workflows use them.

| | `claude-coder` | `codex-coder` |
| --- | --- | --- |
| Settings | [`settings.json`](../../home/dot-t3/claude-coder/settings.json), passed with `--settings` | [`codex-coder.toml.tera`](../../merge/codex-coder.toml.tera), merged into its own `CODEX_HOME` |
| On top of the user's settings | Yes. Turn off there what the coder must not get. | No |
| Variables of a plugin | `env` in the file | `environment` of the instance |
| Rules of a project | `CLAUDE.md` or `AGENTS.md`, whichever exists | The same |

Keep `settings.json` strict JSON. Claude drops a file it can't parse, even for a trailing comma, and runs on the user's
settings alone.

## Change a profile

Trace and test the same operation in both profiles: launch settings, shell, and native tools. Fix gaps in the same change.
Cover differences between the providers in the [profile tests](../../tests/test_coder_profiles.py).

For access to files, read the [sandbox](sandbox.md). Native tools use `agent-session` and shell commands `agent-cmd`. Claude's
`Read` and `Edit` rules repeat the ban on Cargo's credentials, because native tools bypass the shell. Test native tools at
[both entry points](../../tests/test_agent_proxy.py) and the shell in [its own tests](../../tests/test_cg_cmd.py).

- **Skills and tools a session can't use** stay off, because each request pays for them. The profiles turn off the skills made
  for a chat with the owner. Codex would otherwise read `epic` for an epic's reviewers.
- **Model:** keep the name `opus`, so that Claude Code chooses the release. Pin one if the name stops selecting the intended
  model. Leave the model out of Codex's `spawn_agent` call.
- **Claude's Code Mode:** the profile doesn't request it, because it refuses a session that T3 starts.
- **Worktrees of Claude's subagents** lie in `.claude/worktrees/` and start at the commit of the session. Don't copy `target`
  there. The subagent would build into the session's `target`. Codex doesn't make worktrees for subagents.

## Decisions

- **Decision (owner, 2026-12-29):** 600k tokens of context for Claude and 400k for Codex. The harness chooses when to
  compact. No plugin warns or stops a session. Never propose a lower limit. **Why:** the owner accepts that Codex costs
  double past 272k.
- **Decision (owner, 2026-12-14):** short sessions. The workflows start new ones and don't resume one that waited.
  **Why:** the cache of Claude expires after five minutes, and the next turn pays for the whole context again. Codex
  costs double past 272k.
- **Decision (owner, 2026-12-29):** the profiles define no subagents. A session uses those of its harness.
- **Decision (owner, 2026-12-31):** no client has a global instructions file (`~/.codex/AGENTS.md`,
  `~/.claude/CLAUDE.md`). **Why:** `claude-coder` would read it too. What an agent must know goes in the project's
  `AGENTS.md`.
- **Decision (owner, 2026-12-10):** `gate-guard` stays off in both profiles. **Why:** a coder may run the whole suites
  that the gate runs between its sessions.
- **Decision (owner, 2026-12-31):** the main Linux clients answer in Russian in the style of Луркоморье. A workflow
  session uses the [owner's language](../../home/dot-config/mise/config.toml) (`owner_language`) for text the owner
  reads as written, and English for everything else. **Why:** agents work best in English, and an instruction to write
  another language spreads to everything the session passes on. A provider's setting covers the whole session, so
  `claude-coder` clears it and the prompts of the workflows decide by field. **Reopen when:** a coder starts to share
  the chat client's settings.
