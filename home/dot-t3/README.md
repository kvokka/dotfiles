# ~/.t3

T3 Code's home. The dotfiles (kvokka/dotfiles, `home/dot-t3/`) write everything here except the state T3 keeps
itself. This file describes the server, the coder profiles and the manual steps. The
[workflows](#the-workflows) are a repository of their own.

## Layout

- `userdata/`: T3's settings and themes. T3 rewrites `settings.json` itself, so mise
  merges the pinned keys of `merge/t3-settings.json.tera` into the current file. The text generator's `baseUrl` and the usage limit source's `url`
  come from `[vars]` in the dotfiles source `home/dot-config/mise/config.toml`. T3 expands no variables in its settings.
  To rename a proxy entry, change
  `t3_generator_id` or `t3_usage_id` there. Change `t3_generator_field` or `t3_usage_field` only if T3 renames
  the secret field. mise uses the same names for the settings and the Base64URL filenames in `userdata/secrets`.
  T3 omits the field suffix for `managementKey`.
- `claude-coder/` holds the Claude provider settings. T3 passes `settings.json` to Claude with `--settings`.
- `codex-coder/`: the `CODEX_HOME` of the Codex provider instance: `config.toml` and the [plugin policy](#codex-plugin-hooks) for this profile.

## The server

- **Linux (the devcontainer):** the mise daemon `t3` (pitchfork) of `~/.config/mise/config.devcontainer.toml` runs
  `t3 serve --port 3773 --lan` after `agent-fnox` is ready. Compose publishes 3773. Pair a client with
  `t3 pair`. A change of the T3 binary restarts the server and stops running turns.
- **Its name** is the container's hostname, which compose sets from `DEV_ENV`
  (`~/.dotfiles/macos/dot-config/docker-compose/local-dev/README.md`, "Several environments").
- Never `t3 up` or `t3 service install` (they need systemd), nor `t3 update` (it installs into `~/.t3/runtime`,
  which the daemon does not run).
- **macOS:** the desktop app (`brew-cask:t3-code`) runs its own local server on the same `userdata/`.

### Agent credentials

In the container, use `claude` or `codex` in personal zsh and `agent-claude` or `agent-codex`
from other shells. T3 uses the same launchers. Running a vendor binary directly from a personal
shell skips the proxy and the session sandbox.

The mise daemon `agent-fnox` starts one `fnox proxy run --reload` with the installed config and
the `agent` profile in a clean environment. Mise builds `fnox-agent` from the pinned revision for
native reload. Switch to the regular binary once its release passes the proxy tests.
The child starts `mcp-proxy` on loopback with the proxy's own `fnox-agent mcp` relay.
Only `get_secret` is available. Never run a standalone fnox MCP server for these clients.
It could return real values.

`agent-env` saves the child environment once in a private file under `~/.local/state/agent-fnox`.
It holds the initial placeholders, CA path and proxy settings, including a local password.
Keep it and the proxy URL out of logs. Standalone clients cannot inherit the daemon's environment.
T3 and each client load the file at launch, keeping only selected variables from the parent.
Even a T3 terminal can pick up project credentials before starting a client.
Shell commands inherit the client's environment. If the daemon itself restarts, start new
sessions and restart T3 after its workflows finish. A config reload keeps the same proxy.

The owner chose direct access to CLIProxy for the T3 server. It uses its own saved keys for
text generation and quota checks. The agent rule for `/v1/**` excludes the management API
that lists accounts and reads their limits. The server adds the host from `vars.proxy_host`
to `NO_PROXY` and `no_proxy` and drops the model key placeholder. GitHub still uses fnox.
Clients and T3 terminals load the original proxy settings on launch. Revisit the split if
the server needs to use an agent credential on that host.

Use `--env exec` when adding an age secret to the installed fnox config in the default or `agent` profile.
A project can override the global default. Add a row to the
`[proxy].rules` array for each allowed route. For another key on an existing service, reuse the route
with the new name. For a new API, set the exact host, authentication field, methods and paths, for example

```toml
{ secret = "FRUIT", domain = "api.example.org", header = "X-Key", methods = ["GET"], paths = ["/prices/**"] },
```

The default field is Authorization (including Basic). Use `query` for a query parameter.
An omitted method or path list allows all on that host. A secret without a rule stays out of
the proxy environment and MCP. Atuin, tokscale, T3 identity and workflow signing
run outside the agents. Project fnox files cannot add a grant.

The owner chose `HF_TOKEN` for GET and POST under `/api/spaces/` across accounts and repositories.
The proxy also permits GET for the account identity and the Spaces list, and POST for repository creation.
The Hub shares that creation route across repository types. Each caller must check its target account
and repository before writing. Revisit these grants if the agent stops managing Spaces.

The owner chose to let agents download files from any public Hugging Face model so that changing
models or revisions needs no proxy edit. The [fnox rules](../dot-config/fnox/config.toml) allow GET
on model download and cache paths, including nested files and models without an account prefix.
A short dataset or Space download such as `/datasets/name/resolve/main/file` has the same path
shape as a model under an account. The download rule also matches these GET requests.
It grants no use of `HF_TOKEN`. Redirects to other public hosts use the existing tunnel.
Revisit these rules if a download needs authentication or the Hub changes its routes.

Agents and T3 can check public links with GET. The proxy permits the home pages of GitHub and
Hugging Face, GitHub repositories (including `.git` redirects), files and trees, and Hub model
cards, revision trees, blog posts and model API lists and details. Each redirect needs its own
allowed destination. The proxy matches paths without the query string.

The `PUBLIC_LINK` marker grants no use of GitHub or Hub tokens. Send these requests without
credentials. The proxy still forwards a client's own cookies and authorization headers.
Git operations, release downloads and Hub administration keep their separate rules.

An account page can look like a repository. The [rule generator](../../tests/public_links.py)
excludes known service names in the first segment, ignoring case. An owner must start with
an ASCII letter or digit. An escape where a service name could still match also fails closed.
When a site adds a service route, update the names and replace the `PUBLIC_LINK` rules with
the output of `python3 -B tests/public_links.py` from the dotfiles root.

On a valid edit, existing clients keep their proxy URL, CA and placeholders. The next request uses
the updated key and permissions. A request already sent can finish. A client must honor the HTTPS
proxy and trust its CA. Changing a remote vault without editing the file does not trigger reload.

fnox resolves a rotated key on first use. During that lookup another request can get a local 403
saying the secret is not set yet. The owner accepts a brief refusal to avoid using the old key.
Retry a safe read after the first lookup completes. Revisit this if refusals persist or interrupt workflows.

**New names.** The owner chose explicit lookup because an automatic refresh before every
command has no known consumer. Revisit this if an unattended tool needs a new variable mid-run.
List names with `fnox -c "$HOME/.config/fnox/config.toml" -P agent list` and ask the fnox MCP tool
`get_secret` for the name. Pass its placeholder to the command that needs it. The initial
environment stays the same for all sessions using this proxy, even new ones.
Landlock ties read access to the config file itself. After an editor replaces the file,
an existing session can still use `get_secret` by name. To list the new names, use a
personal terminal or a new session. The rest of the fnox folder stays closed because
it can also hold the age identity.

**Check revocations.** Remove the rules for a withdrawn key. An old variable can remain visible,
but fnox stops substituting the value. A server may receive the literal placeholder.
An invalid edit leaves the last working rules in force. Check `pitchfork logs agent-fnox` for
a warning, correct the installed config and verify the route again.

The owner uses interactive Claude and Codex to operate T3. Their `agent-interactive` profile
opens the local CLI's runtime files, signing key and database. The CLI can change the
workflow store and reveal T3's own secrets, including webhook URLs. The owner accepts this
to retain the full CLI. Revisit the grants if T3 changes local authentication. Coder sessions
execute workflow steps and have no such grants. See [what a command may touch](../../macos/dot-config/docker-compose/local-dev/README.md#what-a-command-may-touch).

## The workflows

`review-loop`, `epic` and `program` come from [kvokka/t3-workflows](https://github.com/kvokka/t3-workflows). They run on
Linux alone, so only the container has them. Its `docs/` describe them, and this part says what the dotfiles add.

- **The clone** is `~/.t3/workflows`, where T3 looks by default, and T3 loads the workflows from it. A bootstrap makes it
  like that of oh-my-zsh and runs its `install.sh`, which adds the package they need and the skills `epic` and
  `review-loop`. The owner decided that this is the part of that repository and not of the dotfiles. Development happens in
  another clone, `~/proj/work/t3-workflows`, on which nothing here depends.
- **The settings** are `~/.config/t3-workflows/settings.toml`: the coder profiles, the owner's language and the key that
  signs. No repository takes `/t3` commands on its issues now; the file says how to connect one.
- **The hook `read-only.mjs`** in `codex-coder/config.toml` keeps a Codex session that only reads from writing.

Nothing updates the clone by itself. For a new version, wait until no run is unfinished: a run ends when its version is
gone.

```sh
for state in running waiting paused; do t3 workflow list --status "$state"; done
git -C ~/.t3/workflows pull --ff-only
mise exec bun -- ~/.t3/workflows/install.sh
pitchfork restart t3
```

`pitchfork logs t3` then shows `Workflows registered` with the versions.

## Environments and new volumes

A new container on the old `home` volume keeps everything T3 has. A new volume (`dcrebuild`, or a new computer)
starts T3 with no threads, projects or paired clients. When fnox holds the identity of the environment, the devices
signed in to the owner's T3 Connect account find it again by themselves. The desktop app's SSH route to
`docker-container` pairs itself again too.

- **An identity** is the environment's ID, its key pair and the credential of its T3 Connect link. fnox holds one for
  each environment in its profile `t3`, under the environment's name in capitals (`MACDEVCONTAINER`).
- **Restoring.** The daemon runs `identity.mjs restore` before the server. It acts only where T3 has no ID yet, so it
  never changes a T3 that has run, one linked by hand included.
- **Without an identity** (none saved under this name, no key to decrypt it, a broken one) T3 starts as a new
  environment, and `pitchfork logs t3` says why. Link it with `t3 connect`, then save it if it should come back.
- **Saving.** `bun ~/.t3/identity.mjs save` puts the present identity into fnox under the present name, in place of an
  older one. Commit the config it names. Run it after **each** `t3 connect`, which issues a new credential and revokes
  the saved one. It also removes T3's mark that `t3 connect` made the link: with that mark T3 links itself again
  after a restart, with the same effect. The link itself stays.
- The account's sign-in is not saved. Its refresh token changes with use, so a copy would soon be dead.
- **One running container for each name.** Two with one identity would take the tunnel from each other.
- The GitHub webhooks of the workflows go to one environment, the one with T3 Connect whose daemon `t3` started last.
- A client paired with `t3 pair` instead of T3 Connect pairs again: its session was in the volume.

The owner's decisions:

- The data goes with the volume, only the identity stays. Reopen this when the threads must outlive the volume:
  `userdata/` then needs a volume of its own.
- Missing secrets never stop T3 or the container, so that an environment without them can be set up by hand. The
  price is that a forgotten key gives a new environment instead of the saved one. Reopen this if that happens
  unnoticed.

## The coder profiles

`claude-coder` and `codex-coder` are T3 provider instances (`providerInstances` of the settings) for agents that
work alone; the workflows run on them.

- **Plugins:** both enable [Engineering Principles](#read-before-an-edit) and selected plugins from
  `kvokka/kvokka-harness-plugins`. By the owner's choice the main clients
  have no plugin for questions, and keep `before-after`, `user-report` and `project-video` with the skills of
  `hyperframes` installed but off until a chat needs one. On Linux, [video skills](#video-skills)
  are on in `codex-coder`.
  `claude-coder` runs on top of the user's settings, so it turns off each plugin the owner may enable there and it
  must not get.
  `gate-guard` is off in both coder profiles by the owner's choice, so no hook keeps a coder from running the whole
  suites that the gate runs between its sessions.
  A variable a plugin reads goes in the `env` of `claude-coder/settings.json`, or in the instance's `environment` for
  Codex.
- **A subagent's worktree** is Claude's own, in `.claude/worktrees/` of the main checkout. It starts at the commit of
  the session (`worktree.baseRef`). Claude removes one left unchanged; one with work stays until someone removes it.
  Do not copy `target` there: it is a link of mbx, and the subagent would build into the session's `target`. Codex
  makes no worktrees for its subagents.
- **Shell commands of both run under nono** (`NONO_PROFILE` in the `environment` of both instances): what is open to them, how to enable it for another instance and the owner's reasons
  are in `~/.dotfiles/macos/dot-config/docker-compose/local-dev/README.md`, "What a command may touch".
  A `SessionStart` hook of each profile tells the session what a refusal means. Workflow steps outside nono reuse
  dependencies cached by the agent. Cargo publishing credentials stay outside nono. Claude's native file tools
  bypass the shell, so its `Read` and `Edit` rules also cover Cargo's credentials files. Codex
  skips shell snapshots. Its commands load the project environment through mise inside the sandbox.
- **What a session of a workflow cannot use stays out of its context:** every request carries the schema of each
  tool and the list of the skills, so each of them is paid for at every call of every session.
  - By the owner's choice no client has a global project instructions file (`~/.codex/AGENTS.md`, `~/.claude/CLAUDE.md`):
    what an agent must know stands in the `AGENTS.md` of the project. `claude-coder` would read the file of Claude too.
  - Claude's `permissions.deny` removes `Workflow` and `NotebookEdit` from the request by their bare names.
  - Both harnesses give a coder session the user's own skills too (`~/.claude/skills`, `~/.agents/skills`). Those made
    for a chat with the owner (`epic`, `grilling`, `review-loop`, and Claude's `council`) are
    off in the profiles: `skillOverrides` for Claude, `[[skills.config]]` for Codex. A description that matches a
    prompt makes Codex read the skill: `epic`'s matches the prompts of an epic's reviewers. Codex's list also turns
    off `t3-workflows`, a skill for writing workflows that lies in `~/.agents/skills` outside the dotfiles.
  - Claude's Code Mode refuses a session T3 starts (T3 names itself as the entrypoint, and Code Mode knows the
    terminal, `claude -p` and the Agent SDK alone), so the profile does not ask for it.
- **`claude-coder/settings.json` is strict JSON:** Claude drops a `--settings` file it cannot parse whole (a trailing
  comma is enough) and runs the session on the user settings alone.
- **Claude's prompt cache** lasts five minutes for cheaper writes, both for the main session
  (`promptCacheTtl`) and its subagents (`subagentPromptCacheTtl`).
- **Context limits, by the owner's choice:** 600k tokens for Claude (`autoCompactWindow`) and 400k for Codex
  (`model_context_window`). Each harness decides by itself when to compact within its limit: no plugin warns or
  stops a session, and Codex gets no compaction threshold of its own. The limit of Codex lies past the 272k where
  its price doubles. The owner accepts that: propose no lower one.
- **Short sessions are the owner's choice.** A long session costs more than a new one: Claude's cache expires
  while a session waits longer than five minutes, and the next turn pays for the whole context again. Codex
  charges double for every token past 272k of context. So a review loop starts a new coder after each CI cycle,
  and an epic a new session for each phase of a seam, instead of resuming one that waited.
- **Language.** The [chat style](#the-owners-language) stays out of workflows. Claude loads the user's
  settings first, so `claude-coder/settings.json` clears the inherited language with `"language": ""`.
  The separate home of `codex-coder` keeps it from reading the main Codex instructions.
- **A project's rules:** both read a project's `CLAUDE.md` or `AGENTS.md`, whichever it has (Claude by the option
  `instructionFiles` of `cc-plugin-agents-md`, Codex by `project_doc_fallback_filenames`), so a reviewer on one
  harness judges by the rules a coder on the other was given.
- **Models and subagents:** keep the `opus` alias, so Claude Code chooses the release. Pin a version only if the alias
  stops selecting the intended one. By the owner's choice the profiles define no subagents of their own: a session uses
  those of its harness. Leave the model out of Codex's `spawn_agent` call.
- **Captures:** after [checking the profiles](#check-the-coder-profiles), use the
  [`before-after:before-after` skill](https://github.com/kvokka/kvokka-harness-plugins/tree/main/plugins/before-after)
  on demand. Follow the skill's [browser setup](https://github.com/kvokka/kvokka-harness-plugins/tree/main/plugins/before-after#setup)
  once per host.

### Read before an edit

The main clients and both coder profiles enable [Engineering Principles](https://github.com/kvokka-agent/engineering-principles).
See `engineering/laws/temporary.md` in the dotfiles repository for the planned marketplace migration.
[Install the plugin](#manual-steps-once-per-machine) in each client. Without a preset header the first prompt
selects `interactive`. Native subagents inherit the preset. Only the main clients offer the plugin's
`project-bootstrap` and `laws-review` skills.

The owner chose Engineering Principles to check direct edits because its hooks can also credit rules
delivered at session start. Revisit this choice if the hooks cannot verify delivery for a required file.
It is also the only source of writing rules, because a skill of our own repeated and contradicted it.

### Video skills

Linux workflows can ask `codex-coder` to make a film. Every session of that provider gets the
skill descriptions. Claude shares its installation with the chat client and keeps video off.

The Linux bootstrap task `bootstrap:video` refreshes the configured marketplaces and installs
`project-video` and `hyperframes` in the coder's own Codex home. Codex needs both plugins.
Keep the tag and sparse paths in [the profile](../../merge/codex-coder.toml.tera) in sync with
[the plugin's installation instructions](https://github.com/kvokka/kvokka-harness-plugins/tree/main/plugins/project-video#install).
The tag follows compatibility with the plugin, so update it by hand.

After deploying an update with `dotfiles-apply`, run `mise bootstrap --skip dotfiles` from a personal terminal.
To retry just the plugin installation, run `mise run --global bootstrap:video`.
An unsuccessful refresh or install stops the task. Earlier installs can remain in place.
The shared catalog can also refresh `before-after` and `session-hold`. Bootstrap uses the public
catalogs before the agent proxy starts and grants no hook approvals. The [launcher](#codex-plugin-hooks)
checks hooks when the provider starts handling requests. A failed verification blocks the request.
Start a new coder session and [check its skills](#check-the-coder-profiles).

The coder's shell can read the installed skills. It cannot manage the installation or read the
coder's configuration. On Linux, mise sets `HYPERFRAMES_BROWSER_PATH` to T3's newest executable
headless shell for the machine. Before the first preview it uses Chrome from `agent-browser`.
If neither is present, the variable is empty. On Arm64, run `agent-browser install` in a personal
terminal and check the path again before rendering. HyperFrames has no browser download for Linux Arm64.

## The owner's language

The owner chose Russian in the style of Луркоморье for chat replies. The main Linux clients use
Claude's `language` and Codex's `developer_instructions`. Revisit this split if a coder starts sharing
the chat client's settings.

A session of a workflow writes in the owner's language only what the owner reads as the agent wrote it, such as
questions and summaries. Everything else is in English, whatever language the task is in.

The reasons are the owner's. Agents work best in English. An instruction to write another language does not stay
with one text: it spreads to everything the session passes on, and the work that follows gets worse. A provider's
setting cannot draw this line. Claude's `language` covers every reply of a session. The
[coder profiles](#the-coder-profiles) leave the choice to the workflow prompts, field by field.

`owner_language` under `[vars]` in `~/.config/mise/config.toml` sets it. The next run after an apply reads it.

## Manual steps, once per machine

1. **The text generator's API key and the management key of the usage limit source**: mise writes them to
   `userdata/secrets` from fnox (`MY_CLI_LLM_PROXY_API_KEY`, `MY_CLI_PROXY_MANAGEMENT_PASSWORD`). If fnox
   cannot supply a key, mise keeps the file and mask for that name. If the name is new and fnox lacks the key,
   enter it in T3's Settings.

2. **T3 Connect**, once for each environment: `t3 connect`, then `bun ~/.t3/identity.mjs save`, and commit the fnox
   config it names ([Environments and new volumes](#environments-and-new-volumes)).

3. **The plugins of `claude-coder`**: Claude loads the plugins its `settings.json` enables from `~/.claude/plugins`,
   shared with the main Claude profile. Add any missing marketplaces.

   ```sh
   claude plugin marketplace add kvokka-agent/engineering-principles
   claude plugin marketplace add kvokka/kvokka-harness-plugins
   ```

   Use `claude plugin list --json --available` to check installed and available plugins. Refresh the
   catalog and install missing plugins listed in `enabledPlugins`.
   Install `before-after` and `session-hold` once at user scope. `claude-coder` enables both, the main client
   `session-hold` alone. T3's `--settings` selects a profile within that installation.

   ```sh
   claude plugin install --scope user engineering-principles@engineering-principles
   claude plugin marketplace update kvokka-harness-plugins
   claude plugin install --scope user before-after@kvokka-harness-plugins
   claude plugin install --scope user session-hold@kvokka-harness-plugins
   ```

   `user-report` and `project-video` serve the main client, which keeps them off. Claude installs `hyperframes` with
   `project-video`. `claude plugin enable` turns one on, and the next apply turns it off again.

   ```sh
   claude plugin install --scope user user-report@kvokka-harness-plugins
   claude plugin install --scope user project-video@kvokka-harness-plugins
   ```

4. **The plugins of `codex-coder`** have a separate installation. Use its own home for every command.
   Linux [bootstraps the video plugins](#video-skills). Install any missing plugins below.

   ```sh
   CODEX_HOME=~/.t3/codex-coder codex plugin marketplace upgrade engineering-principles
   CODEX_HOME=~/.t3/codex-coder codex plugin add engineering-principles@engineering-principles
   CODEX_HOME=~/.t3/codex-coder codex plugin marketplace upgrade kvokka-harness-plugins
   CODEX_HOME=~/.t3/codex-coder codex plugin add before-after@kvokka-harness-plugins
   CODEX_HOME=~/.t3/codex-coder codex plugin add session-hold@kvokka-harness-plugins
   ```

   For main Codex, run the same commands without the `CODEX_HOME` override. Add `user-report` and
   `project-video` there too. Codex installs no dependencies: add `hyperframes@hyperframes` for `project-video`. An apply
   keeps it at the release `project-video` is tested with, and turns off again all of these and `before-after`.
   Check [hook trust](#codex-plugin-hooks) after installation.

## Check the coder profiles

Check the same operation in both profiles whenever either changes. Trace each provider's launch
settings, shell and native tools. A shell test alone misses file access through a native tool.
Keep the provider-specific checks in `tests/test_coder_profiles.py` and the shared shell checks in
`tests/test_cg_cmd.py`.

Check on the host before relying on a workflow. If installation fails after a refresh, check the
[Claude catalog](https://github.com/kvokka/kvokka-harness-plugins/blob/main/.claude-plugin/marketplace.json)
and [Codex catalog](https://github.com/kvokka/kvokka-harness-plugins/blob/main/.agents/plugins/marketplace.json).
An enabled entry needs a published plugin. After publication, refresh, install and check again.

Check both Claude profiles. Expect `engineering-principles` and `session-hold` enabled in each,
`before-after` only with T3's settings, and the capture skill in its inventory.

```sh
(
  claude plugin list --json
  set -- --settings "$HOME/.t3/claude-coder/settings.json"
  claude "$@" plugin list --json
  claude "$@" plugin details engineering-principles
  claude "$@" plugin details before-after
)
```

Check Codex's model-visible skills in personal zsh so `codex` uses the same launcher as T3.
Look for `before-after:before-after`.
On Linux also look for `project-video:project-video`, `hyperframes:hyperframes` and `hyperframes:hyperframes-cli`.
In the interactive session open `/hooks` and verify that `engineering-principles` is enabled and trusted.
For an app-server client the corresponding calls are `skills/list` and `hooks/list`. A missing hook
needs installation even if the trust wrapper starts successfully.

```sh
(
  export CODEX_HOME="$HOME/.t3/codex-coder"
  codex debug prompt-input
  codex
)
```

## Codex plugin hooks

Both Codex providers run `codex-trusted` inside the Linux session sandbox. See the [launcher and hook policy](https://github.com/kvokka/dotfiles#codex-plugin-hooks)
for verification and recovery. Each provider uses the policy from its own Codex home.

The owner chose to trust verified updates from the configured publishers because
pinning each hook declaration would interrupt workflows on plugin upgrades.
Workflows ask for `hooks/list` before they create a thread, so the launcher verifies
the installed hooks on that request. Revisit this policy if publishers can no longer
approve new commands on the owner's behalf. Claude loads the plugin from its shared
installation and has no Codex trust state.

Changing a provider's `binaryPath` can interrupt active turns. Wait for the affected sessions to finish
and apply the settings from a separate terminal. The launcher takes effect on the next provider start.
