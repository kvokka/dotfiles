"""Run `python3 tests/test_docs_writing.py` with mdBook, Vale and Lychee on PATH."""

import shutil
import subprocess
import tempfile
import tomllib
import unittest
from pathlib import Path


class DocumentationGate(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "o/manual"
        samples = Path(__file__).resolve().parents[1] / "homedir/dot_config/docs-writing"
        shutil.copytree(samples, self.root)
        self.tasks = tomllib.loads((self.root / "tasks.toml").read_text())["tasks"]
        (self.root / "AGENTS.md").write_text("# Development\n")
        (self.root / "README.md").write_text("[Manual](docs/SUMMARY.md)\n")
        self.docs = self.root / "docs"
        self.docs.mkdir()
        (self.docs / "index.md").write_text("# Reports\n")
        self.summary = self.docs / "SUMMARY.md"
        self.summary.write_text("# Summary\n\n[Reports](index.md)\n")

    def gate(self):
        commands = [self.tasks[name]["run"] for name in ("docs:build", "docs:check")]
        return subprocess.run(
            ["sh", "-ec", "\n".join(commands)], cwd=self.root, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )

    def test_listed_readme(self):
        (self.docs / "guides").mkdir()
        (self.docs / "guides/README.md").write_text("# Export\n")
        with self.summary.open("a") as out:
            out.write("\n- [Export](guides/README.md)\n")
        result = self.gate()
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_source_link_outside_book(self):
        (self.docs / "index.md").write_text("[Contributors](../AGENTS.md)\n")
        result = self.gate()
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("AGENTS.html", result.stdout)

    def test_landing_page_first(self):
        (self.docs / "intro.md").write_text("# Introduction\n")
        self.summary.write_text("[Intro](intro.md)\n\n- [Reports](index.md)\n")
        result = self.gate()
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("List index.md first in SUMMARY.md.", result.stdout)

    def test_unlisted_print(self):
        (self.docs / "print.md").write_text("# Print\n")
        result = self.gate()
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("List print.md in SUMMARY.md.", result.stdout)


if __name__ == "__main__":
    unittest.main()
