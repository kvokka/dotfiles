# The home of T3 Code

T3 Code keeps its settings and state here. The dotfiles deploy their part from `home/dot-t3/`.
From a deployed copy of this page, open the links in `~/.dotfiles/engineering/docs/`.

- `userdata/` contains T3's settings, themes, and secrets.
- `claude-coder/` and `codex-coder/` contain the settings of the coder profiles.
- `identity.mjs` saves the identity of an environment and restores it.

| Task | Page |
| --- | --- |
| Restart or update the server, change its settings, restore an environment | [T3 server](../../engineering/docs/t3-server.md) |
| Change a coder profile | [Coder profiles](../../engineering/docs/coder-profiles.md) |
| Install or check plugins | [Plugins of the agent clients](../../engineering/docs/agent-plugins.md) |
| Give an agent a key | [Agent credentials](../../engineering/docs/agent-credentials.md) |

## Set up a machine

1. Check that fnox has the [keys of the proxy entries](../../engineering/docs/t3-server.md#settings).
2. Run `t3 connect` and [save the identity](../../engineering/docs/t3-server.md#environments-and-new-volumes).
3. Install the [plugins](../../engineering/docs/agent-plugins.md).
