# Agent Instructions

This file holds the rules an agent must not miss and points to where the details are. Detail lives in the file next to what it describes (a README, the comment in the config): read it when a task touches that part. New detail goes there, with a pointer here, never a retelling in this file.

## Repo Shape

- This is a chezmoi dotfiles repo, not an application package.
- `.chezmoiroot` sets the chezmoi source root to `homedir`; edit managed source files there, not rendered files under `$HOME`.
- There are no repo package manifests or task-runner files discovered (`package.json`, `pyproject.toml`, `go.mod`, `Makefile`, `justfile`, `Taskfile`). Do not invent npm/pytest/go test commands.
- Some high-value tracked paths can be absent from this sparse checkout; verify missing tracked files with `git show HEAD:<path>` before concluding they do not exist.
- `origin` is `kvokka/dotfiles`; `kvokka-agent` pushes feature branches there as a collaborator and opens pull requests against `master`. A ruleset refuses deleting or rewriting `master`, and dcg refuses a force push.
- The repository's own agent hooks (dcg) are the `fw:init` template's, at the repository root outside the chezmoi source root: `.claude/settings.json`, `.codex/hooks.json` and `.agents/hooks.json` (agy); `.opencode/plugins/dcg-guard.js` and `opencode.json` for OpenCode. Keep them in step with `homedir/dot_config/fw/templates/`.

## A Fault Stays Visible

- What shows that something does not work (a message that never came, an empty or wrong output, a red check, an error in a log, a run's journal) is the evidence, and it is left as it is until its cause is fixed. Making it look right by hand (posting on an issue or a thread what a broken step lost, rewriting a result, silencing an error, loosening a check) is no repair: it hides the fault from whoever fixes it next, and is forbidden.
- When CI or a check fails during authorized work, fix its cause and run the check again. Keep the failure and its evidence visible; never make the check pass by hiding the fault or weakening it. When asked only to investigate a fault, report it without changing it or replacing what it lost.

## What Is No Longer Needed Goes

- A change that replaces or changes what the code does removes, in the same change, all it made unneeded: the old path, its helpers, schemas, settings, inputs, prompts, documents and tests, and every mention of them. A part kept only to feed the new one, when the new one has what it needs itself, is unneeded too. Cleaning out what is no longer needed matters more than writing the new code: a feature is done when nothing of what it replaced is left.
- Less code doing the same work is the aim, and removing is the way to it: code nothing calls, a test that checks what another test already checks, a test of the standard library or of a tool's own behaviour, a document or a rule about what no longer exists. What is still of use stays.

## Setup And CI

- README install command:
  ```sh
  sh -c "$(curl -fsLS get.chezmoi.io/lb)" -- init --apply --force --purge-binary --source ~/.dotfiles kvokka
  ```
- The chezmoi source is `~/.dotfiles` on the host and in the devcontainer, not the default `~/.local/share/chezmoi`: the compose file bind-mounts the host checkout there, and `chezmoi init --source` persists the path into `~/.config/chezmoi/chezmoi.yaml`. `chezmoi init` clones only when the source directory holds no git repository. Both sides apply the checked-out branch of that one checkout, so keep `master` checked out there and work on feature branches in a `git worktree`.
- Do not run install/bootstrap/`chezmoi apply` casually: they install tools, apply dotfiles, and mutate home state.
- CI lives in `.github/workflows/ci.yaml`. Push CI runs only on `master` and the `full` tag and is path-filtered (feature branches run through `pull_request`); PR CI is not path-filtered.
- `run_once_after_100_mise-bootstrap.sh` installs the mise binary (or self-updates one older than the `min_version` of `config.fw.toml`) and runs `mise bootstrap` after apply, once chezmoi has written `~/.config/mise/config.toml`. Post-tools setup (atuin, openspec stores) lives in the mise `bootstrap` task, not in extra chezmoi scripts: chezmoi scripts run with chezmoi's own `PATH`, which has no `~/.local/bin`, and `mise run` installs the whole toolset before a task.
- CI light mode passes `DOTFILES_BOOTSTRAP_SKIP=packages,user,tools,task` and `DOTFILES_BOOTSTRAP_TOOLS="chezmoi oh-my-posh fnox"` to that script.
- Full CI runs on the workflow_dispatch input `full` and on a push of the `full` tag.
- CI smoke checks are `mise --version`, `mise bootstrap status`, `~/.local/share/mise/shims/chezmoi --version`, and `~/.local/share/mise/shims/chezmoi data`.

## Steering Agents

- Before recommending or making changes to workflows or project-bootstrap, read [the review record](homedir/dot_t3/workflows/reviews.md) with `Read` or `cat homedir/dot_t3/workflows/reviews.md`. The [reading map](engineering/reading.toml) sets the scope for [Engineering Principles](homedir/dot_t3/README.md#read-before-an-edit). The record holds the owner's decisions and the engineering findings. Give relevant entries to reviewers and implementers. Take an owner decision as given: propose neither its removal nor the alternative it rejected. Record a reasoned rejection there with evidence and a condition for reopening it.
- Use [`python3 tools/t3-context.py --help`](tools/t3-context.py) to locate workflow code, dependencies, tests, prior decisions and installed differences. Share relevant context when delegating. If a change to workflows, project-bootstrap or coder profiles affects navigation, [update and verify the index](homedir/dot_t3/workflows/README.md#changing-the-workflows) in the same change.

- When the owner asks to apply a new instruction, apply it to both the [workflows](homedir/dot_t3/workflows/) and [project-bootstrap](homedir/dot_claude/skills/project-bootstrap/) in the same change. Check the skill and its templates for both new and existing projects.
- Give each agent only the instructions it needs. Select them by role, provider and task when building its brief. Keep shared profiles and prompts to rules every recipient needs. A heading or an “if this is your role” still sends the text to everyone. Check what each affected agent actually receives, including subagents.
- An agent gets an instruction of what to do, not an argument for it: a workflow's prompt, a project's rules. Most agents follow it. A rule that matters also gets a stick for the agent that does not: a hook that refuses the act and says in one line what to do instead.
- Apart from required reading, these hooks are plugins of [kvokka-harness-plugins](https://github.com/kvokka/kvokka-harness-plugins) (checkout `~/proj/work/kvokka-harness-plugins`), one plugin per concern, for Claude Code and Codex alike; this repository only enables them, e.g. for the T3 coder profiles in `homedir/dot_t3/claude-coder/settings.json.tmpl` and `homedir/dot_t3/codex-coder/modify_private_config.toml`. A request of the owner to make agents do or stop something is read in this direction: the instruction where the agent reads it, and the hook in that repository. A plugin there is general-purpose: it has no tie to a particular workflow or project and takes its settings from where it is called (a project's root, the profile that enables it). Prefer a reusable plugin to a single-purpose one when the abstraction is cheap.

## Subagents

- Delegate independent work, including investigations across runs or files and reviews that need a fresh perspective. Use the harness's native subagents where they fit and T3's `delegate_task` for other providers or settings.
- Check the provider catalog before choosing or recommending a model. Use only the latest available release in each family. For judgement use Claude Opus or Codex Astra at high effort. Give substantial Codex implementation work to Astra. Sol and Terra are separate families. Reserve Luna for routine work such as searching logs.

## Asking The Owner

- Number multiple findings, questions and proposals consistently across replies. Label options A, B, C and give an explicit recommendation with a reason. Accept a number, a choice like `2B` or a free-form comment. Ask only when needed. The user instructions for Claude and Codex share `homedir/.chezmoitemplates/session.md`.
- When the owner explains why something behaves as it does, or chooses an option, record it in the same change: the decision, its reason and when to reopen it. It goes next to the behaviour (the README of that part, or the comment at the code). For workflows and project-bootstrap it also goes under [Owner decisions](homedir/dot_t3/workflows/reviews.md#owner-decisions).
- Whatever you need from the owner (a token, a scope, an access, a decision, a step by hand) comes with where it comes from: the link to the page that issues or shows it, the exact steps or commands, and what it unblocks. The same holds for what a workflow asks the owner: its question links the issue, the pull requests, the diff and the stand it is about. The owner never has to search for what you mean.

## Verification

- Repo-local pre-commit config is `.pre-commit-config.yaml`; run hooks with:
  ```sh
  prek run
  ```
- Use [Conventional Commits](https://www.conventionalcommits.org/), e.g. `fix(git): handle empty input`. The scope is optional.
- The managed Git hooks (`pre-commit` and `commit-msg`) use the repository's `.pre-commit-config.yaml` when present, otherwise `~/.config/pre-commit/pre-commit-config.yaml`.
- Hooks include `gitleaks protect -v --redact --staged` and `rumdl-fmt`; do not bypass or weaken secret scanning.
- A test never uses a live repository, of this machine or of GitHub: not its files, its path, its name, its issues or the ids of its runs, and not through a constant of the code that names one (the test puts its own in its place). It makes the repositories it needs in a temporary folder, named `o/<name>`, and plays GitHub and T3 itself. The same goes for a trial by hand next to the live workflows. The hook `no-live-repo-in-tests` of `.pre-commit-config.yaml` refuses the names and paths.
- Show user-visible changes before and after in the PR and the reply to the owner. Show the fault in an issue. Use the `before-after:before-after` skill for repeatable terminal or browser captures on synthetic data. Plain command output may also be quoted verbatim in fenced code blocks. Show actual screenshots for UI, visual terminal behaviour and rendered GitHub comments. Never switch a shared checkout for a comparison.
- Review every image for private data before publishing. Keep images on `shots/<branch of the change>` outside the change and embed raw links pinned to the commit (`https://raw.githubusercontent.com/kvokka/dotfiles/<sha>/<file>.png`).
- A browser or a server started for a trial is stopped before the reply, by the session that started it: `agent-browser --session <name> close`, with the `AGENT_BROWSER_*` variables it was opened with, then `pgrep -a agent-browser` to see it gone.
- `.rumdl.toml` excludes `AGENTS.md`, `GEMINI.md`, `CHANGELOG.md`, `prompts/`, and `docs/**/*`, and disables `MD013` and `MD033`.

## File Formats

- Chezmoi filename prefixes are semantic: `dot_`, `private_`, `exact_`, and `executable_` affect rendered targets. Preserve them when moving or adding managed files.
- Several `.json` files are intentionally JSONC/JSON5-like. For example, `homedir/dot_config/opencode/opencode.json` contains comments and trailing commas. Do not normalize these to strict JSON unless explicitly asked.
- A managed config of a third-party tool carries only the values that differ from the tool's defaults, never a copy of its default or generated config. Check each key against the tool's source or docs, and leave out any key that equals its default. A default value is kept only when the tool would otherwise rewrite the file itself; a comment next to it names the reason. The one exception is `homedir/dot_config/ntm/config.toml`: the owner reads ntm's whole reference config there, so every default stays as a commented line and only our keys are live.
- A file holds at most 500 lines; a longer one is split by what it holds, a module or a section per concern. The hook `max-lines` of `.pre-commit-config.yaml` checks it, and names there, with its reason, each file it leaves out: a file whose length is not the author's to choose (ntm's reference config below), never code written by hand.
- Scripts, hooks and tasks call a tool directly. Never check whether it is installed (`command -v`, a fallback to a shim path, a wrapper that skips when it is missing): mise installs every tool before a task runs, or fails with its own error. Checking the installation is the job of `fw:doctor` alone. Likewise, use a tool's own output format (e.g. `--format markdown`) rather than re-rendering its JSON.
- Comments describe the setup as it is and why. They never say where or when something was fixed or broken: no upstream issue numbers, release versions, "fixed on main", "until X ships" or "the first run showed". That history belongs in the commit and PR message. Once a fix is in and works, drop the note.
- A document, a comment or a prompt carries no label of the state it describes: no version or tag of the thing it documents ("the code, version 10", "as of v2"), no count of the items it goes on to list ("three options:", "the four hooks"). The text says what is there now: the version is in the code and the count is the list. A label of this kind tells a reader nothing and is one more place to edit with every change, which no search finds. A version is named only where behaviour depends on it (a tool whose older release lacks what we use), at the one place that enforces it.

## Flywheel Agent Stack (fw)

- Off and unused: `miserc.toml` does not list `fw`. Its files (`homedir/dot_config/mise/config.fw.toml`, `homedir/dot_config/fw/`) stay until they are cleaned up; do not wire any of it into a client or a task. The exception is `fw/templates/`, the source of this repository's dcg hooks (Repo Shape).

## AI Client MCP Servers and Hooks

- No global MCP server is configured, and one user-scope hook: T3 gives every agent `t3_mcp_server_update`, by which an agent adds an MCP server to the whole environment, outside the pitchfork daemons, so a PreToolUse hook refuses it: in `~/.claude/settings.json` for Claude Code (`claude-coder` runs on top of these settings) and in both Codex configs. Claude's `permissions` hold no `ask` or `deny` rule for an `mcp__` tool: T3 takes any such rule as covering every MCP tool, so it asks before each call an MCP App makes (the drafts of `decision-form`) and, for a `deny`, refuses the call even when allowed. Reopen this when T3 matches a rule to the tool it names. A server goes straight into the client's chezmoi-managed config (`~/.claude/settings.json`, `~/.codex/config.toml`, `opencode.json`); chezmoi rewrites those files whole, so `claude mcp add -s user` or `codex mcp add` entries are dropped on the next apply.
- Every MCP server is a shared pitchfork daemon reached over HTTP, one process per container, no secret in any client config. A stdio-only server goes behind `mcp-proxy` (punkpeye's TypeScript proxy, commented out in `config.fw.toml` while unused): one child for all sessions, where `supergateway` starts one per request. Run it with `--host 127.0.0.1`: its default `::` exposes the server to the compose network. A daemon that needs a secret runs under `fnox exec`: the pitchfork supervisor keeps the environment of the process that started it, which may lack the fnox secrets. pitchfork runs each daemon through mise, so the daemon gets the current tool versions and `[env]`. A variable removed from `[env]` still lingers there until the supervisor restarts. A stopped supervisor is started again by the next pitchfork command (mise's shell hook runs one at every prompt), agent sessions included, with that process's environment. So restart the shells and agent sessions opened before the change first, or the whole container.
- A hook shared by Claude Code, Codex and agy lists each client's tool name in its matcher (`Bash|run_command`). OpenCode takes no command hooks; the fw:init template brings dcg's own OpenCode plugin.
- agy takes a PreToolUse hook that prints nothing as a deny, so a hook that stays silent on agy's input gets the matcher `Bash`, never `run_command`.
- dcg's hook self-heal is off (`self_heal_hook = false` in `homedir/dot_config/dcg/config.toml`): on every call dcg would register itself in `~/.claude/settings.json` and guard every session again.
- After `~/.codex/hooks.json` changes, Codex skips the changed hooks until they are approved once in Codex. Both Codex configs (`homedir/dot_codex/modify_private_config.toml`, `homedir/dot_t3/codex-coder/modify_private_config.toml`) are chezmoi modify-templates: an apply keeps the `[projects]` and `[hooks.state]` tables Codex writes there, so they are never copied into the source; the one pinned entry is the trust of that config's own hook, whose hash changes only with its declaration.

## T3 Code

Read the file of the part a change touches first: `homedir/dot_t3/README.md` (`~/.t3/README.md`: the server, the coder profiles `claude-coder` and `codex-coder`, the manual steps, `codex-trusted`), `homedir/dot_t3/workflows/README.md` (what the workflows share), and the `README.md` of `epic/`, `program/` and `review-loop/` next to it.

- Never run `t3 up`, `t3 service install` or `t3 update`: the server is the mise daemon `t3` of `homedir/dot_config/mise/config.devcontainer.toml.tmpl`.
- `homedir/dot_t3/claude-coder/settings.json.tmpl` must render strict JSON. Claude drops a `--settings` file it cannot parse and runs on the user settings alone.
- Edit the shared `writer`, `helper` and `docs-writing` instructions in `homedir/.chezmoitemplates/coder/`. See [subagents](homedir/dot_t3/README.md#subagents) for provider settings. Default workflow roles live in `homedir/dot_t3/workflows/lib/sessions.mjs`.
- Prefer features built into T3 or the harness. Next use deterministic code where it is reliable and inexpensive to maintain. Call an agent for judgement or when automating the task would cost too much to build or maintain. See "Changing the workflows" in `homedir/dot_t3/workflows/README.md`.
- The workflows (`homedir/dot_t3/workflows/`) change often: their code is the truth, a README may lag behind it. Check a README's claim in the code before relying on it, and bring the README up to date in the same change.
- The workflows have no backward compatibility at all: code, prompts and documents serve only the latest version. Write no shim, fallback or note for a run of an older version, keep no copy of an old version (a second file, a list of versions), and remove any you find.
- Before you change a workflow or its `lib/`, read "Changing the workflows" in `homedir/dot_t3/workflows/README.md`: how its tests run, when its `version` is raised, and what becomes of unfinished runs. A change is applied, and the server restarted, only once no run of the workflows is unfinished (`t3 workflow list`): name those runs for the owner.
- The skills `epic` and `review-loop` start runs from a chat. Edit them in `homedir/dot_claude/skills/`. Codex links to them from `homedir/dot_agents/skills/`, as it does for `project-bootstrap`.

## Local Dev Compose

- `homedir/dot_config/docker-compose/local-dev/README.md` describes local compose as the devcontainer replacement.
- The zsh aliases wrap `docker-compose -f "$HOME/.config/docker-compose/local-dev/docker-compose.yml"` through `dc`.
- Compose entrypoint applies dotfiles in the container and creates the OpenCode worktree symlink, so compose operations are not inspection-only.
- The entrypoint applies the dotfiles to a fresh `home` volume (its `run_once` script bootstraps), and the `console` service (`DOTFILES_BOOTSTRAP_CONTAINER`) runs `mise bootstrap` once per new container on an existing volume, marked by `/var/lib/dotfiles-bootstrapped` outside the volume.
- In a console container with the cgroup tree, a command of an agent T3 starts (Claude Code, Codex) runs in a cgroup of its own, limited in memory and tasks, and a terminal in one as a whole: a command that runs away is killed alone and reports why on stderr (`cg-cmd`, "A command that runs away" in that README). Do not answer that report by running the command again.
- Shell commands of `claude-coder` run under nono, which refuses every path its profile (`homedir/dot_config/nono/profiles/agent-cmd.json`) does not list. A tool or workflow that needs a new path in `~` gets it there, with its reason ("What a command may touch" in that README).
- The host `~/.dotfiles` is mounted at `/home/ubuntu/.dotfiles` and passed as `--source` to the entrypoint's chezmoi one-liner. Keep it outside `~/.local`: docker creates the parent directories of a nested bind mount inside the `home` volume as root, which breaks mise writing to `~/.local`.
