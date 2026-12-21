"""Exercise navigation in a disposable checkout with no T3 server."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "tools/t3-context.py"


class Navigation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.root = self.home / "o/product"
        self.workflows = self.root / "homedir/dot_t3/workflows"
        self.lib = self.workflows / "lib"
        self.lib.mkdir(parents=True)
        self.bootstrap = self.root / "homedir/dot_claude/skills/project-bootstrap"
        self.bootstrap.mkdir(parents=True)
        self.env = {"HOME": tmp.name, "PATH": f"{tmp.name}:{os.environ['PATH']}"}
        self.fake("t3", "exit 77")
        self.git("init", "-q")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.org")
        (self.workflows / "build.mjs").write_text(
            'import "./lib/prepare.mjs";\nimport "./lib/check.mjs";\n'
        )
        (self.lib / "source.mjs").write_text("export const source = 1;\n")
        for name in ("prepare", "check"):
            (self.lib / f"{name}.mjs").write_text(
                'import { source } from "./source.mjs";\n'
                f"export const {name} = () => source;\n"
            )
        (self.lib / "flow.test.mjs").write_text(
            '// import "./source.mjs";\nawait import("./prepare.mjs");\nawait import("./check.mjs");\n'
        )
        (self.workflows / "reviews.md").write_text(
            "# Decisions\n\n| Trade-off | [Save plans](lib/flow.test.mjs) | Plans become optional |\n"
        )
        (self.lib / "unrelated.mjs").write_text("export const old = 1;\n")
        self.git("add", ".")
        self.git("commit", "-qm", "test: initial state")

    def fake(self, name, command):
        script = self.home / name
        script.write_text(f"#!/bin/sh\n{command}\n")
        script.chmod(0o755)

    def git(self, *args):
        return subprocess.check_output(
            ["git", *args], cwd=self.root, env=self.env, text=True
        )

    def context(self, *args):
        return subprocess.check_output(
            [sys.executable, SCRIPT, *args],
            cwd=self.root,
            env=self.env,
            text=True,
            stderr=subprocess.PIPE,
            timeout=10,
        )

    def test_environment_and_lookup(self):
        self.fake("t3", "echo fixture-cli")
        self.fake("mise", 'echo "$HOME/t3"')
        installed = self.home / "installed"
        installed.mkdir()
        self.env["T3CODE_WORKFLOWS"] = str(installed)
        (installed / "build.mjs").write_text("throw Error('installed');")
        (installed / "extra.mjs").write_text("throw Error('private');")
        out = self.context("--env")
        self.assertIn("fixture-cli", out)
        self.assertIn("Different (1)  build.mjs", out)
        self.assertIn("Installed only (1)  extra.mjs", out)
        self.assertNotIn("private", out)
        focused = self.context("prepare")
        self.assertIn("prepare:2", focused)
        self.assertIn("build.mjs:1", focused)
        self.assertIn("lib/flow.test.mjs:2", focused)
        self.assertNotIn("fixture-cli", focused)

    def test_map_discovers_new_files(self):
        (self.workflows / "export.mjs").write_text('import "./lib/render.mjs";\n')
        (self.workflows / "standalone.mjs").write_text("export const enabled = true;\n")
        (self.lib / "render.mjs").write_text("export const render = () => 42;\n")
        out = self.context("--map")
        self.assertIn("export.mjs", out)
        self.assertIn("render.mjs", out)
        self.assertIn("standalone.mjs", out)

    def test_reexport_and_computed_import(self):
        (self.lib / "api.mjs").write_text('export { source } from "./source.mjs";\n')
        (self.workflows / "use.mjs").write_text(
            'import { source } from "./lib/api.mjs";\n'
        )
        (self.workflows / "other.mjs").write_text(
            'await import("./lib/source.mjs" + suffix);\n'
        )
        out = self.context("--impact", "source.mjs")
        self.assertIn("lib/api.mjs:1", out)
        self.assertIn("use.mjs:1", out)
        self.assertNotIn("other.mjs", out)

    def test_files_share_dependencies_consumers_and_evidence(self):
        out = self.context("--files", "prepare.mjs", "lib/check.mjs")
        for item in (
            "lib/source.mjs",
            "build.mjs",
            "lib/flow.test.mjs",
            "reviews.md:3",
        ):
            self.assertEqual(out.count(item), 1, out)
        self.assertNotIn("unrelated.mjs", out)

    def test_transitive_impact_terminates_on_cycle(self):
        (self.lib / "source.mjs").write_text(
            'import "./prepare.mjs";\nexport const source = 2;\n'
        )
        out = self.context("--impact", "lib/source.mjs")
        for item in (
            "lib/prepare.mjs:1",
            "lib/check.mjs:1",
            "build.mjs:",
            "lib/flow.test.mjs:",
        ):
            self.assertIn(item, out)
        self.assertNotIn("lib/flow.test.mjs:1", out)
        self.assertNotIn("unrelated.mjs", out)

    def test_since_includes_committed_staged_deleted_and_untracked(self):
        (self.lib / "source.mjs").write_text(
            'import { writeFileSync } from "node:fs";\n'
            'writeFileSync("executed", "unexpected");\nexport const source = 2;\n'
        )
        self.git("commit", "-qam", "test: change source")
        (self.bootstrap / "guide.md").write_text("Prepare a project.\n")
        self.git("add", self.bootstrap)
        (self.lib / "unrelated.mjs").unlink()
        (self.lib / "fresh.mjs").write_text("export const fresh = 1;\n")
        before = self.git("status", "--porcelain")
        out = self.context("--since", "HEAD~1")
        self.assertEqual(out, self.context("--since", "HEAD~1"))
        self.assertIn("M lib/source.mjs", out)
        self.assertIn("D lib/unrelated.mjs", out)
        self.assertIn("? lib/fresh.mjs", out)
        self.assertIn("A homedir/dot_claude/skills/project-bootstrap/guide.md", out)
        self.assertIn("build.mjs:", out)
        self.assertIn("lib/flow.test.mjs:", out)
        self.assertEqual(before, self.git("status", "--porcelain"))
        self.assertFalse((self.root / "executed").exists())

    def test_unknown_base_and_ambiguous_file(self):
        with self.assertRaises(subprocess.CalledProcessError):
            self.context("--since", "missing-ref")
        other = self.workflows / "helpers"
        other.mkdir()
        (other / "source.mjs").write_text("export const other = 2;\n")
        with self.assertRaises(subprocess.CalledProcessError):
            self.context("--files", "source.mjs")

    def test_check_detects_drift_without_executing_modules(self):
        (self.workflows.parent / "README.md").write_text("# Coder setup\n")
        self.assertIn("homedir/dot_t3/README.md", self.context("Coder setup"))
        for profile in ("claude-coder", "codex-coder"):
            directory = self.workflows.parent / profile
            directory.mkdir()
            (directory / "config").touch()
        templates = self.root / "homedir/.chezmoitemplates/coder"
        templates.mkdir(parents=True)
        (templates / "guide.md").touch()
        (templates / "helper.md").touch()
        for app in ("agents", "claude"):
            skill = self.root / f"homedir/dot_{app}/skills/docs-writing"
            skill.mkdir(parents=True)
            (skill / "SKILL.md.tmpl").write_text('{{ template "coder/guide.md" . -}}\n')
        consumers = self.context("--impact", "guide.md")
        self.assertIn("dot_agents/skills/docs-writing/SKILL.md.tmpl:1", consumers)
        self.assertIn("dot_claude/skills/docs-writing/SKILL.md.tmpl:1", consumers)
        (self.bootstrap / "SKILL.md").touch()
        reading = self.root / "engineering/reading.toml"
        reading.parent.mkdir()
        rule = (
            '[[rules]]\nread = "homedir/dot_t3/workflows/reviews.md"\n'
            'edit = ["homedir/dot_t3/workflows", "homedir/dot_claude/skills/project-bootstrap"]\n'
        )
        with (self.workflows / "reviews.md").open("a") as record:
            record.write("| Decision | [Profiles](../README.md#setup) | Never |\n")
        (self.lib / "versions.mjs").write_text(
            "export const versions = { build: 1 };\n"
        )
        (self.lib / "source.mjs").write_text("throw Error('must not execute');\n")
        reading.write_text(rule + "sourceExtensions = true\n")
        with self.assertRaises(subprocess.CalledProcessError) as failure:
            self.context("--check")
        self.assertIn("engineering/reading.toml and the navigation roots disagree", failure.exception.stderr)
        reading.write_text(rule)
        self.context("--check")
        for path, error in [
            (templates / "guide.md", "unindexed import"),
            ("lib/source.mjs", "unindexed import"),
            ("lib/flow.test.mjs", "unindexed evidence"),
            ("build.mjs", "entry points disagree"),
        ]:
            with self.subTest(path=path):
                file = self.workflows / path
                original = file.read_bytes()
                file.unlink()
                with self.assertRaises(subprocess.CalledProcessError) as failure:
                    self.context("--check")
                self.assertIn(error, failure.exception.stderr)
                self.assertIn(Path(path).stem, failure.exception.stderr)
                file.write_bytes(original)
        self.fake("ast-grep", "exit 0")
        with self.assertRaises(subprocess.CalledProcessError) as failure:
            self.context("--check")
        self.assertIn("missing import in map", failure.exception.stderr)


if __name__ == "__main__":
    unittest.main()
