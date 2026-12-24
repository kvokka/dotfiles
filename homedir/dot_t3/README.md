# ~/.t3

T3 Code's home. chezmoi (kvokka/dotfiles, `homedir/dot_t3/`) writes everything here except the state T3 keeps
itself. This file describes the server, the coder profiles and the manual steps chezmoi cannot do. The workflows
have their own, [`workflows/README.md`](workflows/README.md).

## Layout

- `userdata/`: T3's settings and themes. T3 rewrites `settings.json` itself, so chezmoi's `modify_` template
  merges its pinned keys into the current file. The text generator's `baseUrl` and the usage limit source's `url`
  are rendered from `.my_cli_llm_proxy`: T3 expands no variables in its settings. Its secrets are files of
  `userdata/secrets`; chezmoi writes those of the proxy from fnox.
- `claude-coder/` holds the Claude provider settings and subagents. T3 passes `settings.json` to Claude with
  `--settings` and the absolute path of `plugin/` with `--plugin-dir`. T3 expands `~` only in `--settings`.
- `codex-coder/`: the `CODEX_HOME` of the Codex provider instance: `config.toml`, the subagent roles in `agents/`,
  and `bin/codex-trusted`, which T3 runs instead of `codex`.
- `workflows/`: T3 workflows. T3 loads the top-level `.ts`, `.mts`, `.js` and `.mjs` files; those here are written as
  `.mjs`. `lib/` holds what they share, and a folder named as a workflow holds its prompts and its README.
  When removing or renaming a file, compare the installed tree with the source. Local workflows can share these
  folders. Check the old file against Git and chezmoi's `entryState` before adding its path and SHA-256 to
  `homedir/.chezmoiremove` so local replacements survive.

## The server

- **Linux (the devcontainer):** the mise daemon `t3` (pitchfork) of `~/.config/mise/config.devcontainer.toml` runs
  `fnox exec -- env FNOX_AGE_KEY_FILE="$FNOX_AGE_KEY_FILE" t3 serve --port 3773 --lan`; compose publishes 3773,
  and a client pairs with `t3 pair`. `fnox exec` gives the server and every agent it starts the secrets of the fnox
  profile, so a new secret reaches them after `pitchfork restart t3`. `env` hands the server the key file again,
  which `fnox exec` keeps from the command it runs and the workflows encrypt a run's settings to. It runs the version mise pins, and its `watch` restarts it when mise installs another one,
  which stops the agent turns under way. A restart also retires every unfinished run of a workflow version the files
  no longer define ("Changing the workflows" in `workflows/README.md`).
- **Its name** is the container's hostname, which compose sets from `DEV_ENV`
  (`~/.config/docker-compose/local-dev/README.md`, "Several environments").
- Never `t3 up` or `t3 service install` (they need systemd), nor `t3 update` (it installs into `~/.t3/runtime`,
  which the daemon does not run).
- **macOS:** the desktop app (`brew-cask:t3-code`) runs its own local server on the same `userdata/`.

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
- **Saving.** `node ~/.t3/identity.mjs save` puts the present identity into fnox under the present name, in place of an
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
  `kvokka/kvokka-harness-plugins`. Only the main clients
  enable `decision-form` and `grill-me-gently` for questions to the owner and `user-report` for reports in the owner's chat.
  `dcg` judges a command by its words, so it can block a session from cleaning up its own files and containers
  or writing about a deletion. An unattended session has no one to ask.
  `warm-worktrees` is Claude's alone (Codex has no worktree hooks): a
  subagent's worktree goes to `~/.t3/worktrees/<repository>/`, with a copy-on-write clone of the cargo `target/` of
  the session's checkout. A variable a plugin reads
  goes in the `env` of `claude-coder/settings.json`, or in the instance's `environment` for Codex.
- **Shell commands of both run under nono** (`NONO_PROFILE` in the `env` of `claude-coder/settings.json` and in the
  `environment` of `codex-coder`): what is open to them, how to enable it for another instance and the owner's reasons
  are in `~/.config/docker-compose/local-dev/README.md`, "What a command may touch". A `SessionStart` hook of each
  profile tells the session what a refusal means. Workflow steps outside nono reuse dependencies
  cached by the agent. Cargo publishing credentials stay outside nono. Claude's native file tools
  bypass the shell, so its `Read` and `Edit` rules also cover Cargo's credentials files. Codex
  excludes registry tokens and Rust home paths from the snapshot it loads inside the sandbox.
- **What a session of a workflow cannot use stays out of its context:** every request carries the schema of each
  tool and the list of the skills, so each of them is paid for at every call of every session.
  - The owner's chat instructions stay in `~/.codex/AGENTS.md` and `~/.claude/CLAUDE.md`. Codex uses a separate
    `CODEX_HOME` without an `AGENTS.md`. Claude shares the user's settings, so chezmoi renders the absolute path
    of the user's file in `claudeMdExcludes`. Project instructions still reach the workflow and its subagents.
  - Claude's `permissions.deny` removes `Workflow` and `NotebookEdit` from the request by their bare names.
  - Both harnesses give a coder session the user's own skills too (`~/.claude/skills`, `~/.agents/skills`). Those made
    for a chat with the owner (`epic`, `grilling`, `project-bootstrap`, `review-loop`, and Claude's `council`) are
    off in the profiles: `skillOverrides` for Claude, `[[skills.config]]` for Codex. A description that matches a
    prompt makes Codex read the skill: `epic`'s matches the prompts of an epic's reviewers. Codex's list also turns
    off `t3-workflows`, a skill for writing workflows that lies in `~/.agents/skills` outside chezmoi.
  - Claude's Code Mode refuses a session T3 starts (T3 names itself as the entrypoint, and Code Mode knows the
    terminal, `claude -p` and the Agent SDK alone), so the profile does not ask for it.
- **`claude-coder/settings.json` is strict JSON:** Claude drops a `--settings` file it cannot parse whole (a trailing
  comma is enough) and runs the session on the user settings alone.
- **Claude's prompt cache** lasts five minutes for cheaper writes, both for the main session
  (`promptCacheTtl`) and its subagents (`subagentPromptCacheTtl`).
- **Context limits.** The `context-budget` plugin warns at 300k tokens and stops a session at 460k.
  Codex starts automatic compaction at 420k. A loop's coder uses the warning to commit a checkpoint
  and [hand off to CI](workflows/review-loop/README.md#a-round).
- **The limits are the plugin's, by the owner's choice.** Both numbers are the defaults of `context-budget`: the
  profiles set no `CONTEXT_BUDGET_*` variable. For Codex the warning comes after the 272k where its price
  doubles. The owner accepts that gap. Take the plugin's values, propose no lower limit for Codex and do not
  ask the owner about it.
- **Short sessions are the owner's choice.** A long session costs more than a new one: Claude's cache expires
  while a session waits longer than five minutes, and the next turn pays for the whole context again. Codex
  charges double for every token past 272k of context. So a review loop starts a new coder after each CI cycle,
  and an epic a new session for each phase of a seam, instead of resuming one that waited. The loop's brief gives
  each provider its number (`workflows/review-loop/codex.md`, `claude.md`).
- **No profile names a language.** A session of a workflow writes English for other agents and the owner's
  language only where its brief says so: [the owner's language](#the-owners-language) gives the
  owner's reasons. `claude-coder/settings.json` therefore holds `"language": ""`. Without the key a session takes
  the `language` of the user's settings, the language of the owner's chat, and Claude then writes every reply in
  it. Codex has no such setting. Do not set a language for a profile or a role.
- **A project's rules:** both read a project's `CLAUDE.md` or `AGENTS.md`, whichever it has (Claude by the option
  `instructionFiles` of `cc-plugin-agents-md`, Codex by `project_doc_fallback_filenames`), so a reviewer on one
  harness judges by the rules a coder on the other was given.

### Subagents

Edit each role's instructions once in `homedir/.chezmoitemplates/coder/`. The templates in
`claude-coder/plugin/agents/` and `codex-coder/agents/` select the model and provider settings.
Keep the `opus` and `sonnet` aliases in Claude Code profiles and subagents so Claude Code
chooses the release. Pin a version there only if the alias stops selecting the intended release.
Leave the model out of Codex's `spawn_agent` call. Claude's agents run in the
background (`background: true`). Their caller checks their work before committing.

| Claude Code | Codex | When to call |
| --- | --- | --- |
| `coder:helper` | `helper` | Give routine work to the cheaper model and check its evidence. |
| `coder:writer` | `writer` | Edit product documentation and shipped skills. |

After [checking the profiles](#check-the-coder-profiles), use the [`before-after:before-after` skill](https://github.com/kvokka/kvokka-harness-plugins/tree/main/plugins/before-after)
on demand. Follow the skill's [browser setup](https://github.com/kvokka/kvokka-harness-plugins/tree/main/plugins/before-after#setup)
once per host. Agents sharing a profile can see its description. Only the agent assigned to capture a
comparison needs the skill instructions. When delegating to a helper, name the skill, revisions and scenario
in its brief. Have it return the PNG paths and results.

When a [page the writer owns](#who-edits-product-documentation) needs a change, call the writer before commit and CI.
Give it the audience, scope and diff. For example, “Check the new export flag against the parser. Update the
user guide and reference, then verify the changed example. Report any mismatch.” The writer works in the same checkout.
Leave those pages to it until it returns. The coder reviews the diff, commits and handles CI.

Chezmoi renders `docs-writing.md` from the same directory into each client's skills. Claude preloads
`docs-writing` from `~/.claude/skills/` on Linux. Codex discovers it in `~/.agents/skills/` even with a
separate `CODEX_HOME` or when chezmoi skips Claude. Run `python3 tests/test_coder_profiles.py` from
the source checkout to verify the rendered roles and skills. For a project's own checks, see
`~/.config/docs-writing/README.md`.

### Who edits product documentation

Install `writer-guard@kvokka-harness-plugins` in both coder profiles using the [plugin setup](#manual-steps-once-per-machine).
The hook needs `python3`. A project opts in by placing an empty `.writer-guard` file at its Git root. Commit
the file to opt in across checkouts. Without it the hook does nothing.

The hook reserves the root `README.md`, `docs/index.md`, `docs/SUMMARY.md`, `docs/{tutorials,how-to,reference,concepts}/*.md`
and `skills/<name>/SKILL.md` for the writer. The coder handles everything else, including deeper paths, YAML,
`book.toml` and `engineering/`. The hook checks direct `Edit`, `Write` and `apply_patch` calls only. Shell
commands and generators can write files without those calls. Use the edit tools and review the complete diff.

### Read before an edit

Before recommending or making changes to workflows or project-bootstrap, read
[the review record](workflows/reviews.md). The dotfiles repository's `engineering/reading.toml`
covers both directories.

The main clients and both coder profiles enable [Engineering Principles](https://github.com/kvokka-agent/engineering-principles).
See `engineering/laws/temporary.md` in the dotfiles repository for the planned marketplace migration.
[Install the plugin](#manual-steps-once-per-machine) in each client. Without a preset header the first prompt
selects `interactive`. Native subagents inherit the preset. Only the main clients offer the plugin's
`project-bootstrap` and `laws-review` skills.

The owner chose Engineering Principles to check direct edits because its hooks can also credit rules
delivered at session start. Revisit this choice if the hooks cannot verify delivery for a required file.
The plugin does not read `engineering/reading.toml`. Follow the reading instructions in the project's `AGENTS.md`.

## The owner's language

The language belongs to the reader of a text, not to the provider that writes it. A session of a workflow writes
in the owner's language only what the owner reads as the agent wrote it:

| Text | Prompt |
| --- | --- |
| The summary of a loop and of an epic (`done`, `owner`, `details`) | [review-loop/summary.md](workflows/review-loop/summary.md), [epic/summary.md](workflows/epic/summary.md) |
| A program architect's `note` | [program/milestone.md](workflows/program/milestone.md) |
| Every `question` of a coder or an architect | [lib/question.md](workflows/lib/question.md) |
| The `decisions` a plan leaves to the owner | [epic/architect.md](workflows/epic/architect.md), [program/milestone.md](workflows/program/milestone.md) |
| QA's `report` | [program/qa.md](workflows/program/qa.md) |

Everything else is in English, whatever language the task is in: reports, reviews and their findings, digests,
plans, tasks, criteria, requests between repositories and the lines of QA's checks. That includes what the owner
can also read on GitHub (the title and task of an issue or a pull request, a plan and its reviewers' remarks) and
the sections "For the owner" of a report or a review. A builder's session reads those first, and the summary tells
the owner what they hold. The frames the workflows' code writes around these texts are in English too.

The reasons are the owner's. Agents work best in English. An instruction to write another language does not stay
with one text: it spreads to everything the session passes on, and the work that follows gets worse. A provider's
setting cannot draw this line: Claude's `language` covers every reply of a session, and Codex has none. So
[no profile names a language](#the-coder-profiles), and the workflows' prompts name it field by field.

Set the language once for the environment, as `owner_language` in chezmoi's data:

- `homedir/.chezmoidata.yaml` holds the repository's value.
- For another one, set `data.owner_language` in `~/.config/chezmoi/chezmoi.yaml` and apply.

chezmoi writes the value to `workflows/lib/owner-language.txt`. A run reads the file with its prompts at startup,
so a change reaches the next run without a restart of the server. Without the file the language is English.

In a prompt, `{{ownerLanguage}}` stands for the value, and [lib/submission.md](workflows/lib/submission.md) holds
the rule for the rest of a result. Name `{{ownerLanguage}}` in the description of each new field for the owner,
and nowhere else.

## Manual steps, once per machine

1. **The text generator's API key and the management key of the usage limit source**: chezmoi writes them to
   `userdata/secrets` from fnox (`MY_CLI_LLM_PROXY_API_KEY`, `MY_CLI_PROXY_MANAGEMENT_PASSWORD`). Where fnox
   cannot give them, the apply goes on without them: enter them in T3's Settings.
2. **T3 Connect**, once for each environment: `t3 connect`, then `node ~/.t3/identity.mjs save`, and commit the fnox
   config it names ([Environments and new volumes](#environments-and-new-volumes)).
3. **The plugins of `claude-coder`**: Claude loads the plugins its `settings.json` enables from `~/.claude/plugins`,
   shared with the main Claude profile. Add any missing marketplaces.

   ```sh
   claude plugin marketplace add kvokka-agent/engineering-principles
   claude plugin marketplace add kvokka/kvokka-harness-plugins
   ```

   Use `claude plugin list --json --available` to check installed and available plugins. Refresh the
   catalog and install missing plugins listed in `enabledPlugins`.
   Install `before-after` once at user scope. Both the main client and
   `claude-coder` enable it. T3's `--settings` selects a profile within that installation.

   ```sh
   claude plugin install --scope user engineering-principles@engineering-principles
   claude plugin marketplace update kvokka-harness-plugins
   claude plugin install --scope user before-after@kvokka-harness-plugins
   ```

   Only the main client enables `grill-me-gently` and `user-report`. Claude installs `decision-form` with `grill-me-gently`.

   ```sh
   claude plugin install --scope user grill-me-gently@kvokka-harness-plugins
   claude plugin install --scope user user-report@kvokka-harness-plugins
   ```

   Only the coder profile needs `writer-guard`. Install it once, then disable it at user scope.

   ```sh
   claude plugin install --scope user writer-guard@kvokka-harness-plugins
   claude plugin disable --scope user writer-guard@kvokka-harness-plugins
   ```

4. **The plugins of `codex-coder`** have a separate installation. Use its own home for every command,
   including the marketplace refresh. Install each missing plugin enabled in its `config.toml`.

   ```sh
   CODEX_HOME=~/.t3/codex-coder codex plugin marketplace upgrade engineering-principles
   CODEX_HOME=~/.t3/codex-coder codex plugin add engineering-principles@engineering-principles
   CODEX_HOME=~/.t3/codex-coder codex plugin marketplace upgrade kvokka-harness-plugins
   CODEX_HOME=~/.t3/codex-coder codex plugin add before-after@kvokka-harness-plugins
   ```

   For main Codex, run the same commands without the `CODEX_HOME` override. After installation or an update,
   let Codex finish refreshing the plugin before trusting the Engineering Principles hooks in `/hooks`.
   Check trust again in a new session. Codex can add installation metadata that changes the plugin hash.
   Add `decision-form`,
   `grill-me-gently` and `user-report` there too. Trust the [user-report hooks](https://github.com/kvokka/kvokka-harness-plugins/tree/main/plugins/user-report#install-both-plugins)
   in `/hooks`. Automatic reports work only in Codex inside T3.

## Check the coder profiles

Check the same operation in both profiles whenever either changes. Trace each provider's launch
settings, shell and native tools. A shell test alone misses file access through a native tool.
Keep the provider-specific checks in `tests/test_coder_profiles.py` and the shared shell checks in
`tests/test_cg_cmd.py`.

Check on the host before relying on a workflow. If installation fails after a refresh, check the
[Claude catalog](https://github.com/kvokka/kvokka-harness-plugins/blob/main/.claude-plugin/marketplace.json)
and [Codex catalog](https://github.com/kvokka/kvokka-harness-plugins/blob/main/.agents/plugins/marketplace.json).
An enabled entry needs a published plugin. After publication, refresh, install and check again.

Check both Claude profiles. Expect `engineering-principles` and `before-after` enabled in each and
`writer-guard` enabled only with T3's settings. Check the inline agents `coder:helper` and
`coder:writer` and the capture skill in the component inventories.

```sh
(
  claude plugin list --json
  set -- --settings "$HOME/.t3/claude-coder/settings.json" --plugin-dir "$HOME/.t3/claude-coder/plugin"
  claude "$@" plugin list --json
  claude "$@" plugin details engineering-principles
  claude "$@" plugin details coder
  claude "$@" plugin details before-after
)
```

Check Codex's model-visible roles and skills in a private terminal. Look for `helper` and `writer`
in the agent tool and `before-after:before-after` and `docs-writing` in the skills. In the interactive
session open `/hooks` and verify that `engineering-principles` and `writer-guard` are enabled and trusted.
For an app-server client the corresponding calls are `skills/list` and `hooks/list`. A missing hook
needs installation even if the trust wrapper starts successfully.

```sh
(
  export CODEX_HOME="$HOME/.t3/codex-coder" CODEX_TRUSTED_MARKETPLACES="engineering-principles kvokka-harness-plugins"
  "$CODEX_HOME/bin/codex-trusted" debug prompt-input
  "$CODEX_HOME/bin/codex-trusted"
)
```

## codex-coder: plugin hooks

Codex runs a plugin's hook only while it is trusted, and skips it without a word otherwise. Each change of the
plugin, an update of the plugin included, makes its hooks untrusted again.

So T3 starts Codex through `codex-coder/bin/codex-trusted` (the instance's `binaryPath`; chezmoi fetches it from
kvokka-harness-plugins every day). At each start it trusts the hooks of the installed plugins of the marketplaces in
`CODEX_TRUSTED_MARKETPLACES` (the instance's `environment` in T3's settings), so
an update of those plugins needs no approval. A plugin that is not installed is left alone. When a hook stays
untrusted all the same, Codex is not started: the session fails with `codex-trusted: codex is not started` and the
cause on stderr. Fix the cause, or trust the hooks by hand with `CODEX_HOME=~/.t3/codex-coder codex`, then `/hooks`.

- The trust lives in `[hooks.state]` of `codex-coder/config.toml`, which `codex-trusted` writes. The config is a
  chezmoi modify-template that pins no plugin's hash (it goes stale with the next plugin update) and keeps the entries
  it finds, so a chezmoi apply leaves the trust in place. It pins the hash of its own hook alone, the one that
  refuses `t3_mcp_server_update`: that hash changes only with the hook's declaration.
- A plugin from another marketplace goes into `config.toml` (the marketplace and the plugin) and its marketplace into
  `CODEX_TRUSTED_MARKETPLACES`; without the latter, its hooks wait for an approval in `/hooks`.
