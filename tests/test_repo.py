import ast
import hashlib
import os
import re
import unittest

from .helpers import DRAFTS, ROOT, read_text


def tracked_text_files():
    skip = {".git", ".venv", "__pycache__", "runs", "local", "handoffs"}
    for root, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in skip]
        for f in files:
            p = os.path.join(root, f)
            try:
                yield p, read_text(p)
            except UnicodeDecodeError:
                continue


class RepoTests(unittest.TestCase):
    def test_license_is_mit_in_the_handle_name(self):
        text = read_text(os.path.join(ROOT, "LICENSE"))
        self.assertTrue(text.startswith("MIT License"))
        self.assertIn("Copyright (c) 2026 CringeCop (@CringeCopX)", text)

    def test_env_example_holds_only_the_placeholder(self):
        self.assertEqual(read_text(os.path.join(ROOT, ".env.example")).strip(), "XAI_API_KEY=your_key_here")

    def test_gitignore_keeps_secrets_and_local_files_out(self):
        words = read_text(os.path.join(ROOT, ".gitignore")).split()
        for needle in (".env", ".venv/", "state.md", "runs/", "local/"):
            self.assertIn(needle, words)

    def test_the_key_variable_is_read_in_one_module_only(self):
        hits = [f for f in sorted(os.listdir(os.path.join(ROOT, "cringe_panel")))
                if f.endswith(".py") and "XAI_API_KEY" in read_text(os.path.join(ROOT, "cringe_panel", f))]
        self.assertEqual(hits, ["grok_client.py"])

    def test_source_files_parse_as_python_3_10(self):
        for base in ("cringe_panel", "tests", "scripts"):
            for f in os.listdir(os.path.join(ROOT, base)):
                if f.endswith(".py"):
                    ast.parse(read_text(os.path.join(ROOT, base, f)), f, feature_version=(3, 10))

    def test_files_marked_unchanged_in_copied_md_match_their_hash(self):
        rows = re.findall(r"^\| (\S+) \| \S+ \| unchanged[^|]*\| ([0-9a-f]{64}) \|$", read_text(os.path.join(ROOT, "COPIED.md")), re.M)
        self.assertGreaterEqual(len(rows), 7)
        for path, sha in rows:
            with open(os.path.join(ROOT, path), "rb") as f:
                self.assertEqual(hashlib.sha256(f.read()).hexdigest(), sha, path)

    def test_every_sample_draft_is_listed_as_invented(self):
        listing = read_text(os.path.join(DRAFTS, "README.md"))
        self.assertIn("invented for this repository", listing)
        for f in os.listdir(DRAFTS):
            if f.endswith(".txt"):
                self.assertIn(f, listing)

    def test_no_file_links_an_x_post(self):
        rx = re.compile(r"(?:x|twitter)\.com/\w+/status/\d+")
        for path, text in tracked_text_files():
            self.assertIsNone(rx.search(text), path)

    def test_readme_states_the_limits(self):
        text = read_text(os.path.join(ROOT, "README.md"))
        for needle in ("A team of AI agents wrote", "has not been run with a key", "not a prediction of backlash",
                       "Demand for this tool is unproven", "bot mode", "automated critique, not a fact"):
            self.assertIn(needle, text)


if __name__ == "__main__":
    unittest.main()
