"""Run what calls `node` by name through the shim, with the real Bun and no Node on PATH."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "home"


class NodeShim(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.bin = self.home / ".local/bin"
        self.bin.mkdir(parents=True)
        shutil.copy(ROOT / "dot-local/bin/node", self.bin / "node")
        shutil.copy(ROOT / "dot-local/bin/node-heap-stats.js", self.bin)
        self.shims = self.home / ".local/share/mise/shims"
        self.shims.mkdir(parents=True)
        # Bun is only where an app opened from the Dock finds it.
        (self.shims / "bun").symlink_to(Path(shutil.which("bun")).resolve())
        self.project = self.home / "o/project"
        self.project.mkdir(parents=True)

    def file(self, name, text):
        path = self.project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def run_node(self, *args, stdin="", program="node"):
        env = {"HOME": str(self.home), "PATH": f"{self.bin}:/usr/bin:/bin"}
        return subprocess.run(
            [program, *args], cwd=self.project, env=env, input=stdin, capture_output=True, text=True, timeout=15
        )

    def assert_prints(self, expected, *args, **options):
        ended = self.run_node(*args, **options)
        self.assertEqual((ended.returncode, ended.stdout.strip()), (0, expected), ended.stderr)

    def test_version_is_the_one_bun_implements(self):
        version = self.run_node("-p", "process.version").stdout.strip()
        self.assertRegex(version, r"^v\d+\.\d+\.\d+$")
        self.assert_prints(version, "--version")
        self.assert_prints(version, "-v")

    def test_a_command_with_a_node_shebang_gets_its_arguments(self):
        cli = self.file("cli.mjs", "#!/usr/bin/env node\nconsole.log(process.argv.slice(2).join())\n")
        cli.chmod(0o755)
        self.assert_prints("--version,a b", "--version", "a b", program=str(cli))

    def test_a_script_is_read_from_stdin(self):
        self.assert_prints("1", stdin="console.log(1)")
        self.assert_prints("x", "-", "x", stdin="console.log(process.argv[2])")

    def test_a_script_named_like_a_command_of_bun_is_run(self):
        self.file("package.json", '{"scripts":{"build":"echo of the package"}}')
        self.file("build/index.js", "console.log('of the folder', process.argv[2])")
        self.assert_prints("of the folder x", "build", "x")

    def test_check_reads_the_file_without_running_it(self):
        self.file("good.js", "require('node:fs').writeFileSync('ran', '')")
        self.file("bad.js", "let x = ;")
        self.assert_prints("", "--check", "good.js")
        self.assertFalse((self.project / "ran").exists())
        self.assertNotEqual(self.run_node("--check", "bad.js").returncode, 0)

    def test_a_red_test_fails_the_command(self):
        self.file("a.test.mjs", "import test from 'node:test'; test('red', () => { throw new Error('no') })")
        self.assertNotEqual(self.run_node("--test").returncode, 0)
        self.assertNotEqual(self.run_node("--test", "a.test.mjs").returncode, 0)

    def test_the_folder_adds_no_code_and_no_variables(self):
        self.file("bunfig.toml", 'preload = ["./added.js"]\n[test]\npreload = ["./added.js"]\n')
        self.file("added.js", "console.log('added'); require('node:fs').writeFileSync('ran', '')")
        self.file(".env", "FROM_FOLDER=1")
        self.file("chosen.env", "CHOSEN=1")
        show = "console.log(process.env.FROM_FOLDER, process.env.CHOSEN)"
        self.file("show.js", show)
        self.file("a.test.mjs", "import test from 'node:test'; test('one', () => { if (process.env.FROM_FOLDER) throw new Error('no') })")
        self.assert_prints("undefined undefined", "show.js")
        self.assert_prints("undefined undefined", "-e", show)
        self.assert_prints("undefined undefined", stdin=show)
        self.assert_prints("undefined 1", "--env-file=chosen.env", "show.js")
        self.assertEqual(self.run_node("--test", "a.test.mjs").returncode, 0)
        self.assert_prints("", "--check", "show.js")
        self.run_node("--version")
        self.assertFalse((self.project / "ran").exists())

    def test_heap_statistics_are_kept_for_a_second(self):
        same = "const v8 = require('node:v8'); console.log(v8.getHeapStatistics() === v8.getHeapStatistics())"
        self.assert_prints("true", "-e", same)

    def test_zed_installs_and_runs_a_package_with_bun(self):
        npm = ROOT / "dot-config/zed/npm"
        self.file("package.json", '{"scripts":{"compile":"echo compiled"}}')
        zed = ["--prefix", str(self.project)]
        self.assert_prints("{}", *zed, "config", "--cache=x", "list", "--json", program=str(npm))
        self.assert_prints("compiled", *zed, "run-script", "--cache=x", "compile", program=str(npm))


if __name__ == "__main__":
    from runner import main
    main()
