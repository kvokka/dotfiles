# ~/.t3

T3 Code's home. chezmoi (kvokka/dotfiles, `homedir/dot_t3/`) writes everything here except the state T3 keeps
itself. This file describes the server, the coder profiles and the manual steps chezmoi cannot do. The workflows
have their own, [`workflows/README.md`](workflows/README.md).

## Layout

- `userdata/`: T3's settings and themes. T3 rewrites `settings.json` itself, so chezmoi's `modify_` template
  merges its pinned keys into the current file. The text generator's `baseUrl` is rendered from
  `.my_cli_llm_proxy.url`: T3 expands no variables in its settings. Secrets stay in `userdata/secrets`.
- `claude-coder/` holds the Claude provider settings and subagents. T3 passes `settings.json` to Claude with
  `--settings` and the absolute path of `plugin/` with `--plugin-dir`. T3 expands `~` only in `--settings`.
- `codex-coder/`: the `CODEX_HOME` of the Codex provider instance: `config.toml`, the subagent roles in `agents/`,
  and `bin/codex-trusted`, which T3 runs instead of `codex`.
- `workflows/`: T3 workflows. T3 loads the top-level `.ts`, `.mts`, `.js` and `.mjs` files; those here are written as
  `.mjs`. `lib/` holds what they share, and a folder named as a workflow holds its prompts and its README.

## The server

- **Linux (the devcontainer):** the mise daemon `t3` (pitchfork) of `~/.config/mise/config.devcontainer.toml` runs
  `fnox exec -- t3 serve --port 3773 --lan`; compose publishes 3773, and a client pairs with `t3 pair`. `fnox exec`
  gives the server and every agent it starts the secrets of the fnox profile, so a new secret reaches them after
  `pitchfork restart t3`. It runs the version mise pins, and its `watch` restarts it when mise installs another one,
  which stops the agent turns under way. A restart also retires every unfinished run of a workflow version the files
  no longer define ("Changing the workflows" in `workflows/README.md`).
- Never `t3 up` or `t3 service install` (they need systemd), nor `t3 update` (it installs into `~/.t3/runtime`,
  which the daemon does not run).
- **macOS:** the desktop app (`brew-cask:t3-code`) runs its own local server on the same `userdata/`.

## The coder profiles

`claude-coder` and `codex-coder` are T3 provider instances (`providerInstances` of the settings) for agents that
work alone; the workflows run on them.

- **Plugins:** both enable the plugins of `kvokka/kvokka-harness-plugins` and ponytail, except `agent-mail` (the
  sessions of a workflow work alone and have no one to write to) and `dcg` (it judges a command by its words, so it
  refuses a session its own scratch files, its own containers and a file whose text names a deletion, and an
  unattended session has no one to ask). `warm-worktrees` is Claude's alone (Codex has no worktree hooks): a
  subagent's worktree goes to `~/.t3/worktrees/<repository>/`, with a copy-on-write clone of the cargo `target/` of
  the session's checkout. A variable a plugin reads
  goes in the `env` of `claude-coder/settings.json`, or in the instance's `environment` for Codex.
- **What a session of a workflow cannot use stays out of its context:** every request carries the schema of each
  tool and the list of the skills, so each of them is paid for at every call of every session.
  - Claude's `permissions.deny` names the tools made for a person at a terminal (`Workflow`, `ScheduleWakeup`,
    `ReportFindings`, `AskUserQuestion`): a bare name there takes the tool out of the request, not only its calls.
  - Both harnesses give a coder session the user's own skills too (`~/.claude/skills`, `~/.agents/skills`). Those made
    for a chat with the owner (`epic`, `grilling`, `review-loop`, and Claude's `project-bootstrap` and `council`) are
    off in the profiles: `skillOverrides` for Claude, `[[skills.config]]` for Codex. A description that matches a
    prompt makes Codex read the skill: `epic`'s matches the prompts of an epic's reviewers.
  - Claude's Code Mode refuses a session T3 starts (T3 names itself as the entrypoint, and Code Mode knows the
    terminal, `claude -p` and the Agent SDK alone), so the profile does not ask for it.
- **`claude-coder/settings.json` is strict JSON:** Claude drops a `--settings` file it cannot parse whole (a trailing
  comma is enough) and runs the session on the user settings alone.
- **A short prompt cache**, to keep cache writes cheap: 5 minutes for Claude (`promptCacheTtl`,
  `subagentPromptCacheTtl`), 30 minutes for Codex (the API's own, no setting). The `cache-warm` plugin tells the
  agents the lifetime from `CACHE_WARM_TTL` (Codex's `environment` sets 30, Claude takes the plugin's default of 5):
  keep it equal to the real one. In Claude the plugin also refuses a command in the foreground whose timeout
  outlasts the cache, and holds the end of a turn while a subagent of the session runs in the background, sending
  the agent back to check before the cache expires: a session whose turn has ended makes no request until that
  subagent ends. In a workflow the plugin's rule is for what only the session can drive (a subagent, a service it
  probes): a run whose output it would only read (a suite, a build) it hands to the loop, which makes it between the
  sessions (`workflows/review-loop/README.md`, "A round").
- **A project's rules:** both read a project's `CLAUDE.md` or `AGENTS.md`, whichever it has (Claude by the option
  `instructionFiles` of `cc-plugin-agents-md`, Codex by `project_doc_fallback_filenames`), so a reviewer on one
  harness judges by the rules a coder on the other was given.
- **Ponytail** runs for the coder and the subagents that work on code (`PONYTAIL_SUBAGENT_MATCHER` of each
  profile). The writer and the read-only search agents go without. For Codex see [its plugin hooks](#codex-coder-plugin-hooks).

### Subagents

Keep the instructions for each role identical in `claude-coder/plugin/agents/` and `codex-coder/agents/`.
Each file selects the model. Leave the model out of Codex's `spawn_agent` call. Claude's agents run in the
background (`background: true`) so their caller can keep its prompt cache warm while they work. The
`cache-warm` plugin refuses other subagents requested in the foreground.

| Claude Code | Codex | When to call |
| --- | --- | --- |
| `coder:expert` | `expert` | Ask the stronger model about a plan, a design choice or a stubborn bug. |
| `coder:helper` | `helper` | Give routine work to the cheaper model and check its evidence. |
| `coder:writer` | `writer` | Ask the stronger model to edit product documentation and shipped skills. |

When a [page the writer owns](#who-edits-product-documentation) needs a change, call the writer before commit and CI.
Give it the audience, scope and diff. For example, “Check the new export flag against the parser. Update the
user guide and reference, then build the book. Report any mismatch.” The writer works in the same checkout.
Leave those pages to it until it returns. The coder reviews the diff, commits and handles CI.

Claude preloads `docs-writing` from `~/.claude/skills/` on Linux. Codex discovers it in `~/.agents/skills/`
even with a separate `CODEX_HOME`. Keep both copies identical. The writer can read the latter directly on
machines where chezmoi skips `~/.claude/`. For a project's own checks, see `~/.config/docs-writing/README.md`.

### Who edits product documentation

Install `writer-guard@kvokka-harness-plugins` in both coder profiles using the [plugin setup](#manual-steps-once-per-machine).
The hook needs `python3`. A project opts in by placing an empty `.writer-guard` file at its Git root. Commit
the file to opt in across checkouts. Without it the hook does nothing.

The hook reserves the root `README.md`, `docs/index.md`, `docs/SUMMARY.md`, `docs/{tutorials,how-to,reference,concepts}/*.md`
and `skills/<name>/SKILL.md` for the writer. The coder handles everything else, including deeper paths, YAML,
`book.toml` and `engineering/`. The hook checks direct `Edit`, `Write` and `apply_patch` calls only. Shell
commands and generators can write files without those calls. Use the edit tools and review the complete diff.

## Manual steps, once per machine

1. **The text generator's API key**: enter it in T3's Settings. T3 keeps it in `userdata/secrets`.
2. **T3 Connect**: `t3 connect`.
3. **The plugins of `claude-coder`**: Claude loads the plugins its `settings.json` enables from `~/.claude/plugins`,
   shared with the main Claude profile. Add any missing marketplaces.

   ```sh
   claude plugin marketplace add kvokka/kvokka-harness-plugins
   claude plugin marketplace add DietrichGebert/ponytail
   ```

   Use `claude plugin list --json --available` to check installed and available plugins. If an existing
   catalog lacks `writer-guard`, run `claude plugin marketplace update kvokka-harness-plugins`.
   Install missing plugins listed in `enabledPlugins`, including `ponytail@ponytail`. Installation enables
   a plugin at user scope. Keep `writer-guard` off there so only the coder profile enables it.

   ```sh
   claude plugin install writer-guard@kvokka-harness-plugins
   claude plugin disable --scope user writer-guard@kvokka-harness-plugins
   claude plugin list
   claude --settings ~/.t3/claude-coder/settings.json plugin list
   ```

4. **The plugins of `codex-coder`**: `CODEX_HOME=~/.t3/codex-coder codex plugin list` shows what is installed;
   install what `config.toml` enables and is missing:

   ```sh
   CODEX_HOME=~/.t3/codex-coder codex plugin marketplace upgrade
   CODEX_HOME=~/.t3/codex-coder codex plugin add <name>@<marketplace>
   ```

## codex-coder: plugin hooks

Codex runs a plugin's hook only while it is trusted, and skips it without a word otherwise. Each change of the
plugin, an update of the plugin included, makes its hooks untrusted again.

So T3 starts Codex through `codex-coder/bin/codex-trusted` (the instance's `binaryPath`; chezmoi fetches it from
kvokka-harness-plugins every day). At each start it trusts the hooks of the installed plugins of the marketplaces in
`CODEX_TRUSTED_MARKETPLACES` (the instance's `environment` in T3's settings: `kvokka-harness-plugins ponytail`), so
an update of those plugins needs no approval. A plugin that is not installed is left alone. When a hook stays
untrusted all the same, Codex is not started: the session fails with `codex-trusted: codex is not started` and the
cause on stderr. Fix the cause, or trust the hooks by hand with `CODEX_HOME=~/.t3/codex-coder codex`, then `/hooks`.

- The trust lives in `[hooks.state]` of `codex-coder/config.toml`, which `codex-trusted` writes. The config is a
  chezmoi modify-template that pins no plugin's hash (it goes stale with the next plugin update) and keeps the entries
  it finds, so a chezmoi apply leaves the trust in place. It pins the hash of its own hook alone, the one that
  refuses `t3_mcp_server_update`: that hash changes only with the hook's declaration.
- A plugin from another marketplace goes into `config.toml` (the marketplace and the plugin) and its marketplace into
  `CODEX_TRUSTED_MARKETPLACES`; without the latter, its hooks wait for an approval in `/hooks`.
