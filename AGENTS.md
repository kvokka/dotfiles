# Agent Instructions

## Repo Shape

- This is a chezmoi dotfiles repo, not an application package.
- `.chezmoiroot` sets the chezmoi source root to `homedir`; edit managed source files there, not rendered files under `$HOME`.
- There are no repo package manifests or task-runner files discovered (`package.json`, `pyproject.toml`, `go.mod`, `Makefile`, `justfile`, `Taskfile`). Do not invent npm/pytest/go test commands.
- Some high-value tracked paths can be absent from this sparse checkout; verify missing tracked files with `git show HEAD:<path>` before concluding they do not exist.
- `origin` is `kvokka/dotfiles`; `kvokka-agent` pushes feature branches there as a collaborator and opens pull requests against `master`. A ruleset refuses deleting or rewriting `master`, and dcg refuses a force push.
- The repository's own agent hooks (dcg) are the `fw:init` template's, at the repository root outside the chezmoi source root: `.claude/settings.json`, `.codex/hooks.json` and `.agents/hooks.json` (agy); `.opencode/plugins/dcg-guard.js` and `opencode.json` for OpenCode. Keep them in step with `homedir/dot_config/fw/templates/`.

## Setup And CI

- README install command:
  ```sh
  sh -c "$(curl -fsLS get.chezmoi.io/lb)" -- init --apply --force --purge-binary --source ~/.dotfiles kvokka
  ```
- The chezmoi source is `~/.dotfiles` on the host and in the devcontainer, not the default `~/.local/share/chezmoi`: the compose file bind-mounts the host checkout there, and `chezmoi init --source` persists the path into `~/.config/chezmoi/chezmoi.yaml`. `chezmoi init` clones only when the source directory holds no git repository. Both sides apply the checked-out branch of that one checkout, so keep `master` checked out there and work on feature branches in a `git worktree`.
- Do not run install/bootstrap/`chezmoi apply` casually: they install tools, apply dotfiles, and mutate home state.
- CI lives in `.github/workflows/ci.yaml`. Push CI is path-filtered; PR CI is not.
- `run_once_after_100_mise-bootstrap.sh` installs the mise binary (or self-updates one older than the `min_version` of `config.fw.toml`) and runs `mise bootstrap` after apply, once chezmoi has written `~/.config/mise/config.toml`. Post-tools setup (atuin, openspec stores) lives in the mise `bootstrap` task, not in extra chezmoi scripts: chezmoi scripts run with chezmoi's own `PATH`, which has no `~/.local/bin`, and `mise run` installs the whole toolset before a task.
- CI light mode passes `DOTFILES_BOOTSTRAP_SKIP=packages,user,tools,task` and `DOTFILES_BOOTSTRAP_TOOLS="chezmoi oh-my-posh fnox"` to that script.
- Full CI runs on the workflow_dispatch input `full` and on a push of the `full` tag.
- CI smoke checks are `mise --version`, `mise bootstrap status`, `~/.local/share/mise/shims/chezmoi --version`, and `~/.local/share/mise/shims/chezmoi data`.

## Verification

- Repo-local pre-commit config is `.pre-commit-config.yaml`; run hooks with:
  ```sh
  prek run
  ```
- The managed git hook uses repo-local `.pre-commit-config.yaml` when present, otherwise falls back to `~/.config/pre-commit/pre-commit-config.yaml`.
- Hooks include `gitleaks protect -v --redact --staged` and `rumdl-fmt`; do not bypass or weaken secret scanning.
- `.rumdl.toml` excludes `AGENTS.md`, `GEMINI.md`, `CHANGELOG.md`, `prompts/`, and `docs/**/*`, and disables `MD013` and `MD033`.

## File Formats

- Chezmoi filename prefixes are semantic: `dot_`, `private_`, `exact_`, and `executable_` affect rendered targets. Preserve them when moving or adding managed files.
- Several `.json` files are intentionally JSONC/JSON5-like. For example, `homedir/dot_config/opencode/opencode.json` contains comments and trailing commas. Do not normalize these to strict JSON unless explicitly asked.
- A managed config of a third-party tool carries only the values that differ from the tool's defaults, never a copy of its default or generated config. Check each key against the tool's source or docs, and leave out any key that equals its default. A default value is kept only when the tool would otherwise rewrite the file itself; a comment next to it names the reason. The one exception is `homedir/dot_config/ntm/config.toml`: the owner reads ntm's whole reference config there, so every default stays as a commented line and only our keys are live.
- Scripts, hooks and tasks call a tool directly. Never check whether it is installed (`command -v`, a fallback to a shim path, a wrapper that skips when it is missing): mise installs every tool before a task runs, or fails with its own error. Checking the installation is the job of `fw:doctor` alone. Likewise, use a tool's own output format (e.g. `--format markdown`) rather than re-rendering its JSON.
- Comments describe the setup as it is and why. They never say where or when something was fixed or broken: no upstream issue numbers, release versions, "fixed on main", "until X ships" or "the first run showed". That history belongs in the commit and PR message. Once a fix is in and works, drop the note.

## Flywheel Agent Stack (fw)

- Off and unused: `miserc.toml` does not list `fw`. Its files (`homedir/dot_config/mise/config.fw.toml`, `homedir/dot_config/fw/`, the Agent Mail hooks `am-hook` and `am-subagent` among them) stay until they are cleaned up; do not wire any of it into a client or a task. The exception is `fw/templates/`, the source of this repository's dcg hooks (Repo Shape).

## AI Client MCP Servers and Hooks

- No global MCP server or user-scope hook is configured. One goes straight into the client's chezmoi-managed config (`~/.claude/settings.json`, `~/.codex/config.toml`, `opencode.json`); chezmoi rewrites those files whole, so `claude mcp add -s user` or `codex mcp add` entries are dropped on the next apply.
- Every MCP server is a shared pitchfork daemon reached over HTTP, one process per container, no secret in any client config. A stdio-only server goes behind `mcp-proxy` (punkpeye's TypeScript proxy, commented out in `config.fw.toml` while unused): one child for all sessions, where `supergateway` starts one per request. Run it with `--host 127.0.0.1`: its default `::` exposes the server to the compose network. A daemon that needs a secret runs under `fnox exec`: the pitchfork supervisor keeps the environment of the process that started it, which may lack the fnox secrets. pitchfork runs each daemon through mise, so the daemon gets the current tool versions and `[env]`. A variable removed from `[env]` still lingers there until the supervisor restarts. A stopped supervisor is started again by the next pitchfork command (mise's shell hook runs one at every prompt), agent sessions included, with that process's environment. So restart the shells and agent sessions opened before the change first, or the whole container.
- A hook shared by Claude Code, Codex and agy lists each client's tool name in its matcher (`Bash|run_command`). OpenCode takes no command hooks; the fw:init template brings dcg's own OpenCode plugin.
- agy takes a PreToolUse hook that prints nothing as a deny, so a hook that stays silent on agy's input gets the matcher `Bash`, never `run_command`.
- dcg's hook self-heal is off (`self_heal_hook = false` in `homedir/dot_config/dcg/config.toml`): on every call dcg would register itself in `~/.claude/settings.json` and guard every session again.
- After `~/.codex/hooks.json` changes, Codex skips the changed hooks until they are approved once in Codex; then copy its new `[hooks.state]` entries into `homedir/dot_codex/private_config.toml.tmpl`.

## T3 Code

- The T3 Code server (`t3`, `github:pingdotgg/t3code`) is the pitchfork daemon `t3` of `homedir/dot_config/mise/config.devcontainer.toml.tmpl` (`fnox exec -- t3 serve --port 3773 --lan`, compose publishes 3773); `fnox exec` gives it and its agents the secrets of the fnox profile, so a new secret needs a restart of the daemon. It runs the mise-pinned version, and its `watch` restarts it when mise installs another one. Never run `t3 up`, `t3 service install` or `t3 update`: the first two need systemd, the last installs into `~/.t3/runtime`, which the daemon does not run.
- On macOS T3 Code is the desktop app (`brew-cask:t3-code` in `config.macos.toml`), which runs its own local server with the same `~/.t3/userdata`. `homedir/dot_t3/private_userdata/` serves both and holds the settings (a `modify_` template that merges the pinned keys into the file t3 rewrites; the text generator's `baseUrl` comes from `.my_cli_llm_proxy.url`) and the themes. Secrets stay in `~/.t3/userdata/secrets`: the generator's API key is entered once in Settings, and T3 Connect is linked once with `t3 connect`.

### Coder profiles and workflows

- `claude-coder` and `codex-coder` are T3 provider instances (`providerInstances` of the settings template) for agents that work alone: `homedir/dot_t3/claude-coder/settings.json` is passed to Claude with `--settings`, `homedir/dot_t3/codex-coder/` is the `CODEX_HOME` of Codex. Both enable the plugins of `kvokka/kvokka-harness-plugins`; a variable a plugin reads goes in the `env` of the Claude settings or in the `environment` of the Codex instance. The Claude settings file is strict JSON: Claude drops a `--settings` file it cannot parse whole (a trailing comma is enough) and runs the session on the user settings alone.
- Their prompt cache is short on purpose, to keep cache writes cheap: 5 minutes for Claude (`promptCacheTtl`, `subagentPromptCacheTtl`), 30 minutes for Codex, which is the API's own and has no setting. The `cache-warm` plugin tells the agents the lifetime (`CACHE_WARM_TTL`), so keep it equal to the real one.
- Each profile defines its own subagents in its harness's native form, the same text in both: the `expert` on a stronger model and the `helper` on a cheaper one, whose report the caller checks. For Claude they are the agents of the local plugin `homedir/dot_t3/claude-coder/plugin/` (`coder:expert`, `coder:helper`; `--plugin-dir` in the instance's `launchArgs`), for Codex the roles of `homedir/dot_t3/codex-coder/agents/`. Codex tells its agents not to pick a model in `spawn_agent`, so a role's model is fixed in its file.
- Ponytail is on in both profiles, for the coder and the subagents that write code (`PONYTAIL_SUBAGENT_MATCHER`; the read-only search agents go without). Codex skips untrusted plugin hooks silently, so T3 runs it through `codex-trusted` (`homedir/.chezmoiexternal.yaml.tmpl` fetches it from kvokka-harness-plugins): at each start it trusts the hooks of the installed plugins of the marketplaces in `CODEX_TRUSTED_MARKETPLACES` (the instance's `environment`), and refuses to start Codex when one stays untrusted. It writes `[hooks.state]` itself, so the Codex config template pins none. The manual steps and this mechanism are in `homedir/dot_t3/README.md` (`~/.t3/README.md`).
- T3 workflows are `homedir/dot_t3/workflows/`: T3 loads the top-level files only, `lib/` holds what workflows share, and a folder named as a workflow holds its own pieces (prompts). T3 reloads a changed top-level file by itself; a change of an imported file needs a restart of the `t3` daemon. Raise a workflow's `version` when its body changes.
- `epic` builds one feature in several repositories at once and `program` builds a large goal milestone by milestone, each milestone as an epic; `homedir/dot_t3/workflows/epic/README.md` describes both, read it before changing them. The root repository names its repositories in `epic.json` and starts the system for QA with the scripts `stack-up` and `stack-down` of its `t3.json`. An epic gives every repository its own run of `review-loop` in a worktree on the branch `epic/<id>`; the interfaces between repositories (seams) are built before those loops start, and what a repository needs from another while it works is a request on the epic's board in T3's store (`lib/requests.mjs`), never a message between agents. A workflow starts a workflow of another file by its name through the CLI (`child` of `lib/shell.mjs`): the engine's `invoke` takes only a definition of the same file. Nothing is merged, except that `program` moves its own branches `program/<id>` forward, and nothing is pushed unless a run is given `issue`, an issue of the root repository. An epic then reports there: the plan as a comment, a sub-issue in each repository with a task, and at the end the pushed branches, a pull request per repository and the list of them. A program makes each milestone a sub-issue of its issue, runs the milestone's epic with `push: false` (no pull request for a milestone alone), pushes `program/<id>` and closes the milestone's issues when it is merged, and opens the pull requests from `program/<id>` in the run that ends it. GitHub is reached with `gh` in each repository's own checkout (`lib/github.mjs`), since the engine's `issues` service has no sub-issues; each of its calls looks for what it would make before it writes, so a step that runs twice makes nothing twice.
- `review-loop` takes a task through rounds of a coder, the project's full CI and a reviewer. The CI command is the script named `ci` of the `t3.json` at the root of the project's repository. It works in the place of the thread that starts it (its worktree, or the project's checkout) and sends that thread a summary of the whole task at the end. Only an item that breaks something named (a "done when" criterion of the task, a rule, what a real user gets) blocks a review, and when the score stalls the owner is asked to accept the work, go on or stop. `continue` starts a new run with an ended run's history, which a run keeps in T3's store: `t3 workflow show` cuts a step's result to 8000 characters. The skill `review-loop` (`homedir/dot_claude/skills/`, `homedir/dot_agents/skills/`) starts a run from a chat, in the chat's place or in a new worktree or thread the user asks for (by default a new worktree from the chat's branch, to merge into the default branch).

## Local Dev Compose

- `homedir/dot_config/docker-compose/local-dev/README.md` describes local compose as the devcontainer replacement.
- The zsh aliases wrap `docker-compose -f "$HOME/.config/docker-compose/local-dev/docker-compose.yml"` through `dc`.
- Compose entrypoint applies dotfiles in the container and creates the OpenCode worktree symlink, so compose operations are not inspection-only.
- The entrypoint applies the dotfiles to a fresh `home` volume (its `run_once` script bootstraps), and the `console` service (`DOTFILES_BOOTSTRAP_CONTAINER`) runs `mise bootstrap` once per new container on an existing volume, marked by `/var/lib/dotfiles-bootstrapped` outside the volume.
- The host `~/.dotfiles` is mounted at `/home/ubuntu/.dotfiles` and passed as `--source` to the entrypoint's chezmoi one-liner. Keep it outside `~/.local`: docker creates the parent directories of a nested bind mount inside the `home` volume as root, which breaks mise writing to `~/.local`.
