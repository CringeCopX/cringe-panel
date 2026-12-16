import os
import unittest

from cringe_panel import botmode

from .helpers import DRAFT, REWRITE, att, read_text, reply, tmpdir, write_text

Q = "drops the vowels because the future doesn't need them"


class BotModeTests(unittest.TestCase):
    def setup(self, d, apology=False, rewrite=REWRITE):
        draft = os.path.join(d, "draft.txt")
        write_text(draft, DRAFT)
        work = os.path.join(d, "work")
        botmode.prepare(draft, work, apology)
        write_text(os.path.join(work, "reply-1.json"), reply([att("journalist", Q, 3)], rewrite=rewrite))
        return draft, work

    def test_full_flow_scores_draft_and_rewrite(self):
        with tmpdir() as d:
            draft, work = self.setup(d)
            self.assertEqual(botmode.rewrite_prompt(draft, work)["rewrite_status"], "ok")
            self.assertIn(REWRITE, read_text(os.path.join(work, "prompt-2.md")))
            self.assertIn("REWRITE WANTED: no", read_text(os.path.join(work, "prompt-2.md")))
            write_text(os.path.join(work, "reply-2.json"), reply([att("lawyer", "Prices will rise 15% from Monday", 1)]))
            res = botmode.ingest(draft, work, False)
            self.assertEqual((res["draft"]["score"], res["rewrite_run"]["score"]), (3, 1))

    def test_prepare_writes_only_the_prompt_and_its_metadata(self):
        with tmpdir() as d:
            draft = os.path.join(d, "draft.txt")
            write_text(draft, DRAFT)
            botmode.prepare(draft, os.path.join(d, "work"), False)
            self.assertEqual(sorted(os.listdir(os.path.join(d, "work"))), ["prepare.json", "prompt-1.md"])
            self.assertNotIn(DRAFT, read_text(os.path.join(d, "work", "prepare.json")))

    def test_a_changed_draft_is_refused(self):
        with tmpdir() as d:
            draft, work = self.setup(d)
            botmode.rewrite_prompt(draft, work)
            write_text(draft, DRAFT + " Edited.")
            with self.assertRaises(botmode.BotModeError) as cm:
                botmode.ingest(draft, work, False)
            self.assertIn("hash mismatch", str(cm.exception))

    def test_reply_1_changed_after_rewrite_prompt_is_refused(self):
        with tmpdir() as d:
            draft, work = self.setup(d)
            botmode.rewrite_prompt(draft, work)
            write_text(os.path.join(work, "reply-1.json"), reply([att("journalist", Q, 1)], rewrite=REWRITE))
            with self.assertRaises(botmode.BotModeError) as cm:
                botmode.ingest(draft, work, False)
            self.assertIn("reply-1.json changed", str(cm.exception))

    def test_check_before_rewrite_prompt_is_refused(self):
        with tmpdir() as d:
            draft, work = self.setup(d)
            with self.assertRaises(botmode.BotModeError):
                botmode.ingest(draft, work, False)

    def test_apology_setting_must_match_prepare(self):
        with tmpdir() as d:
            draft, work = self.setup(d, apology=True)
            botmode.rewrite_prompt(draft, work)
            with self.assertRaises(botmode.BotModeError) as cm:
                botmode.ingest(draft, work, False)
            self.assertIn("apology mode", str(cm.exception))

    def test_no_rewrite_means_no_round_2(self):
        with tmpdir() as d:
            draft, work = self.setup(d, rewrite="")
            self.assertEqual(botmode.rewrite_prompt(draft, work)["rewrite_status"], "no_rewrite_given")
            self.assertFalse(os.path.exists(os.path.join(work, "prompt-2.md")))
            res = botmode.ingest(draft, work, False)
            self.assertIsNone(res["rewrite_run"])

    def test_empty_and_oversized_drafts_are_refused(self):
        with tmpdir() as d:
            p = os.path.join(d, "d.txt")
            for text in ("  \n", "x" * 5001):
                write_text(p, text)
                with self.assertRaises(botmode.BotModeError):
                    botmode.prepare(p, os.path.join(d, "w"), False)


if __name__ == "__main__":
    unittest.main()
