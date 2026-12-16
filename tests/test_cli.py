import os
import subprocess
import sys
import unittest

from cringe_panel import grok_client
from cringe_panel.report import FIRST_LINE

from .helpers import BOTRUN, DRAFT, DRAFTS, REPORTS, REWRITE, ROOT, att, read_text, reply, tmpdir, write_text

SAMPLES = (("rebrand-note", False), ("launch-post", False), ("apology", True))


def cli(*args):
    env = {k: v for k, v in os.environ.items() if k != "XAI_API_KEY"}
    return subprocess.run([sys.executable, "-m", "cringe_panel", *args], cwd=ROOT, env=env, capture_output=True, text=True)


class CliTests(unittest.TestCase):
    def test_without_a_key_check_exits_2_and_sends_nothing(self):
        r = cli("check", os.path.join(DRAFTS, "launch-post.txt"))
        self.assertEqual(r.returncode, 2)
        self.assertIn("XAI_API_KEY is not set", r.stderr)
        self.assertIn("Nothing was sent anywhere", r.stderr)
        self.assertEqual(r.stdout, "")

    def test_the_client_refuses_before_loading_anything_without_a_key(self):
        with self.assertRaises(grok_client.MissingKeyError):
            grok_client.GrokClient(environ={})
        with self.assertRaises(grok_client.MissingKeyError):
            grok_client.GrokClient(environ={"XAI_API_KEY": "   "})

    def test_report_first_line_says_it_is_an_automated_critique(self):
        with tmpdir() as d:
            draft, r1, r2 = (os.path.join(d, n) for n in ("d.txt", "r1.json", "r2.json"))
            write_text(draft, DRAFT)
            write_text(r1, reply([att("journalist", "Prices go up 15% from Monday.", 2)], rewrite=REWRITE))
            write_text(r2, reply([]))
            r = cli("check", draft, "--mock", r1, r2)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.split("\n")[0], FIRST_LINE)
            self.assertTrue(FIRST_LINE.startswith("AUTOMATED CRITIQUE, NOT A FACT"))
            self.assertIn("SUMMARY: draft 2 / 10, rewrite 0 / 10", r.stdout)
            self.assertIn("It is not a prediction of backlash.", r.stdout)

    def test_unusable_reply_exits_1(self):
        with tmpdir() as d:
            draft, r1 = os.path.join(d, "d.txt"), os.path.join(d, "r1.json")
            write_text(draft, DRAFT)
            write_text(r1, "nope")
            r = cli("check", draft, "--mock", r1)
            self.assertEqual(r.returncode, 1)
            self.assertIn("Nothing was scored", r.stderr)

    def test_sample_reports_are_exactly_what_the_saved_bot_run_produces(self):
        for name, apology in SAMPLES:
            args = ["check", os.path.join(DRAFTS, name + ".txt"), "--work", os.path.join(BOTRUN, name)] + (["--apology"] if apology else [])
            with tmpdir() as d:
                # check --work writes check.json into the work folder, so run it on a copy
                import shutil
                work = shutil.copytree(os.path.join(BOTRUN, name), os.path.join(d, name))
                args[3] = work
                r = cli(*args)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout, read_text(os.path.join(REPORTS, "sample-%s.txt" % name)), name)
            self.assertIn("model label: grok-bot", r.stdout)


if __name__ == "__main__":
    unittest.main()
