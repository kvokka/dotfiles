# Upstream todo

Open upstream problems of the agent-stack tools, what to check when a new release ships, and what to change here once a problem is fixed. Pins live in `~/.config/mise/config.fw.toml` (dotfiles: `homedir/dot_config/mise/config.fw.toml`).

Read the tool's section before bumping its pin. Remove an item once the fix is released and adopted here; how the setup worked before does not belong here.

## cass

Pin: 0.9.0. Setup notes: [cass.md](cass.md).

- **Lexical search tokenizes only ASCII and CJK.** Russian words never match, and one Russian word empties a mixed query. No upstream issue exists yet.
  - Check: does `CassAnalyzer::analyze` in `crates/frankensearch-quill/src/scribe.rs` of Dicklesworthstone/frankensearch (the `frankensearch` pin in cass's `Cargo.toml`, 0.6.1 for cass 0.9.0) still keep only `is_ascii_alphanumeric()` and CJK?
  - When fixed: rebuild the lexical index with `mise run fw:cass-index`, unless the changelog says cass rebuilds it itself. Then drop the Cyrillic quirk from [cass.md](cass.md) and the English-keywords line from the instruction block `~/.config/fw/instructions/cass.md`.
- **Every release:**
  1. On a copy of the data dir, run `cass models backfill --tier quality --embedder multilingual-minilm --batch-conversations 1 --json`. It should exit 0 and report `embedder_id: multilingual-minilm-384`.
  2. Bump the pin and run `mise install`.
  3. Run `mise run fw:cass-nightly`, then `mise run fw:doctor`. The doctor should be all green.

## ubs

Pin: 5.4.9. Setup notes: [ubs.md](ubs.md).

- **Shared rule packs**: [issue #144](https://github.com/Dicklesworthstone/ultimate_bug_scanner/issues/144), illustrated by [PR #145](https://github.com/Dicklesworthstone/ultimate_bug_scanner/pull/145). Requested: a repeatable `--rules`, a `UBS_RULES` environment variable, and git rule packs (`git+URL[@REF][#subdirectory=DIR]`). The issue also reports two defects: rules in subdirectories are skipped by the Python module, and the README's `severity: critical` example does not parse.
  - The design of custom rules for this setup waits for the author's answer here: a separate rules repository whose rules every project hook loads. The upstream answer decides how the hook gets those rules.
  - Check: the release notes and the `--rules` entry of `ubs --help`.
- **Newer versions refuse a missing or empty `--rules` directory** (on `main` after 5.4.9). 5.4.9 ignores it silently. Once the hook passes `--rules`, make sure the directory always exists.
- **Every release:** after bumping the pin, commit once in a repository that has the template's `.pre-commit-config.yaml`. The first run downloads the new modules.

## cass-memory (cm)

Pin: a `main` commit, built from the source tarball.

- **No linux-arm64 release binary** (0.2.14 ships linux-x64, macOS and Windows only). This is why `cm` is built from source with the `http:` backend.
  - Check: the assets of the new release.
  - When one ships: switch to a `github:` release pin and drop the `postinstall` build.

## ntm

Pin: 1.35.1. Setup notes: [ntm.md](ntm.md). An item without a link has no upstream issue yet; file references are to the `v1.35.1` tag.

- **Built-in `default_claude` pins a model.** [#334](https://github.com/Dicklesworthstone/ntm/issues/334): every Claude pane gets a fixed `--model` unless `default_claude = ""`; deleting the key falls back to the built-in. Fixed on `main` after 1.35.1: the built-in is empty and `ntm config init` writes `default_claude = ""`.
  - Check: whether the release's built-in `default_claude` is empty.
  - When fixed: drop `default_claude = ""` and its comment from `~/.config/ntm/config.toml`, and the `default_claude` remark from the quirk in [ntm.md](ntm.md#quirks).
- **Built-in agent commands always pass an effort, and Codex a model.** The claude template defaults `--effort` to `xhigh`, the codex template pins `-m` and defaults `model_reasoning_effort` to `xhigh`, inside the template (`internal/config/templates.go:419-420`), so no `[models]` value leaves them to the clients' own config; an empty `default_codex` changes nothing. Hence our own `[agents] claude` and `codex` commands with the flags inside `{{if}}`.
  - Check: the two templates in the new release; until fixed, carry any change of theirs into our copies.
  - When fixed: drop `[agents] claude|codex` and `default_codex = ""`, and the quirk in [ntm.md](ntm.md#quirks).
- **cm hard-wired on port 8200.** The session monitor of every spawn starts the supervisor's cm spec (`internal/cli/monitor.go:113-122`, `internal/supervisor/supervisor.go:832-852`) with the fixed `DefaultPort: 8200`: no config key, environment variable or flag moves it, `[memory] enabled` does not stop it, `NTM_DISABLE_INTERNAL_MONITOR` stops it only with the whole monitor (auto-restart, file-change capture), and no setting points ntm at an external cm. `ntm memory context|outcome` find cm only through the pid file of ntm's own copy (`internal/cm/client.go:44`), while `ntm doctor` and `ntm serve` probe the ACFS port 8766 (`internal/cli/doctor.go:609`, `internal/serve/server.go:3025`). The help of `ntm memory serve` says spawn does not start the daemon (`internal/cli/memory.go:49`); the monitor that spawn launches does. Hence the forwarder daemon `ntm-cm-port`.
  - Check: whether the cm spec reads a port, an external cm URL or `[memory] enabled`.
  - When fixed: point ntm at our cm on 8766 or turn its own off, drop `ntm-cm-port` with its `fw:doctor` check, and the cm quirk in [ntm.md](ntm.md#quirks).
- **Dashboard Metrics panel is a stub.** `fetchMetricsCmd` returns an empty `panels.MetricsData{}` (`internal/tui/dashboard/commands.go:522-531`), and the panel hides itself while empty (`internal/tui/dashboard/dashboard.go:1265`); no tool can fill it.
  - Check: the same two places in the new release.
- **Quota panel (`$`) always reads "unavailable".** It reads the caut usage cache, which nothing writes any more (`internal/integrations/caut/poller.go:7-12`). The caut adapter also calls `caut status --json` and `caut usage --all --json` (`internal/tools/caut.go:300`, `:373`), which caut lacks.
  - Check: the poller comment and the adapter's subcommands.
  - When fixed: consider pinning caut in `config.fw.toml`.
- **rano panel is empty.** ntm calls `rano stats --all --json` (`internal/tools/rano.go:440`), a subcommand rano 0.2.x does not have.
  - Check: the arguments at that line against `rano --help`.
  - When fixed: consider pinning rano.
- **`ntm web` without login only on loopback.** Auth mode `local` refuses any other bind address (`internal/serve/server.go:1137`), and in `api_key` mode the dashboard page and its websocket sit behind the same auth middleware, which a browser cannot satisfy. Hence the socat daemon `ntm-web-publish`.
  - When ntm accepts a trusted forwarder or a browser login: drop `ntm-web-publish` and bind `ntm web` to 0.0.0.0:7337.
- **`ntm web` project pages need `project_dir`,** settable only through `PATCH /api/v1/config` and kept in memory (`internal/serve/server.go:2942`). The tmux hooks and `~/.config/fw/bin/ntm-web-project` set it to the focused session's repository.
  - When a flag or a project picker exists: set a default in the `ntm-web` daemon; with a picker, drop the script and the hooks.
- **`ntm web` Sessions and Agents pages are empty.** Fixed upstream after 1.35.1.
  - Check: `/api/v1/sessions` lists live tmux sessions.
- **A closed bead keeps its pane fenced.** `ntm assign` skips a pane whose assignment record is still active (`internal/cli/assign_placeability.go:147`), and only `--clear` or the completion detector of `ntm assign --watch` (`internal/cli/assign.go:6476`) ends the record; closing the bead in `br` does not. The worker prompt of the scout pipeline ends with `ntm assign <session> --clear <bead>`.
  - Check: whether `ntm assign` releases a pane whose bead is closed.
  - When fixed: drop the clear from `~/.config/ntm/pipelines/prompts/work.md` and step 4 in [ntm.md](ntm.md#scout--worker).
