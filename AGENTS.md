# Agent instructions

Rules for agents that work in this repository. The [guides](README.md#guides) explain each part. Before you work on one,
read its page. Skip the others. Put a new detail on that page and link to it from here if an agent would break something without it.

## Repository layout

- The tool mise deploys `home/` to every machine and `linux/` and `macos/` to one platform. Edit these sources, never the deployed
  files. See [file placement](engineering/docs/deployment.md#file-placement).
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
- Keep `master` in `~/.dotfiles`, which the host and the container share. Use a `git worktree` for a feature branch.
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

- Run `mise run check` before you push. See [its parts](engineering/docs/hooks-and-checks.md#checks-of-this-repository).
- Add a program the tests need to `mise.toml`, or to `tests/prepare.sh` if mise can't declare it.
- A hook that every repository needs goes to `home/dot-config/hk/config.pkl` and its tool to
  `home/dot-config/mise/conf.d/hooks.toml`. The pipelines of the projects read these paths, so never move or rename the
  files. Keep `hooks.toml` to `[tools]`.
- Never use a live repository in a test, including its files, path, name, issues, and the IDs of its runs. If a constant of
  the code refers to one, replace the constant in the test. Create the repositories in a temporary folder, name them
  `o/<name>`, and let the test answer for GitHub and T3.
- Show a visible change before and after, in the pull request and in the reply to the owner. Use the skill
  `before-after:before-after` with synthetic data. Quote plain command output in a code block. Take a screenshot of an
  interface, a terminal's appearance or a GitHub comment. Embed each image by path in the main answer.
  Keep its pixels out of the lead agent's context. Give the privacy check before publication to a helper.
- Look for private data in every image before you publish it. Keep the images on the branch `shots/<branch of the change>`
  and link the raw files by commit: `https://raw.githubusercontent.com/kvokka/dotfiles/<sha>/<file>.png`.
- Close a browser you opened for a trial with `agent-browser --session <name> close` and the same `AGENT_BROWSER_*`
  variables. Then run `pgrep -a agent-browser` to see that it stopped.

## Work with the owner

- Label the options of a question A, B and C, so that the owner can answer with a number and a letter.

- When edits remain, give the owner one [change report](engineering/docs/agent-plugins.md#change-reports).
  Lead with the problem and outcome. Follow with checks, gaps and links. Include commits and accepted work
  from helpers. Helpers keep their caller's format.

- For a status update alone, give the commit or pull request link and any failures, skipped checks or unfinished work.
  Answer ordinary questions without a report.

- When the owner chooses an option or explains a behaviour, record it in the same change on the page of that behaviour,
  in one to three sentences: `**Decision (owner, <date>):** what applies. **Why:** the reason. **Reopen when:** the event.`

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
  `merge/codex-coder.toml.tera`. Keep the [disk guard's hook](engineering/docs/disk-guard.md#session-hook) beside its daemon.
- Use a native subagent where one fits. Use `delegate_task` of T3 for another provider or other settings.
- Look into the provider catalog before you choose or recommend a model. Take the latest release of each family. For
  judgement use Claude Opus or Codex Astra at high effort, for a large implementation in Codex use Astra, and for routine
  work such as searching logs use Luna. Treat Sol and Terra as separate families.
- Before you add a Model Context Protocol (MCP) server or a hook that more than one client reads, read the
  [guide to both](engineering/docs/mcp-servers.md).

## T3 Code

Prefer a feature of T3 or the harness. Next, use deterministic code if it works reliably without much maintenance. Call an agent
for judgement, or when automation would cost too much to build or maintain.

- Never run `t3 up`, `t3 service install` or `t3 update`. The daemon `t3` of mise runs the server.
- Before you restart T3 or replace its binary, [report unfinished runs](engineering/docs/t3-server.md#update-or-restart) to
  the owner and wait for them to finish.
- Change and test [both coder profiles](engineering/docs/coder-profiles.md#change-a-profile) together.
- Workflows and their skills belong to `kvokka/t3-workflows`.

## Container

- Don't use a compose command to look around. The entrypoint applies the dotfiles, which changes the home folder.
- Never repeat a command that `cg-cmd` stopped. Its message on stderr gives the
  [limit](engineering/docs/command-limits.md).
- Keep nothing in `/tmp` that must last longer than a day. The [disk guard](engineering/docs/disk-guard.md) deletes it.
