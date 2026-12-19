"""Tests of the repo lint, scripts/lint.py (stdlib unittest).

    python3 -m unittest discover -s test/lint -v
"""

import os
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SCRIPT = os.path.join(REPO, "scripts", "lint.py")
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(REPO, "scripts"))

import lint  # noqa: E402

GOOD_SKILL = "---\nname: demo\ndescription: A demo skill.\n---\n\n# Demo\n"


class Tree(unittest.TestCase):
    """A throwaway repo-like tree; `write` adds a file to it."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, rel, text):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def lint(self, *rels):
        return lint.lint([os.path.join(self.root, rel) for rel in rels], root=self.root)


class FrontmatterTest(Tree):
    def test_a_complete_frontmatter_passes(self):
        self.write("skills/demo/SKILL.md", GOOD_SKILL)
        self.assertEqual(self.lint("skills/demo/SKILL.md"), [])

    def test_a_folded_description_counts(self):
        self.write("skills/demo/SKILL.md", "---\nname: demo\ndescription: >-\n  Folded text.\n---\n")
        self.assertEqual(self.lint("skills/demo/SKILL.md"), [])

    def test_a_missing_frontmatter_names_the_file(self):
        self.write("skills/demo/SKILL.md", "# Demo\n")
        self.assertEqual(
            self.lint("skills/demo/SKILL.md"),
            [f"{os.path.join('skills', 'demo', 'SKILL.md')}:1: no frontmatter: the file must open on a `---` line"],
        )

    def test_an_unclosed_frontmatter_fails(self):
        self.write("skills/demo/SKILL.md", "---\nname: demo\ndescription: x\n")
        self.assertIn("not closed", self.lint("skills/demo/SKILL.md")[0])

    def test_each_missing_field_is_reported(self):
        self.write("skills/demo/SKILL.md", "---\ndisable-model-invocation: true\n---\n")
        report = self.lint("skills/demo/SKILL.md")
        self.assertEqual(len(report), 2)
        self.assertIn("lacks `description`", report[0])
        self.assertIn("lacks `name`", report[1])

    def test_an_empty_field_is_missing(self):
        self.write("skills/demo/SKILL.md", "---\nname: demo\ndescription:\n---\n")
        self.assertIn("lacks `description`", self.lint("skills/demo/SKILL.md")[0])

    def test_the_name_must_be_the_folder(self):
        self.write("skills/demo/SKILL.md", GOOD_SKILL.replace("name: demo", "name: other"))
        self.assertIn("differs from the folder `demo`", self.lint("skills/demo/SKILL.md")[0])

    def test_only_skill_files_need_a_frontmatter(self):
        self.write("skills/demo/NOTES.md", "# Notes\n")
        self.write("docs/SKILL.md", "# Not a skill\n")
        self.assertEqual(self.lint("skills/demo/NOTES.md", "docs/SKILL.md"), [])


class LinkTest(Tree):
    def test_existing_relative_links_pass(self):
        self.write("docs/a.md", "x")
        self.write("docs/img.png", "x")
        self.write(
            "docs/index.md",
            "[a](a.md) [a](./a.md#part) ![i](img.png \"title\") [dir](.) [root](/docs/a.md)\n[ref]: a.md\n",
        )
        self.assertEqual(self.lint("docs/index.md"), [])

    def test_a_broken_link_names_file_and_line(self):
        self.write("docs/index.md", "# Title\n\nSee [b](missing.md#x).\n")
        self.assertEqual(
            self.lint("docs/index.md"),
            [f"{os.path.join('docs', 'index.md')}:3: broken link: `missing.md#x` (no such file)"],
        )

    def test_a_broken_reference_definition_fails(self):
        self.write("docs/index.md", "[ref]: ../nope.md\n")
        self.assertIn("broken link: `../nope.md`", self.lint("docs/index.md")[0])

    def test_urls_anchors_and_mail_are_not_checked(self):
        self.write("docs/index.md", "[u](https://example.org/x.md) [m](mailto:a@b.c) [h](#here)\n")
        self.assertEqual(self.lint("docs/index.md"), [])

    def test_code_is_skipped(self):
        self.write(
            "docs/index.md",
            "`[a](nope.md)`\n\n```md\n[b](nope.md)\n```\n\n~~~\n[c](nope.md)\n~~~\n",
        )
        self.assertEqual(self.lint("docs/index.md"), [])

    def test_non_markdown_files_are_ignored(self):
        self.write("docs/x.txt", "[a](nope.md)\n")
        self.assertEqual(self.lint("docs/x.txt"), [])


class CommandTest(unittest.TestCase):
    def run_lint(self, *args):
        return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True)

    def test_the_repo_is_clean(self):
        result = self.run_lint()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("lint: ok", result.stdout)

    def test_a_problem_exits_1_and_prints_the_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "broken.md")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("[x](missing.md)\n")
            result = self.run_lint(path)
        self.assertEqual(result.returncode, 1)
        self.assertIn("broken.md:1: broken link: `missing.md`", result.stdout)
        self.assertIn("1 problem(s)", result.stderr)


if __name__ == "__main__":
    unittest.main()
