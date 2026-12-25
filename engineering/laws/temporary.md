---
type: Laws
groups: [core]
title: Temporary decisions
description: Follow short-lived owner decisions and check when they end.
---

## Engineering Principles marketplace

👑 Use `kvokka-agent/engineering-principles` for Claude Code, Codex and their T3 coder profiles.

- **Why** The owner scheduled the move back to `kvokka` for the start of 2027.
- **Until** 2026-12-31 inclusive.
- **Undo** On 2027-01-01, switch the marketplace to `kvokka/engineering-principles` in both clients and both
  coder profiles. Update the [installation instructions](../../homedir/dot_t3/README.md#manual-steps-once-per-machine)
  and refresh the installed marketplaces.

## Loop Manager in the T3 settings

👑 Keep the `unset` of `loop-manager` in the [T3 settings template](../../homedir/dot_t3/private_userdata/modify_settings.json).

- **Why** T3 has already saved the retired provider, and the template's merge would keep it. One `chezmoi apply` on each
  machine drops it for good.
- **Until** 2026-12-31 inclusive.
- **Undo** From 2027-01-01, check that `~/.t3/userdata/settings.json` has no `loop-manager` under `providerInstances`.
  Then remove the `unset` line and its comment from the template, and this entry. If the provider is still there, ask
  the owner to run `chezmoi apply` on that machine first.
