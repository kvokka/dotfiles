# The move from chezmoi to mise, on trial

This folder builds the mise layout of the dotfiles from `homedir/` and checks it against chezmoi. chezmoi still
deploys every machine. The branch is not for merging: it exists to find what breaks before the move.

- `convert.py OUTPUT_DIRECTORY` builds the layout. Run it again after `homedir/` changes.
- `overlay/` holds what has no counterpart in `homedir/`: the configs, the sources of merged files and `dotfiles-apply`.
- `compare.py` deploys with both tools into the same home, an empty and a used one, and lists the differences.
- `preview.py` reports what the move would change on this machine and changes nothing.
- `install.sh` sets up an empty machine. It refuses one that has `~/.dotfiles`.

The workflow [migration](../.github/workflows/migration.yaml) runs the comparison and the installation on Ubuntu.
The owner decided against macOS there: the Mac is checked on the Mac itself, with `preview.py` below and with
`compare.py`, which works in temporary homes.

## Where a file goes

| Folder | Config | Deployed on |
| --- | --- | --- |
| `home/` | `mise.toml` | every machine |
| `linux/` | `mise.linux.toml` | Linux |
| `macos/` | `mise.macos.toml` | macOS |

A file that differs in a few lines stays in one folder as a template with `{% if os() == "macos" %}`. Packages, tools
and daemons are split the same way in `~/.config/mise`: `config.toml`, `config.linux.toml`, `config.macos.toml`.
`config.devcontainer.toml` adds the daemons of the container.

## Preview the move on a machine

```sh
trial=$(mktemp -d) && git clone -q --depth 1 -b t3/revisit-mise-dotfiles-migration https://github.com/kvokka/dotfiles.git "$trial" && { python3 -B "$trial/migration/preview.py"; python3 -B "$trial/migration/compare.py"; } > ~/.dotfiles/.git/mise-preview-$(uname).md 2>&1
```

The report compares the sources in `~/.dotfiles` with the files of the machine. It hides the files that hold keys and
masks values that look like secrets. In `~/.dotfiles/.git` it stays out of Git, and the container sees the report of
the host.

## Known problems

- The installer of mise skips a release younger than a day. After `min_version` is raised to a newer one, a new machine
  needs `MISE_VERSION` with that version, which `install.sh` sets.
- `dot-` at the start of a source's name becomes a dot, so no script can be named `dot-something`.
- mise compares the content of a copied file, not its executable bit. After a commit that only makes a script
  executable, `mise dot apply` leaves the old file alone. `dotfiles-apply` sets the bit.
- An entry with `permissions` alone does not reach a folder that the same run creates, and inside a group it takes the
  folder's files out of the group. A `pre-dotfiles` hook makes the private folders instead.
- The daemons of mise are experimental, and only Linux turns them on. The update of oh-my-zsh runs under pitchfork there
  and under launchd on macOS.
- `mise dot diff` prints secrets. `dotfiles-apply` hides the files that hold them.
- `mise dot add --changed` also copies old files over newer sources. `dotfiles-apply` takes back one file at a time.
- `~/.oh-my-zsh` from chezmoi is not a Git clone, and a bootstrap stops at it. Move it away once per machine.
- An `absent` entry removes files and links, not folders. Run `chezmoi apply` a last time before the move.
- mise owns the whole list of Dock applications: one pinned by hand goes at the next bootstrap. An application that is
  not installed stops the bootstrap.
- `exec()` finds a tool of mise in its data folder alone. Where fnox does not answer, a template goes on without the
  key and says nothing, so `preview.py` checks each key.
- The first bootstrap has no key of fnox. `mise -C ~/.dotfiles dot apply --yes` adds the secrets once the key is there.
