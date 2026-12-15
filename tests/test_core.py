import json
import os
import tempfile
import unittest
from pathlib import Path

from context_budget import estimate_tokens, scan_paths, split_sections
from context_budget.cli import main

DUP = ("Always run the full test suite before committing, and never "
       "commit directly to the main branch without a reviewed pull "
       "request first.")


class TokenEstimateTests(unittest.TestCase):
    def test_cjk_about_one_token_per_char(self):
        self.assertEqual(estimate_tokens("上下文预算分析工具"), 9)

    def test_latin_about_chars_over_four(self):
        text = "the quick brown fox jumps over"  # 30 chars incl spaces
        est = estimate_tokens(text)
        self.assertGreaterEqual(est, 5)
        self.assertLessEqual(est, 12)

    def test_cjk_denser_than_latin_same_length(self):
        self.assertGreater(estimate_tokens("字" * 40),
                           estimate_tokens("a" * 40))

    def test_digits_and_code_denser_than_prose(self):
        self.assertGreater(estimate_tokens("12345678"),
                           estimate_tokens("abcdefgh"))

    def test_empty_is_zero(self):
        self.assertEqual(estimate_tokens(""), 0)


class SectionTests(unittest.TestCase):
    def test_split_by_heading(self):
        text = "intro text here\n\n# One\n\nbody one\n\n## Two\n\nbody two\n"
        sections = split_sections("x.md", text)
        self.assertEqual([s.heading for s in sections],
                         ["(preamble)", "One", "Two"])

    def test_heading_in_code_fence_ignored(self):
        text = "# Real\n\n```\n# not a heading\n```\n\nbody\n"
        sections = split_sections("x.md", text)
        self.assertEqual([s.heading for s in sections], ["Real"])


class ScanTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return str(p)

    def test_exact_duplicate_across_files(self):
        a = self.write("AGENTS.md", f"# A\n\n{DUP}\n")
        b = self.write("skills/demo/SKILL.md", f"# B\n\n{DUP}\n")
        report = scan_paths([a, b])
        exact = [d for d in report.duplicates if d.kind == "exact"]
        self.assertEqual(len(exact), 1)
        self.assertEqual(len(exact[0].locations), 2)
        self.assertGreater(exact[0].wasted_tokens, 0)

    def test_near_duplicate_detected(self):
        a = self.write("a.md", f"# A\n\n{DUP}\n")
        b = self.write("b.md", "# B\n\n" + DUP.replace("full", "complete") + "\n")
        report = scan_paths([a, b])
        kinds = [d.kind for d in report.duplicates]
        self.assertIn("near", kinds)

    def test_short_paragraphs_not_flagged(self):
        a = self.write("a.md", "# A\n\nRun the tests.\n")
        b = self.write("b.md", "# B\n\nRun the tests.\n")
        self.assertEqual(scan_paths([a, b]).duplicates, [])

    def test_directory_recursion(self):
        self.write("docs/one.md", "# One\n\n" + "word " * 30 + "\n")
        self.write("docs/sub/two.md", "# Two\n\n" + "word " * 30 + "\n")
        self.write("docs/ignore.txt", "not markdown")
        report = scan_paths([str(self.root / "docs")])
        self.assertEqual(len(report.files), 2)
        self.assertGreater(report.total_tokens, 0)

    def test_default_candidates(self):
        self.write("AGENTS.md", "# A\n\n" + "instruction " * 20 + "\n")
        self.write("skills/demo/SKILL.md", "# S\n\n" + "step " * 20 + "\n")
        cwd = os.getcwd()
        os.chdir(self.root)
        try:
            report = scan_paths([])
        finally:
            os.chdir(cwd)
        paths = [f.path for f in report.files]
        self.assertTrue(any(p.endswith("AGENTS.md") for p in paths))
        self.assertTrue(any(p.endswith("SKILL.md") for p in paths))

    def test_missing_path_raises(self):
        with self.assertRaises(FileNotFoundError):
            scan_paths([str(self.root / "nope.md")])


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.file = self.root / "AGENTS.md"
        self.file.write_text("# A\n\n" + "instruction " * 100 + "\n",
                             encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_budget_strict_exit_1_when_over(self):
        rc = main(["scan", str(self.file), "--budget", "10", "--strict"])
        self.assertEqual(rc, 1)

    def test_budget_without_strict_exit_0(self):
        rc = main(["scan", str(self.file), "--budget", "10"])
        self.assertEqual(rc, 0)

    def test_within_budget_exit_0(self):
        rc = main(["scan", str(self.file), "--budget", "100000", "--strict"])
        self.assertEqual(rc, 0)

    def test_json_output(self, capsys=None):
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = main(["scan", str(self.file), "--json", "--budget", "10"])
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertTrue(data["over_budget"])
        self.assertEqual(len(data["files"]), 1)
        self.assertIn("share_percent", data["files"][0])


if __name__ == "__main__":
    unittest.main()
