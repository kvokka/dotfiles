# The dotfiles

One owner's settings, tools, and services, deployed with [mise](https://mise.jdx.dev/dotfiles.html).

## Installation

You need Git, curl, and an account that can use `sudo`. The last command installs the packages, files, tools, and system
settings.

```bash
git clone https://github.com/kvokka/dotfiles.git ~/.dotfiles
mkdir -p ~/.config && cp -R ~/.dotfiles/home/dot-config/mise ~/.config/
curl -fsSL https://mise.run | sh
~/.local/bin/mise bootstrap --yes
```

On macOS, mise asks for the `sudo` password when it creates `/opt/homebrew` and when a cask runs a `pkg` installer.
`export SUDO_PASSWORD="your_password_here"` sets it in advance.

## Daily use

| Task | Command |
| --- | --- |
| Deploy a change and answer for each file edited on the machine | `dotfiles-apply` |
| Deploy one file or folder | `dotfiles-apply ~/.config/zed` |
| Install what the configuration added, after `dotfiles-apply` | `mise bootstrap --skip dotfiles` |
| See what would change. The output contains secrets. | `mise dot diff` |

`home/` goes to every machine, `linux/` and `macos/` to one platform.

## Guides

| Task | Page |
| --- | --- |
| Place a file, resolve an edit on the machine | [Deployment](engineering/docs/deployment.md) |
| Add a hook, run the checks, install everything in CI | [Git hooks, checks and updates](engineering/docs/hooks-and-checks.md) |
| Add a credential for yourself | [Secrets](engineering/docs/secrets.md) |
| Add a credential for an agent | [Agent credentials](engineering/docs/agent-credentials.md) |
| Start the container, add an environment, publish a port | [Development container](engineering/docs/container.md) |
| Explain a killed command | [Limits of agent commands](engineering/docs/command-limits.md) |
| Explain a full disk or files gone from `/tmp` | [Disk guard](engineering/docs/disk-guard.md) |
| Act on an alert, report a new kind of problem | [Pager](engineering/docs/pager.md) |
| Explain a permission error of an agent | [Agent sandbox](engineering/docs/sandbox.md) |
| Restart or update T3, restore an environment | [T3 server](engineering/docs/t3-server.md) |
| Change a coder profile | [Coder profiles](engineering/docs/coder-profiles.md) |
| Install plugins of Claude and Codex | [Plugins](engineering/docs/agent-plugins.md) |
| Add a Model Context Protocol (MCP) server | [Tool servers and hooks](engineering/docs/mcp-servers.md) |

## Git hooks

The hook manager [hk](https://hk.jdx.dev) runs the [global hooks](home/dot-config/hk/config.pkl) on each commit in every repository of the
machine, together with those of the repository's own `hk.pkl`. See how to
[add hooks to a project](engineering/docs/hooks-and-checks.md#hooks-of-a-project).

## License

See the [license](LICENSE).
