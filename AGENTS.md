# Agent instructions

The rules of this repository for agents, and where to find the details. Each detail stays with the part it describes. A README
or a comment contains it. Read it when a task touches that part. Put a new detail there and link to it from here.

## Repository layout

- `mise dotfiles` deploys this repository to a home folder. `home/` goes to every machine, `linux/` and `macos/` to one
  platform. [File placement](README.md#file-placement) explains names, templates, and merged files. Edit these
  sources, never the deployed files.
- `home/dot-config/mise` holds everything the dotfiles install. A machine gets it as a copy at `~/.config/mise`. Never
  link that folder to the checkout. A mistake in the working tree would then break every shell, daemon, and agent
  at once.
- `mise.toml` and `tasks.toml` in the root serve the checks of this repository. The dotfiles don't deploy them.
- The owner's rule for the repositories in `~/proj/work`: the dotfiles provide what that work needs, and neither the
  dotfiles nor the T3 workflows depend on it. When a daemon, a hook, a link or a bootstrap needs a repository, add a clone
  of its own to `[bootstrap.repos]`, at the default path of the tool that reads it.
- The remote `origin` points to `kvokka/dotfiles`. `kvokka-agent` pushes feature branches there as a collaborator and opens
  pull requests to `master`. A ruleset refuses to delete or rewrite `master`.

## Deployment

- Never run `mise bootstrap`, `mise dot apply` or `dotfiles-apply` to look around. They install tools and change the
  home folder. `mise dot diff` prints secrets.
- The host and the container share the checkout `~/.dotfiles` and deploy its current branch. Keep `master` there and use a
  `git worktree` for a feature branch. `dotfiles-apply -C <worktree>` deploys the files of a worktree.
- Rely on the order of `mise bootstrap` and its hooks instead of a script around it. A shell starts the daemons
  that `~/.config/mise` declares, so deploy that folder together with the files they read: `dotfiles-apply` first,
  then the bootstrap. Keep deployed files out of a folder that the bootstrap clones.
- Set `requires_tools = true` on an entry whose template runs a tool from `[tools]`, such as fnox.
- By the owner's rule, Bun runs all JavaScript and TypeScript and installs its packages. Call `bun`, never `npm`, `npx` or
  `pnpm`. [A shim](home/dot-local/bin/node) answers for `node` when a tool of someone else calls it. A project that needs
  Node or pnpm pins it in its own `mise.toml`.

## File formats

- `dot-` at the start of a source name, the suffix `.tera` and the executable bit of a script have a meaning. Keep them
  when you move or add a file.
- An entry of a group with `permissions` alone takes the whole folder out of the group. Create a private folder in
  the hook `pre-dotfiles`.
- Some `.json` files, such as `linux/dot-config/nono/profiles/agent-cmd.json`, contain comments. Keep them, because
  the application that reads the file accepts them.
- Keep a default value in the configuration of a tool if the tool would otherwise rewrite the file. Give that reason in a
  comment beside it.
- In a script of the dotfiles, call each tool directly without a check that it exists. The bootstrap installs the tools
  first or fails. Use a format the tool prints itself, such as `--format markdown`, before you convert its JSON.

## Checks

- Run `mise run check` before you push. [Checks of this repository](README.md#checks-of-this-repository) lists its parts,
  and [Continuous integration](README.md#continuous-integration) the workflows.
- Add a program the tests need to `mise.toml`, or to `tests/prepare.sh` if mise can't declare it.
- A hook that every repository needs goes to `home/dot-config/hk/config.pkl` and its tool to
  `home/dot-config/mise/conf.d/hooks.toml`. The pipelines of the projects read these paths, so never move or rename the
  files. Keep `hooks.toml` to `[tools]`.
- Write commit titles as [Conventional Commits](https://www.conventionalcommits.org/), such as
  `fix(git): handle empty input`. You can omit the scope.
- Never use a live repository in a test, including its files, path, name, issues, and the IDs of its runs. If a constant of
  the code refers to one, replace the constant in the test. Create the repositories in a temporary folder, name them
  `o/<name>`, and let the test answer for GitHub and T3.
- Show a visible change before and after, in the pull request and in the reply to the owner. Use the skill
  `before-after:before-after` with synthetic data. The main clients keep its plugin off, so enable it first. Quote plain
  command output in a code block. Take a screenshot of an interface, a terminal's appearance or a GitHub comment.
- Look for private data in every image before you publish it. Keep the images on the branch `shots/<branch of the change>`
  and link the raw files by commit: `https://raw.githubusercontent.com/kvokka/dotfiles/<sha>/<file>.png`.
- Close a browser you opened for a trial with `agent-browser --session <name> close` and the same `AGENT_BROWSER_*`
  variables. Then run `pgrep -a agent-browser` to see that it stopped.

## Work with the owner

- Label the options of a question A, B and C, so that the owner can answer with a number and a letter.
- Report a commit, a push or a pull request with its link and what went wrong, such as a failed or skipped check
  or a step left undone. Leave out the rest.
- When the owner chooses an option or explains a behaviour, record the decision, its reason and when to reopen it beside
  that behaviour in the same change. Attribute it to the owner in words.
- Let a server for the owner listen on `0.0.0.0` and the first free port from 6100 to 6299. Give its address on the host.
  It consists of `http://localhost:`, the value of `HOST_PORT_PREFIX` if set, and the port.

## Agents and models

- Limit the instructions of an agent to those its role, provider, and task need. Keep shared profiles and prompts to
  rules that every recipient needs, and check what each agent and subagent receives.
- When the owner asks to make agents do or stop something, write the instruction where the agent reads it. Add a hook that
  refuses the act and says what to do instead.
- Put such hooks into [kvokka-harness-plugins](https://github.com/kvokka/kvokka-harness-plugins), one plugin for each
  concern. Support both Claude Code and Codex. Keep a plugin independent of any workflow and let it take its settings from
  the project or profile that enables it. Enable it for the coders in `home/dot-t3/claude-coder/settings.json` and
  `merge/codex-coder.toml.tera`.
- Use a native subagent where one fits. Use `delegate_task` of T3 for another provider or other settings.
- Look into the provider catalog before you choose or recommend a model. Take the latest release of each family. For
  judgement use Claude Opus or Codex Astra at high effort, for a large implementation in Codex use Astra, and for routine
  work such as searching logs use Luna. Treat Sol and Terra as separate families.
- Before you add a Model Context Protocol (MCP) server or a hook that more than one client reads, read the
  [guide to both](engineering/docs/mcp-servers.md).

## T3 Code

Prefer a feature of T3 or the harness. Next, use deterministic code if it works reliably without much maintenance. Call an agent
for judgement, or when automation would cost too much to build or maintain.

Before you work on T3, read the README sections that match the task. Skip the others.

| Task | Read |
| --- | --- |
| A coder profile or a control both share | [Check the coder profiles](home/dot-t3/README.md#check-the-coder-profiles), always for both |
| The sandbox nono, or a new path a tool or workflow needs | [Coder sandbox](home/dot-t3/README.md#coder-sandbox) and the profiles, guide and tests it links |
| Provider settings or plugins | [The coder profiles](home/dot-t3/README.md#the-coder-profiles) |
| Language | [The owner's language](home/dot-t3/README.md#the-owners-language) |
| Setup or plugins of a machine | [Manual steps](home/dot-t3/README.md#manual-steps-once-per-machine) and [Check installed plugins](home/dot-t3/README.md#check-installed-plugins) |
| Engineering Principles | [Read before an edit](home/dot-t3/README.md#read-before-an-edit) |
| Video | [Video skills](home/dot-t3/README.md#video-skills) |
| Trust in the hooks of Codex | [Codex plugin hooks](home/dot-t3/README.md#codex-plugin-hooks) |
| T3 settings or `binaryPath` | [Layout](home/dot-t3/README.md#layout) |
| Launchers, fnox or the proxy | [Agent credentials](home/dot-t3/README.md#agent-credentials) |
| T3 Connect, identity or volumes | [Environments and new volumes](home/dot-t3/README.md#environments-and-new-volumes) |
| The server | [The server](home/dot-t3/README.md#the-server) |
| Workflows, updates or a restart of T3 | [The workflows](home/dot-t3/README.md#the-workflows) |

- Keep `home/dot-t3/claude-coder/settings.json` strict JSON.
- Never run `t3 up`, `t3 service install` or `t3 update`. The [mise daemon](home/dot-config/mise/config.devcontainer.toml)
  runs the server.
- Before you restart T3 or replace its binary, report unfinished runs to the owner and wait for them to finish.
- Workflows and their skills belong to `kvokka/t3-workflows`.

## Container

The [guide to the container](macos/dot-config/docker-compose/local-dev/README.md) describes the compose file, which
replaces a devcontainer.

- Don't use a compose command to look around. The entrypoint applies the dotfiles, which changes the home folder.
- Never repeat a command that `cg-cmd` stopped. Its message on stderr gives the limit. See
  [A command that runs away](macos/dot-config/docker-compose/local-dev/README.md#a-command-that-runs-away).
- `disk-guard` deletes unused folders of `/tmp` and holds or stops the session that fills the disk. Keep nothing in `/tmp`
  that must last longer than a day. See
  [A disk that fills up](macos/dot-config/docker-compose/local-dev/README.md#a-disk-that-fills-up).
- Keep the checkout `~/.dotfiles` outside `~/.local`. Docker would create the parent folders of the mount as root, and mise
  could no longer write there.
