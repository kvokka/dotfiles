# Copyright (c) 2026 kvokka. MIT license.
"""Feed synthetic Claude and Codex events to the disk guard hook."""

import json
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

from dotfiles import Dotfiles, REPOSITORY, run_isolated

HOOK = REPOSITORY / "linux/dot-config/docker-compose/local-dev/disk-guard-hook"
SESSION = "11111111-1111-4111-8111-111111111111"


@unittest.skipUnless(sys.platform == "linux", "The disk guard runs on Linux")
class DiskGuardHook(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.folder = self.home / ".local/state/disk-guard/sessions"
        self.folder.mkdir(parents=True)

    def run_hook(self, name, command, **fields):
        event = {"hook_event_name": name, "session_id": SESSION, "tool_name": "Bash", "tool_input": {"command": command}}
        return subprocess.run([HOOK], input=json.dumps(event | fields), env={"HOME": str(self.home)},
                              cwd=self.home, text=True, capture_output=True, timeout=3)

    def test_held_session_may_only_list_and_delete(self):
        (self.folder / f"{SESSION}.hold").write_text("The disk is full.")
        for command in (
            "rm -rf '/tmp/a b' 2>/dev/null && df -h", "du -sh /tmp/* 2>&1 | sort -h | tail", "D=/tmp/x; rm -r $D\nls",
            "rm -rf /tmp/a \\\n  /tmp/b", "ls &>/dev/null", "ls # it's a note\nrm x", "ls &", "/bin/rm x",
            "find /tmp/x -name target -print0 | xargs -0 -n 1 rm -rf", "ls | xargs -I {} rm '{}'", "ls | xargs -d '\\n' rm",
            r"find /tmp \( -name 'a;b' -o -name b \) -exec rm -rf {} +", "find . -name a -exec rm {} \\;",
            "for d in /tmp/a /tmp/b; do rm -rf \"$d\"; done", "ls | while read -r d; do rm -rf \"$d\"; done",
            "[[ -d /tmp/x ]] && rm -r /tmp/x", "if [ -d x ]; then rm -r x; else ls; fi", "chmod -R u+w x && rm -r x",
            "timeout -s KILL 60 rm -r x", "timeout 60 rm x", "sudo rm -r /tmp/x", "sleep 60; df -h /", "(cd /tmp && rm a)",
            "git -C /x worktree remove --force y", "git clean -fdx", "cargo clean", "mbx gc", "uv cache clean",
            "docker builder prune -f", ["rm", "a b"],
        ):
            with self.subTest(command):
                result = self.run_hook("PreToolUse", command)
                self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))
        for command, what in (
            ("cargo build", "cargo build"), ("rm x; make", "make"), ("ls\nnpm ci", "npm ci"), ("(git clone a)", "git clone a"),
            ("git worktree add x", "git worktree add"), ("ls | xargs -n 1 cp -t /tmp", "cp"), ("timeout 5 make", "make"),
            ("for d in a; do make; done", "make"), ("ls # a note\ncargo build", "cargo build"), ("A=1 make", "make"),
            ("ls /tmp/a#1 && cargo build", "cargo build"), ("rm 'a' || make", "make"), ("ls |& make", "make"), (["make"], "make"),
            ("echo x > /tmp/f", "writing to /tmp/f"), ("cat a >> b", "writing to b"), ("rm a &>/tmp/log", "writing to /tmp/log"),
            ("cat a >| b", "writing to b"), ("(cat a)>b", "writing to b"), ("ls >&b", "writing to b"), ("cat a>'b c'", "writing to b c"),
            ("cat <<E\nE", "the redirection <<"), ("rm 'x", "a substitution or an unclosed quote"),
            *((c, "a substitution or an unclosed quote") for c in ("echo $(make)", 'echo "$(make)"', "echo `make`", "cat a >(make)")),
        ):
            for codex in ({}, {"turn_id": "t"}):
                with self.subTest(command, **codex):
                    result = self.run_hook("PreToolUse", command, **codex)
                    self.assertEqual((result.returncode, result.stdout), (2, ""))
                    self.assertEqual(result.stderr, f"disk-guard: refused {what}. The disk is full.\n")

    def test_codex_subagent_answers_for_its_own_thread(self):
        thread = "22222222-2222-4222-8222-222222222222"
        (self.folder / f"{thread}.hold").write_text("The disk is full.")
        (self.folder / f"{thread}.note").write_text("Clean up.")
        self.assertEqual(self.run_hook("PreToolUse", "make").returncode, 0)
        self.assertEqual(self.run_hook("PreToolUse", "make", turn_id="t", agent_id=thread).returncode, 2)
        self.assertIn("Clean up.", self.run_hook("PostToolUse", "ls", turn_id="t", agent_id=thread).stdout)

    def test_other_sessions_and_a_released_one_run_everything(self):
        hold = self.folder / f"{SESSION}.hold"
        hold.write_text("The disk is full.")
        self.assertEqual(self.run_hook("PreToolUse", "make", session_id="other").returncode, 0)
        self.assertEqual(self.run_hook("PreToolUse", "make", session_id=f"../{self.folder.name}/{SESSION}").returncode, 0)
        hold.unlink()
        self.assertEqual(self.run_hook("PreToolUse", "make").returncode, 0)
        self.folder.rmdir()
        self.assertEqual(self.run_hook("PreToolUse", "make").returncode, 0)

    def test_note_is_shown_once(self):
        (self.folder / f"{SESSION}.note").write_text('The disk is "85%" full.')
        self.assertEqual(self.run_hook("PostToolUse", "ls", session_id="other").stdout, "")
        shown = json.loads(self.run_hook("PostToolUse", "ls").stdout)["hookSpecificOutput"]
        self.assertEqual(shown, {"hookEventName": "PostToolUse", "additionalContext": 'The disk is "85%" full.'})
        self.assertEqual(self.run_hook("PostToolUse", "ls").stdout, "")
        self.assertEqual(list(self.folder.iterdir()), [])


@unittest.skipUnless(sys.platform == "linux", "The disk guard runs on Linux")
class GuardProfiles(unittest.TestCase):
    def test_hooks_can_reach_the_guard_but_coder_commands_cannot(self):
        # The command sandbox opens /tmp. Keep the test home outside it.
        with tempfile.TemporaryDirectory(dir=REPOSITORY) as root:
            home = Path(root)
            dot = Dotfiles(home)
            local = ".config/docker-compose/local-dev"
            dot.deploy(local, ".config/nono")
            # The real nono normally lives inside this home.
            sandbox = home / ".config/nono/profiles/agent-cmd.json"
            tool = json.dumps(shutil.which("nono"))
            sandbox.write_text(sandbox.read_text().replace('"read_file": [', f'"read_file": [{tool},'))
            wrapper = home / local / "cg-cmd"
            claude = json.loads(dot.deploy(".claude/settings.json"))["hooks"]
            overlay = json.loads(dot.deploy(".t3/claude-coder/settings.json"))["hooks"]
            self.assertTrue({"PreToolUse", "PostToolUse"}.isdisjoint(overlay))
            folder = home / ".local/state/disk-guard/sessions"
            folder.mkdir(parents=True)
            hold, note = (folder / f"{SESSION}.{suffix}" for suffix in ("hold", "note"))
            for profile in ("claude", "claude-coder", "codex", "codex-coder"):
                with self.subTest(profile=profile):
                    env = dict(dot.env, SHELL="/bin/sh", NONO_NO_UPDATE_CHECK="1")
                    if profile.endswith("-coder"):
                        env["NONO_PROFILE"] = "agent-cmd"
                    if profile.startswith("claude"):
                        hooks = claude | overlay if profile == "claude-coder" else claude
                        prefix = [wrapper]
                    else:
                        scope = ".codex" if profile == "codex" else ".t3/codex-coder"
                        hooks = tomllib.loads(dot.deploy(f"{scope}/config.toml"))["hooks"]
                        prefix = ["sh", "-c"]

                    def invoke(event, matcher):
                        [command] = [h["command"] for group in hooks[event] if group.get("matcher") == matcher
                                     for h in group["hooks"] if h["type"] == "command"]
                        data = {"hook_event_name": event, "session_id": SESSION, "tool_name": "Bash",
                                "tool_input": {"command": "make"}}
                        return run_isolated([wrapper, "--session", *prefix, command], cwd=home, env=env,
                                            input=json.dumps(data), timeout=4)

                    hold.write_text("Free space.")
                    blocked = invoke("PreToolUse", "^Bash$")
                    self.assertEqual(blocked.returncode, 2, blocked.stderr)
                    self.assertIn("Free space.", blocked.stderr)
                    if profile == "claude-coder":
                        command = f"~/{local}/disk-guard-hook; rm '{hold}'"
                        denied = run_isolated([wrapper, "--session", wrapper, command], cwd=home, env=env,
                                              input=json.dumps({"hook_event_name": "PostToolUse"}), timeout=4)
                        self.assertNotEqual(denied.returncode, 0)
                        self.assertIn("Permission denied", denied.stderr)
                    hold.unlink()
                    note.write_text("Clean up.")
                    shown = invoke("PostToolUse", None)
                    self.assertEqual(shown.returncode, 0, shown.stderr)
                    self.assertEqual(json.loads(shown.stdout)["hookSpecificOutput"]["additionalContext"], "Clean up.")
                    self.assertFalse(note.exists())


if __name__ == "__main__":
    from runner import main
    main()
