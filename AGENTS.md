# Agent Instructions

This file holds the rules an agent must not miss and points to where the details are. Detail lives in the file next to what it describes (a README, the comment in the config): read it when a task touches that part. New detail goes there, with a pointer here, never a retelling in this file.

## Repo Shape

- This is a dotfiles repo deployed with `mise dotfiles`, not an application package.
- `home/` goes to every machine, `linux/` and `macos/` to one platform. [Where a file goes](README.md#where-a-file-goes) says how names, templates and merged files work. Edit these sources, not the deployed files under `$HOME`.
- `home/dot-config/mise` is the one set of mise files: tools, packages, daemons and what is deployed where. It is deployed to `~/.config/mise` as a copy. Never add a second set, such as a `mise.toml` in the root, and never link `~/.config/mise` into the checkout: a mistake in the working tree would then break every shell, daemon and agent at once, on the host and in the container.
- The repositories in `~/proj/work` are working copies. The owner's rule: the dotfiles do everything for the work there to run, and depend on none of it, nor do the T3 workflows. What a daemon, a hook, a link or a bootstrap needs from a repository gets a clone of its own in `[bootstrap.repos]`, at the default path of the tool that reads it, apart from where it is developed.
- `origin` is `kvokka/dotfiles`; `kvokka-agent` pushes feature branches there as a collaborator and opens pull requests against `master`. A ruleset refuses deleting or rewriting `master`.

## A Fault Stays Visible

- What shows that something does not work (a message that never came, an empty or wrong output, a red check, an error in a log, a run's journal) is the evidence, and it is left as it is until its cause is fixed. Making it look right by hand (posting on an issue or a thread what a broken step lost, rewriting a result, silencing an error, loosening a check) is no repair: it hides the fault from whoever fixes it next, and is forbidden.
- When CI or a check fails during authorized work, fix its cause and run the check again. Keep the failure and its evidence visible; never make the check pass by hiding the fault or weakening it. When asked only to investigate a fault, report it without changing it or replacing what it lost.

## What Is No Longer Needed Goes

- A change that replaces or changes what the code does removes, in the same change, all it made unneeded: the old path, its helpers, schemas, settings, inputs, prompts, documents and tests, and every mention of them. A part kept only to feed the new one, when the new one has what it needs itself, is unneeded too. Cleaning out what is no longer needed matters more than writing the new code: a feature is done when nothing of what it replaced is left.
- Less code doing the same work is the aim, and removing is the way to it: code nothing calls, a test that checks what another test already checks, a test of the standard library or of a tool's own behaviour, a document or a rule about what no longer exists. What is still of use stays.

## Setup And CI

- README install command:
  ```sh
  git clone https://github.com/kvokka/dotfiles.git ~/.dotfiles
  mkdir -p ~/.config && cp -R ~/.dotfiles/home/dot-config/mise ~/.config/
  curl -fsSL https://mise.run | sh
  ~/.local/bin/mise bootstrap --yes
  ```
- The checkout is `~/.dotfiles` on the host and in the devcontainer: the compose file bind-mounts the host's there. Both sides deploy its checked-out branch, so keep `master` checked out there and work on feature branches in a `git worktree`. `dotfiles-apply -C <worktree>` deploys the files of a worktree.
- Do not run `mise bootstrap`, `mise dot apply` or `dotfiles-apply` casually: they install tools, deploy dotfiles, and mutate home state. `mise dot diff` prints secrets.
- CI lives in `.github/workflows/ci.yaml`. Push CI runs only on `master` and the `full` tag and is path-filtered (feature branches run through `pull_request`); PR CI is not path-filtered.
- Rely on the order of `mise bootstrap` and its hooks; write no script around it. A shell starts the daemons that `~/.config/mise` declares, so that folder arrives together with the files they read: deploy with `dotfiles-apply` before a bootstrap, and keep every deployed file out of a folder that a bootstrap clones. Post-tools setup (atuin) is the mise task `bootstrap`. An entry whose template runs a tool of `[tools]`, such as fnox, sets `requires_tools = true`. No check for the version of mise: an old one may fail.
- The owner's rule: everything in JavaScript or TypeScript uses Bun by default. Bun is the one JavaScript runtime and package manager here: call `bun`, never `npm`, `npx` or `pnpm`. `node` is [a shim over it](home/dot-local/bin/node) for the tools of others. A project that needs the real Node or pnpm pins it in its own mise configuration.
- CI light mode passes `--skip packages,user,tools,task` to `mise bootstrap`.
- Full CI runs on the workflow_dispatch input `full` and on a push of the `full` tag.
- `.github/workflows/hooks.yaml` runs both sets of Git hooks, the tests among them, on every file when a pull request opens or leaves draft. A program that a test needs and `hooks.toml` lacks goes to `tests/prepare.sh`.
- `.github/workflows/laws-and-docs.yaml` comments on a pull request with the changes to `engineering/` and the known vulnerabilities of the tools. It never blocks ([Updates of the tools](README.md#updates-of-the-tools)).
- CI checks the bootstrap and that every dotfile is in place, compares the installed `~/.local/bin/codex-trusted` with its source, and runs `tests/test_codex_trusted.py`.

## Steering Agents

- Give each agent only the instructions it needs. Select them by role, provider and task when building its brief. Keep shared profiles and prompts to rules every recipient needs. A heading or an “if this is your role” still sends the text to everyone. Check what each affected agent actually receives, including subagents.
- An agent gets an instruction of what to do, not an argument for it. Most agents follow it. A rule that matters also gets a stick for the agent that does not: a hook that refuses the act and says in one line what to do instead.
- Apart from required reading, these hooks are plugins of [kvokka-harness-plugins](https://github.com/kvokka/kvokka-harness-plugins) (checkout `~/proj/work/kvokka-harness-plugins`), one plugin per concern, for Claude Code and Codex alike; this repository only enables them, e.g. for the T3 coder profiles in `home/dot-t3/claude-coder/settings.json` and `merge/codex-coder.toml.tera`. A request of the owner to make agents do or stop something is read in this direction: the instruction where the agent reads it, and the hook in that repository. A plugin there is general-purpose: it has no tie to a particular workflow or project and takes its settings from where it is called (a project's root, the profile that enables it). Prefer a reusable plugin to a single-purpose one when the abstraction is cheap.

## Subagents

- Delegate independent work, including investigations across runs or files and reviews that need a fresh perspective. Use the harness's native subagents where they fit and T3's `delegate_task` for other providers or settings.
- Check the provider catalog before choosing or recommending a model. Use only the latest available release in each family. For judgement use Claude Opus or Codex Astra at high effort. Give substantial Codex implementation work to Astra. Sol and Terra are separate families. Reserve Luna for routine work such as searching logs.

## Asking The Owner

- Number multiple findings, questions and proposals consistently across replies. Label options A, B, C and give an explicit recommendation with a reason. Accept a number, a choice like `2B` or a free-form comment. Ask only when needed.
- A report on a commit, a push or a pull request gives its link and only what went wrong: a check that failed or was skipped, a step left undone.
- A server started for the owner listens on `0.0.0.0` and the first free port from 6100 to 6299. Give its address on the host: `http://localhost:`, then the value of `HOST_PORT_PREFIX` (may be empty) and the port.
- When the owner explains why something behaves as it does, or chooses an option, record it in the same change: the decision, its reason and when to reopen it. It goes next to the behaviour (the README of that part, or the comment at the code).
- Whatever you need from the owner (a token, a scope, an access, a decision, a step by hand) comes with where it comes from: the link to the page that issues or shows it, the exact steps or commands, and what it unblocks. The same holds for what a workflow asks the owner: its question links the issue, the pull requests, the diff and the stand it is about. The owner never has to search for what you mean.

## Verification

- The hooks of this repository are in `hk.pkl`; hk adds the global ones of `home/dot-config/hk/config.pkl` ([Git hooks](README.md#git-hooks)). Run both sets as they are in the checkout:
  ```sh
  HK_CONFIG_DIR=$PWD/home/dot-config/hk hk check --all
  ```
- A hook that every repository needs goes to the global set and its tool to `home/dot-config/mise/conf.d/hooks.toml`, which holds `[tools]` alone: the CI of the projects reads both files, so moving or renaming one breaks it. A command that a project calls itself, such as `check-markers`, never goes there: the project declares it in its own `mise.toml`.
- Use [Conventional Commits](https://www.conventionalcommits.org/), e.g. `fix(git): handle empty input`. The scope is optional.
- The managed Git hooks (`pre-commit` and `commit-msg`) run hk through mise with the deployed global set.
- Hooks include `gitleaks` and `rumdl_format`; do not bypass or weaken secret scanning.
- A test never uses a live repository, of this machine or of GitHub: not its files, its path, its name, its issues or the ids of its runs, and not through a constant of the code that names one (the test puts its own in its place). It makes the repositories it needs in a temporary folder, named `o/<name>`, and plays GitHub and T3 itself.
- Show user-visible changes before and after in the PR and the reply to the owner. Show the fault in an issue. Use the `before-after:before-after` skill (its plugin is off in the main clients: enable it first) for repeatable terminal or browser captures on synthetic data. Plain command output may also be quoted verbatim in fenced code blocks. Show actual screenshots for UI, visual terminal behaviour and rendered GitHub comments. Never switch a shared checkout for a comparison.
- Review every image for private data before publishing. Keep images on `shots/<branch of the change>` outside the change and embed raw links pinned to the commit (`https://raw.githubusercontent.com/kvokka/dotfiles/<sha>/<file>.png`).
- A browser or a server started for a trial is stopped before the reply, by the session that started it: `agent-browser --session <name> close`, with the `AGENT_BROWSER_*` variables it was opened with, then `pgrep -a agent-browser` to see it gone.
- `.rumdl.toml` excludes `AGENTS.md`, `CLAUDE.md`, `CHANGELOG.md`, `prompts/`, and `docs/**/*`, and disables `MD013` and `MD033`.

## File Formats

- `dot-` in a source name and the suffix `.tera` are semantic, and so is the executable bit of a script. Preserve them when moving or adding files. An entry with `permissions` alone in a group takes the whole folder out of the group: a private folder belongs to the hook `pre-dotfiles`.
- Several `.json` files are intentionally JSONC/JSON5-like. For example, `linux/dot-config/nono/profiles/agent-cmd.json` contains comments. Do not normalize these to strict JSON unless explicitly asked.
- A managed config of a third-party tool carries only the values that differ from the tool's defaults, never a copy of its default or generated config. Check each key against the tool's source or docs, and leave out any key that equals its default. A default value is kept only when the tool would otherwise rewrite the file itself; a comment next to it names the reason.
- A file holds at most 500 lines; a longer one is split by what it holds, a module or a section per concern. The hook `max_lines` of `hk.pkl` checks it.
- Scripts, hooks and tasks call a tool directly. Never check whether it is installed (`command -v`, a fallback to a shim path, a wrapper that skips when it is missing): mise installs every tool before a task runs, or fails with its own error. Likewise, use a tool's own output format (e.g. `--format markdown`) rather than re-rendering its JSON.
- Comments describe the setup as it is and why. They never say where or when something was fixed or broken: no upstream issue numbers, release versions, "fixed on main", "until X ships" or "the first run showed". That history belongs in the commit and PR message. Once a fix is in and works, drop the note.
- A document, a comment or a prompt carries no label of the state it describes: no version or tag of the thing it documents ("the code, version 10", "as of v2"), no count of the items it goes on to list ("three options:", "the four hooks"). The text says what is there now: the version is in the code and the count is the list. A label of this kind tells a reader nothing and is one more place to edit with every change, which no search finds. A version is named only where behaviour depends on it (a tool whose older release lacks what we use), at the one place that enforces it.

## AI Client MCP Servers and Hooks

- No global MCP server is configured, and one user-scope hook: T3 gives every agent `t3_mcp_server_update`, by which an agent adds an MCP server to the whole environment, outside the pitchfork daemons, so a PreToolUse hook refuses it: in `~/.claude/settings.json` for Claude Code (`claude-coder` runs on top of these settings) and in both Codex configs. Claude's `permissions` hold no `ask` or `deny` rule for an `mcp__` tool: T3 takes any such rule as covering every MCP tool, so it asks before each call an MCP App makes and, for a `deny`, refuses the call even when allowed. Reopen this when T3 matches a rule to the tool it names. A server goes straight into the client's config in this repository. An apply rewrites `~/.claude/settings.json` whole and drops what was added there. It merges `~/.codex/config.toml`, so an entry of `codex mcp add` stays: the owner chose the merge to keep the trust hashes Codex writes. Reopen this when unwanted servers appear there.
- Every MCP server is a shared pitchfork daemon reached over HTTP, one process per container, no secret in any client config. A stdio-only server goes behind `mcp-proxy` (punkpeye's TypeScript proxy, `npm:mcp-proxy`): one child for all sessions, where `supergateway` starts one per request. Run it with `--host 127.0.0.1`: its default `::` exposes the server to the compose network. A daemon that needs a secret runs under `fnox exec`: the pitchfork supervisor keeps the environment of the process that started it, which may lack the fnox secrets. pitchfork runs each daemon through mise, so the daemon gets the current tool versions and `[env]`. A variable removed from `[env]` still lingers there until the supervisor restarts. A stopped supervisor is started again by the next pitchfork command (mise's shell hook runs one at every prompt), agent sessions included, with that process's environment. So restart the shells and agent sessions opened before the change first, or the whole container.
- A hook shared by Claude Code, Codex and agy lists each client's tool name in its matcher (`Bash|run_command`). OpenCode takes no command hooks.
- agy takes a PreToolUse hook that prints nothing as a deny, so a hook that stays silent on agy's input gets the matcher `Bash`, never `run_command`.
- After `~/.codex/hooks.json` changes, Codex skips the changed hooks until they are approved once in Codex. Both Codex configs (`merge/codex.toml.tera`, `merge/codex-coder.toml.tera`) are merged: an apply sets their keys and keeps what Codex writes there, such as `[projects]` and `[hooks.state]`; the one pinned entry is the trust of that config's own hook, whose hash changes only with its declaration.

## T3 Code

Prefer features built into T3 or the harness. Next use deterministic code where it is reliable and inexpensive to maintain. Call an agent for judgement or when automating the task would cost too much to build or maintain.

Before working on T3, read each matching README section up to the next heading. Skip unrelated sections.

- Either coder profile or a shared control → [check both `claude-coder` and `codex-coder`](home/dot-t3/README.md#check-the-coder-profiles). For nono, including a new path a tool or workflow needs, also follow [Coder sandbox](home/dot-t3/README.md#coder-sandbox) to the profiles, local-dev section and tests.
- Provider settings or plugins → relevant entries in [The coder profiles](home/dot-t3/README.md#the-coder-profiles). Keep `home/dot-t3/claude-coder/settings.json` strict JSON. For language, include [The owner's language](home/dot-t3/README.md#the-owners-language).
- Setup or plugins → relevant [manual steps](home/dot-t3/README.md#manual-steps-once-per-machine). For plugins include [installation checks](home/dot-t3/README.md#check-installed-plugins) and any affected [Engineering Principles](home/dot-t3/README.md#read-before-an-edit), [video skills](home/dot-t3/README.md#video-skills) or [Codex hook trust (`codex-trusted`)](home/dot-t3/README.md#codex-plugin-hooks) instructions.
- T3 settings or `binaryPath` → [Layout](home/dot-t3/README.md#layout). Launchers, fnox or proxy → [Agent credentials](home/dot-t3/README.md#agent-credentials). T3 Connect, identity or volumes → [Environments and new volumes](home/dot-t3/README.md#environments-and-new-volumes).
- Server operations → [The server](home/dot-t3/README.md#the-server). Use the [mise daemon](home/dot-config/mise/config.devcontainer.toml). Never run `t3 up`, `t3 service install` or `t3 update`.
- Workflow settings, updates or any T3 restart (including binary changes) → [The workflows](home/dot-t3/README.md#the-workflows). Report unfinished runs to the owner and wait for them to finish before restarting. Workflows and their skills belong to `kvokka/t3-workflows`.

## Local Dev Compose

- `macos/dot-config/docker-compose/local-dev/README.md` describes local compose as the devcontainer replacement.
- The zsh aliases wrap `docker-compose -f "$HOME/.config/docker-compose/local-dev/docker-compose.yml"` through `dc`.
- Compose entrypoint applies dotfiles in the container, so compose operations are not inspection-only.
- The `console` service (`DOTFILES_BOOTSTRAP_CONTAINER`) runs `mise bootstrap` once per new container, marked by `/var/lib/dotfiles-bootstrapped` outside the volume. On an old volume it skips the dotfiles. The other services wait for it.
- In a console container with the cgroup tree, a command of an agent T3 starts (Claude Code, Codex) runs in a cgroup of its own, limited in memory and tasks, and a terminal in one as a whole: a command that runs away is killed alone and reports why on stderr (`cg-cmd`, "A command that runs away" in that README). Do not answer that report by running the command again.
- `disk-guard` removes unused folders of `/tmp` and holds or kills the session that fills the disk ("A disk that fills up" in that README). Keep nothing in `/tmp` that must outlast a day.
- The host `~/.dotfiles` is mounted at `/home/ubuntu/.dotfiles` and the entrypoint bootstraps from it. Keep it outside `~/.local`: docker creates the parent directories of a nested bind mount inside the `home` volume as root, which breaks mise writing to `~/.local`.
