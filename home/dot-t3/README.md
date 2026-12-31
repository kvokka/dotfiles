# The home of T3 Code

T3 Code keeps its settings and state in this folder. The dotfiles repository writes everything here from
`home/dot-t3/`, except the state that T3 keeps itself. Look here for the server, the coder profiles, and the manual
steps. The [workflows](#the-workflows) have a repository of their own.

## Layout

- `userdata/` contains T3's settings and themes. T3 rewrites `settings.json` itself, so mise merges the pinned keys of
  `merge/t3-settings.json.tera` into the current file.
- `claude-coder/` contains the Claude provider settings. T3 passes `settings.json` to Claude with `--settings`.
- `codex-coder/` contains `config.toml` and the [plugin policy](#codex-plugin-hooks) of the Codex profile. The Codex
  provider instance uses the folder as its `CODEX_HOME`.

T3 expands no variables in its settings. The text generator's `baseUrl` and the usage limit source's `url` come from
`[vars]` in the dotfiles source `home/dot-config/mise/config.toml`. The same table sets the IDs and secret fields of the
proxy entries. Mise uses them for the settings and for the Base64URL filenames in `userdata/secrets`:

- To rename a proxy entry, change `t3_generator_id` or `t3_usage_id`.
- Leave `t3_generator_field` and `t3_usage_field` alone unless T3 renames the secret field.
- T3 omits the field suffix for `managementKey`.

For the keys themselves, see [agent credentials](#agent-credentials) and the
[manual steps](#manual-steps-once-per-machine).

Changing a provider's `binaryPath` can interrupt active turns. Wait for the affected sessions to finish
and apply the settings from a separate terminal. The launcher takes effect on the next provider start.

## The server

- **Linux (the devcontainer):** the mise daemon `t3` (pitchfork) of `~/.config/mise/config.devcontainer.toml` runs
  `t3 serve --port 3773 --lan` once `agent-fnox` reports ready. Compose publishes 3773. Pair a client with
  `t3 pair`. A change of the T3 binary restarts the server and stops running turns.
  [Check unfinished workflows](#the-workflows) before changing it.
- **Its name** comes from the container's hostname, which compose sets from `DEV_ENV`. See
  [how to run more than one environment](../../macos/dot-config/docker-compose/local-dev/README.md#named-environments).
- **Commands to avoid:** never run `t3 up` or `t3 service install`, because they need systemd. Never run `t3 update`
  either. It installs into `~/.t3/runtime`, and the daemon doesn't run that copy.
- **macOS:** the desktop app (`brew-cask:t3-code`) runs its own local server on the same `userdata/`.

### Agent credentials

In the container, use `claude` or `codex` in personal zsh and `agent-claude` or `agent-codex`
from other shells. T3 uses the same launchers. Running a vendor binary directly from a personal
shell skips the proxy and the session sandbox.

The mise daemon `agent-fnox` starts one `fnox proxy run --reload` with the installed config and
the `agent` profile in a clean environment. Mise builds `fnox-agent` from the pinned revision for
native reload. Switch to the regular binary once its release passes the proxy tests.
The child starts `mcp-proxy` on loopback with the proxy's own `fnox-agent mcp` relay.
This Model Context Protocol (MCP) server offers one tool, `get_secret`. Never run a standalone fnox MCP server
for these clients. It could return real values.

`agent-env` saves the child environment once in a private file under `~/.local/state/agent-fnox`.
The file contains the initial placeholders, the path of the certificate authority (CA), and the proxy settings,
including a local password. Keep the file and the proxy address out of logs.

Standalone clients can't inherit the daemon's environment. T3 and each client load the file at launch and drop all
but a fixed list of the parent's variables.
Even a T3 terminal can pick up project credentials before starting a client.
Shell commands inherit the client's environment. If the daemon itself restarts, start new
sessions and restart T3 after [its workflows finish](#the-workflows). A config reload keeps the same proxy.

The owner chose direct access to CLIProxy for the T3 server. It uses its own saved keys for
text generation and quota checks. The agent rule for `/v1/**` excludes the management API
that lists accounts and reads their limits. The server adds the host from `vars.proxy_host`
to `NO_PROXY` and `no_proxy` and drops the model key placeholder. GitHub still uses fnox.
Clients and T3 terminals load the original proxy settings on launch. Revisit the split if
the server needs to use an agent credential on that host.

Use `--env exec` when adding an age secret to the installed fnox config in the default or `agent` profile.
A project can override the global default. Add a row to the
`[proxy].rules` array for each allowed route. For another key on an existing service, reuse the route
with the new name. For a new API, give the exact host, authentication field, methods, and paths, as in this rule:

```toml
{ secret = "FRUIT", domain = "api.example.org", header = "X-Key", methods = ["GET"], paths = ["/prices/**"] },
```

Without a field, the rule uses `Authorization` (including Basic). Use `query` for a query parameter.
A rule that omits its methods or paths permits every method or path on that host. A secret without a rule stays out of
the proxy environment and MCP. Atuin, tokscale, T3 identity, and workflow signing
run outside the agents. Project fnox files can't add a grant.

The owner chose `HF_TOKEN` for GET and POST under `/api/spaces/` across accounts and repositories.
The proxy also permits GET for the account identity and the Spaces list, and POST for repository creation.
The Hub shares that creation route across repository types. Each caller must check its target account
and repository before writing. Revisit these grants if the agent stops managing Spaces.

The owner chose GET on every path of `github.com` and `huggingface.co` so agents and T3 can
check links and download public models without a policy edit for each new route. This includes
settings and API pages on those hosts. Each redirect goes through the proxy policy again.
Downloads from other public hosts use the existing tunnel.

The [public marker](../dot-config/fnox/config.toml) `PUBLIC_GET` doesn't open the GitHub or Hub
tokens to a request. The proxy substitutes each credential on its own routes alone. It still forwards cookies
and authorization headers a client supplies. Send public requests without credentials.
Revisit this choice if a client starts sending session cookies or a service adds a GET with
side effects.

On a valid edit, existing clients keep their proxy address, CA, and placeholders. The next request uses
the updated key and permissions. A request already sent can finish. A client must honor the HTTPS
proxy and trust its CA. Changing a remote vault without editing the file doesn't trigger a reload.

The proxy resolves a rotated key on first use. During that lookup another request can get a local 403
with the message `is not set yet`. The owner accepts a brief refusal to avoid using the old key.
Retry a safe read after the first lookup completes. Revisit this if refusals persist or interrupt workflows.

**New names.** The owner chose explicit lookup because an automatic refresh before every
command has no known consumer. Revisit this if an unattended tool needs a new variable mid-run.
List names with `fnox -c "$HOME/.config/fnox/config.toml" -P agent list` and ask the fnox MCP tool
`get_secret` for the name. Pass its placeholder to the command that needs it. The initial
environment stays the same for all sessions using this proxy, even new ones.
Landlock ties read access to the config file itself. After an editor replaces the file,
an existing session can still use `get_secret` by name. To list the new names, use a
personal terminal or a new session. The sandbox denies the rest of the fnox folder because
it can also contain the age identity.

**Check revocations.** Remove the rules for a withdrawn key. An old variable can remain visible,
but fnox stops substituting the value. A server may receive the literal placeholder.
An invalid edit leaves the last working rules in force. Check `pitchfork logs agent-fnox` for
a warning, correct the installed config, and verify the route again.

The owner uses interactive Claude and Codex to operate T3. Their `agent-interactive` profile
opens the runtime files, signing key, and database of the local CLI. The CLI can change the
workflow store and reveal T3's own secrets, including webhook addresses. The owner accepts this
to keep the full CLI. Revisit the grants if T3 changes local authentication. Coder sessions
execute workflow steps and have no such grants. See [command permissions](../../macos/dot-config/docker-compose/local-dev/README.md#command-permissions).

## The workflows

`review-loop`, `epic`, and `program` come from [kvokka/t3-workflows](https://github.com/kvokka/t3-workflows). They
need Linux, so the container has them and macOS doesn't. The `docs/` of that repository describe them. The dotfiles
add these parts:

- **The clone** at `~/.t3/workflows` uses the default path from which T3 loads workflows. A bootstrap creates it in the
  same way as `~/.oh-my-zsh` and runs its `install.sh`. The script adds the package that the workflows need and the
  skills `epic` and `review-loop`. By the owner's decision, this step belongs to that repository and not to the
  dotfiles. Development happens in another clone, `~/proj/work/t3-workflows`, and the dotfiles don't depend on it.
- **The settings** in `~/.config/t3-workflows/settings.toml` name the coder profiles, the owner's language, and the key
  that signs. No repository takes `/t3` commands on its issues now. The file says how to connect one.
- **The hook `read-only.mjs`** in `codex-coder/config.toml` stops writes in Codex sessions that a workflow starts for
  reading.

Before updating the clone or restarting T3, check for unfinished runs. A restart ends every run whose
workflow version no longer exists.

```sh
for state in running waiting paused; do t3 workflow list --status "$state"; done
```

If any runs remain, name them for the owner and wait until the lists come back empty.
Update the clone by hand. Once all runs have finished, run

```sh
git -C ~/.t3/workflows pull --ff-only
mise exec bun -- ~/.t3/workflows/install.sh
pitchfork restart t3
```

`pitchfork logs t3` then shows `Workflows registered` with the versions.

## Environments and new volumes

A new container on the old `home` volume keeps everything T3 has. A new volume (`dcrebuild`, or a new computer)
starts T3 with no threads, projects, or paired clients. When fnox has the identity of the environment, the devices
signed in to the owner's T3 Connect account find it again by themselves. The desktop app's SSH route to
`docker-container` pairs itself again too.

- **An identity** consists of the environment's ID, its key pair, and the credential of its T3 Connect link. The fnox
  profile `t3` stores one for each environment, under the environment's name in capitals (`MACDEVCONTAINER`).
- **Restoring.** The daemon runs `identity.mjs restore` before the server. The script does nothing if T3 already has an
  ID. It never changes a T3 that has run, even one linked by hand.
- **Without a usable identity** T3 starts as a new environment, and `pitchfork logs t3` says why. Either
  fnox has no identity under this name, or it can't decrypt or read the saved one. Link the new
  environment with `t3 connect`, then save it if it should come back.
- **Saving.** `bun ~/.t3/identity.mjs save` puts the present identity into fnox under the present name and replaces an
  older one. Commit the config it names. Run it after **each** `t3 connect`, which issues a new credential and revokes
  the saved one. The script also removes T3's mark that `t3 connect` made the link. With that mark, T3 links itself
  again after a restart, with the same effect. The link itself stays.
- **The account's sign-in** stays out of fnox. Its refresh token changes with use, and a saved copy would soon expire.
- **One running container for each name.** Containers that share an identity would take the tunnel from each other.
- **The GitHub webhooks** of the workflows go to one environment, the one with T3 Connect whose daemon `t3` started
  last.
- **A client paired with `t3 pair`** instead of T3 Connect pairs again, because the volume contained its session.

The owner's decisions:

- The data goes with the volume, and the identity alone stays. Reopen this when the threads must remain
  after the volume goes. `userdata/` then needs a volume of its own.
- Missing secrets never stop T3 or the container, so the owner can set up an environment without them by hand. In
  return, a forgotten key gives a new environment instead of the saved one. Reopen this if that happens unnoticed.

## The coder profiles

T3 runs `claude-coder` and `codex-coder` as provider instances (`providerInstances` of the settings) for agents that
work alone. The workflows use them.

- **Plugins:** both enable [Engineering Principles](#read-before-an-edit) and selected plugins from
  `kvokka/kvokka-harness-plugins`. On Linux, `codex-coder` also has the [video skills](#video-skills).
  - By the owner's choice the main clients have no plugin for questions. They keep `before-after`, `user-report`, and
    `project-video` with the skills of `hyperframes` installed but off until a chat needs one.
  - `claude-coder` runs on top of the user's settings, so it turns off each plugin that the owner may enable there and
    that it must not get.
  - Both coder profiles turn `gate-guard` off by the owner's choice, so no hook keeps a coder from running the whole
    suites that the gate runs between its sessions.
  - A variable that a plugin reads goes in the `env` of `claude-coder/settings.json`, or in the instance's
    `environment` for Codex.
- **Worktrees of subagents** come from Claude itself, which puts them in `.claude/worktrees/` of the main checkout. Each
  starts at the commit of the session (`worktree.baseRef`). Claude removes a worktree left unchanged. One with work
  stays until someone removes it. Don't copy `target` there. It links to a folder of mbx, and the subagent would build
  into the session's `target`.
  Codex doesn't make worktrees for its subagents.
- **File access:** see the [coder sandbox](#coder-sandbox).
- **What a workflow session can't use** stays out of its context. Requests include the schema of each tool and the
  list of the skills, and a session pays for them at every call.
  - By the owner's choice no client has a global project instructions file (`~/.codex/AGENTS.md`, `~/.claude/CLAUDE.md`).
    What an agent must know goes in the `AGENTS.md` of the project. `claude-coder` would read Claude's global file too.
  - Claude's `permissions.deny` removes `Workflow` and `NotebookEdit` from the request by their bare names.
  - Both harnesses also give a coder session the user's own skills (`~/.claude/skills`, `~/.agents/skills`). The
    profiles turn off those made for a chat with the owner: `epic`, `grilling`, `review-loop`, and Claude's `council`.
    Claude does this with `skillOverrides`, Codex with `[[skills.config]]`. Codex reads a skill whose description
    matches the prompt, and `epic`'s matches the prompts of an epic's reviewers.
  - Codex's list also turns off `t3-workflows`, a skill for writing workflows that lies in `~/.agents/skills` outside
    the dotfiles.
  - The profile doesn't ask for Claude's Code Mode, which refuses a session that T3 starts. T3 names itself as the
    entrypoint, and Code Mode accepts the terminal, `claude -p`, and the Agent SDK alone.
- **Strict JSON** matters in `claude-coder/settings.json`. Claude drops a `--settings` file that it can't parse whole and
  runs the session on the user settings alone. A trailing comma suffices.
- **Claude's prompt cache** lasts five minutes for cheaper writes, both for the main session
  (`promptCacheTtl`) and its subagents (`subagentPromptCacheTtl`).
- **Context limits, by the owner's choice:** 600k tokens for Claude (`autoCompactWindow`) and 400k for Codex
  (`model_context_window`). Each harness decides by itself when to compact within its limit. No plugin warns or
  stops a session, and the Codex profile leaves its compaction threshold unset. The limit of Codex lies past the 272k
  where its price doubles. The owner accepts that price, so never propose a lower limit.
- **Short sessions, by the owner's choice.** A long session costs more than a new one. Claude's cache expires
  while a session waits longer than five minutes, and the next turn pays for the whole context again. Past 272k
  tokens of context, Codex charges double for every token. To avoid both costs, the workflows start new sessions
  and don't resume one that waited. A review loop starts a new coder after each CI cycle, and epics take a
  new session for each phase of their work on an interface (`seam`).
- **Language.** The [chat style](#the-owners-language) stays out of workflows. Claude loads the user's
  settings first, so `claude-coder/settings.json` clears the inherited language with `"language": ""`.
  The separate home of `codex-coder` keeps it from reading the main Codex instructions.
- **Rules of a project:** both profiles read its `CLAUDE.md` or `AGENTS.md`, whichever it has. Claude does so by the
  option `instructionFiles` of `cc-plugin-agents-md`, Codex by `project_doc_fallback_filenames`. This way a reviewer on
  one harness judges by the rules that a coder on the other received.
- **Models and subagents:** keep the model name `opus`, so Claude Code chooses the release. Pin a version if that name
  stops selecting the intended one, and not before. By the owner's choice the profiles don't define subagents. A
  session uses those of its harness. Leave the model out of Codex's `spawn_agent` call.
- **Captures:** after [checking the installed plugins](#check-installed-plugins), use the
  [`before-after:before-after` skill](https://github.com/kvokka/kvokka-harness-plugins/tree/main/plugins/before-after)
  on demand. Follow the skill's [browser setup](https://github.com/kvokka/kvokka-harness-plugins/tree/main/plugins/before-after#setup)
  once per host.

### Read before an edit

The main clients and both coder profiles enable [Engineering Principles](https://github.com/kvokka-agent/engineering-principles).
See `engineering/laws/temporary.md` in the dotfiles repository for the planned marketplace migration.
[Install the plugin](#manual-steps-once-per-machine) in each client. Without a preset header the first prompt
selects `interactive`. Native subagents inherit the preset. The main clients offer the plugin's
`project-bootstrap` and `laws-review` skills, and the coder profiles turn both off.

The owner chose Engineering Principles to check direct edits because its hooks can also credit rules
delivered at session start. Revisit this choice if the hooks can't verify delivery for a required file.
All writing rules come from this plugin too, because a separate skill in the dotfiles repeated and contradicted them.

### Video skills

Linux workflows can ask `codex-coder` to make a film. Every session of that provider gets the
skill descriptions. Claude shares its installation with the chat client and keeps video off.

The Linux bootstrap task `bootstrap:video` refreshes the configured marketplaces and installs
`project-video` and `hyperframes` in the coder's own Codex home. Codex needs both plugins.
Keep the tag and sparse paths in [the profile](../../merge/codex-coder.toml.tera) in sync with
[the plugin's installation instructions](https://github.com/kvokka/kvokka-harness-plugins/tree/main/plugins/project-video#install).
The tag follows compatibility with the plugin, so update it by hand.

After deploying an update with `dotfiles-apply`, run `mise bootstrap --skip dotfiles` from a personal terminal.
To retry the plugin installation alone, run `mise run --global bootstrap:video`.
An unsuccessful refresh or install stops the task. Earlier installs can remain in place.
The shared catalog can also refresh `before-after` and `session-hold`. Bootstrap uses the public
catalogs before the agent proxy starts and doesn't approve hooks. The [launcher](#codex-plugin-hooks)
checks hooks when the provider starts handling requests. A failed verification blocks the request.
Start a new coder session and [check its skills](#check-installed-plugins).

The coder's shell can read the installed skills. It can't manage the installation or read the
coder's configuration. On Linux, mise sets `HYPERFRAMES_BROWSER_PATH` to T3's newest executable
headless shell for the machine. Before the first preview it uses Chrome from `agent-browser`.
If it finds neither, it leaves the variable empty. On Arm64, run `agent-browser install` in a personal
terminal and check the path again before rendering. HyperFrames has no browser download for Linux Arm64.

## The owner's language

The owner chose Russian in the style of Луркоморье for chat replies. The main Linux clients use
Claude's `language` and Codex's `developer_instructions`. Revisit this split if a coder starts sharing
the chat client's settings.

A workflow session uses the owner's language for text that the owner reads as the agent wrote it, such as
questions and summaries. It writes everything else in English, whatever the language of the task.

The owner gave these reasons. Agents work best in English. An instruction to write another language spreads from
one text to everything the session passes on, and the work that follows gets worse. A provider's
setting can't draw this line, because Claude's `language` applies to the whole session. The
[coder profiles](#the-coder-profiles) leave the choice to the workflow prompts, field by field.

`owner_language` under `[vars]` in `~/.config/mise/config.toml` sets it. The next run after an apply reads it.

## Manual steps, once per machine

1. **The text generator's API key and the management key of the usage limit source**: mise writes them to
   `userdata/secrets` from fnox (`MY_CLI_LLM_PROXY_API_KEY`, `MY_CLI_PROXY_MANAGEMENT_PASSWORD`). If fnox
   can't supply a key, mise keeps the file and mask for that name. For a new name without a key in fnox,
   enter the key in T3's Settings.

2. **T3 Connect**, once for each environment: `t3 connect`, then `bun ~/.t3/identity.mjs save`, and commit the fnox
   config it names ([Environments and new volumes](#environments-and-new-volumes)).

3. **The plugins of `claude-coder`** come from `~/.claude/plugins`, which it shares with the main Claude profile. Claude
   loads those that the coder's `settings.json` enables. Add any missing marketplaces.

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
   `project-video` there too. Codex doesn't install dependencies, so add `hyperframes@hyperframes` for `project-video`.
   An apply keeps `hyperframes` at the release in the plugin catalog, the one tested with `project-video`. It also turns
   these three and `before-after` off again.

   Check [hook trust](#codex-plugin-hooks) after installation.

## Check the coder profiles

When either profile or a shared control changes, trace and test the same operation in `claude-coder`
and `codex-coder`. Check each provider's launch settings, shell, and native tools. Fix gaps in the
same change. Explain provider differences and cover them in the [profile tests](../../tests/test_coder_profiles.py).

### Coder sandbox

Read [Command permissions](../../macos/dot-config/docker-compose/local-dev/README.md#command-permissions)
before changing access. Trace native tools through [agent-session](../../linux/dot-config/nono/profiles/agent-session.json)
and shell commands through [agent-cmd](../../linux/dot-config/nono/profiles/agent-cmd.json).
Both [provider instances](../../merge/t3-settings.json.tera) set `NONO_PROFILE=agent-cmd`.
When a tool or workflow needs a new home path for a shell command, document the reason in that profile.

Claude's native tools bypass the shell, so its `Read` and `Edit` rules also cover Cargo's credentials files.
Codex skips shell snapshots and loads the project environment through mise inside the sandbox.
Test native tools and the shell together at [both provider entry points](../../tests/test_agent_proxy.py)
and shared shell restrictions in [the command tests](../../tests/test_cg_cmd.py).

### Check installed plugins

Check on the host before relying on a workflow. If installation fails after a refresh, check the
[Claude catalog](https://github.com/kvokka/kvokka-harness-plugins/blob/main/.claude-plugin/marketplace.json)
and [Codex catalog](https://github.com/kvokka/kvokka-harness-plugins/blob/main/.agents/plugins/marketplace.json).
An enabled entry needs a published plugin. After publication, refresh, install, and check again.

Check both Claude profiles. Expect `engineering-principles` and `session-hold` enabled in each,
`before-after` with T3's settings alone, and the capture skill in its inventory.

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
In the interactive session open `/hooks` and verify that it lists `engineering-principles` as enabled and trusted.
An app-server client gets the same lists from `skills/list` and `hooks/list`. A missing hook
needs installation even if the trust wrapper starts without an error.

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
Workflows ask for `hooks/list` before they create a thread. The launcher verifies
the installed hooks on that request. Revisit this policy if publishers can no longer
approve new commands on the owner's behalf. Claude loads the plugin from its shared
installation and has no Codex trust state.
