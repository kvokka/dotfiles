---
type: Guide
title: Development container
description: Start the development container on a Mac, run a second environment beside it and publish a port to the host.
tags: [container, docker, environments, ports]
---

# Development container

A compose file runs the development container on a Mac.

```sh
dcupb   # build the image and start the container
dce     # wait for its setup, then open a shell in it
```

`dcup` returns before the setup ends. `dce` shows the log of a failed setup and opens the shell anyway.

The [compose file and the `dc` commands](../../macos/dot-config/docker-compose/local-dev) go to macOS alone. The
[programs for the container](../../linux/dot-config/docker-compose/local-dev) go to Linux alone.

**Decision (owner, 2026-12-30):** each platform receives its own files alone. **Why:** no machine gets what it can't
use. **Reopen when:** a Linux machine becomes the host.

## A new container

A new container keeps the `home` volume and gets a new root filesystem, so `console` runs `mise bootstrap` once in it (`dcupb`, `up --force-recreate`). The mark `/var/lib/dotfiles-bootstrapped` prevents a second run.

- The host and the container share the checkout `~/.dotfiles`. Keep the mount outside `~/.local`. Docker creates the
  parent folders of a nested mount as root, and mise could no longer write there.
- The bootstrap deploys the dotfiles on a new volume alone, because a half-edited checkout must not overwrite a working
  home. If the first bootstrap fails, `~/.config/dotfiles-unfinished` stays and the next start deploys them again.
- The other services share the volume and wait for `console`. Set `DOTFILES_BOOTSTRAP_CONTAINER` for `console` alone.
- Run `dcupb` after a change of the Dockerfile, the entrypoint, the capabilities, or the seccomp profile.

## Seccomp profile

[`seccomp.json`](../../macos/dot-config/docker-compose/local-dev/seccomp.json) is the default profile of Docker plus `mount`
and `unshare`, with which the [agent sandbox](sandbox.md#how-it-works) hides paths. Both calls give no rights outside a
namespace of the caller. To take a newer release of the
[default profile](https://github.com/moby/profiles/tree/main/seccomp), change the tag and run this in the folder of the file:

```sh
curl -fsS https://raw.githubusercontent.com/moby/profiles/seccomp/v0.3.0/seccomp/default.json |
  jq -c '.syscalls |= [{names: ["mount", "unshare"], action: "SCMP_ACT_ALLOW"}] + .' > seccomp.json
```

## Named environments

An environment consists of a container and its own volumes. Its name appears as the hostname and in T3, and selects the
[T3 identity](t3-server.md#environments-and-new-volumes). It defaults to `MacDevContainer`.

```sh
dcenv Second 1   # the dc commands of this shell act on Second, its ports start with 1
dcupb
dcenv            # back to MacDevContainer
```

- **A second environment on one host** needs a port prefix from 1 to 5. With 1, T3 listens at `localhost:13773` and sshd at
  `ssh -p 12222 docker-container`. The prefix covers `console` alone, so run the profile services in one environment at a
  time.
- **Another host** doesn't need a prefix. Set its default name with `export DEV_ENV=<name>` in
  `~/.config/zshrc.d/000-dev-env.zsh`, which the dotfiles leave alone.
- **Names** contain letters, digits, and hyphens. Names that differ in capitals alone conflict.
- **Missing SSH keys** in `~/.secrets/ssh` of the host: `dc` names them. The container then runs without fnox secrets, a saved T3 identity, or SSH access from the host. Add the key and run `dcup`.

**`dcwipe` and `dcrebuild` delete the volumes of the chosen environment**, including uncommitted work in `~/proj/work`.

**Decision (owner, 2026-12-30):** the prompt shows the environment name. **Why:** a task can have an environment of its
own across repositories. **Reopen when:** services within one environment need distinct labels.

## Ports for agents

Let a server for the host listen on `0.0.0.0` and a port from 6100 to 6299. Port 6100 becomes `localhost:6100` on the
host, or `localhost:16100` with the prefix 1. The container knows the prefix as `HOST_PORT_PREFIX`.
The host publishes the range on its own `127.0.0.1`, because most such servers have no password.
