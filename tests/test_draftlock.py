import unittest

from cringe_panel.draftlock import check_text

DRAFT = "Most bottles are just glorified cups.\nOnly the first 1,000 bottles ship \u201cbefore Christmas\u201d."


class DraftLockTests(unittest.TestCase):
    def test_exact_quote_passes(self):
        self.assertEqual(check_text("Most bottles are just glorified cups.", DRAFT), (True, ""))

    def test_fabricated_quote_is_rejected(self):
        self.assertEqual(check_text("Most bottles are basically useless cups.", DRAFT), (False, "quote_not_in_draft"))

    def test_changed_capital_letters_fail(self):
        self.assertEqual(check_text("most bottles are just glorified cups", DRAFT), (False, "quote_not_in_draft"))

    def test_changed_punctuation_fails(self):
        self.assertEqual(check_text("Only the first 1000 bottles ship", DRAFT), (False, "quote_not_in_draft"))

    def test_curly_and_straight_quotes_match(self):
        self.assertTrue(check_text('ship "before Christmas"', DRAFT)[0])

    def test_whitespace_runs_and_line_breaks_pass(self):
        self.assertTrue(check_text("glorified cups.  Only the first", DRAFT)[0])

    def test_empty_short_long_and_wordy_quotes_fail(self):
        self.assertEqual(check_text("  ", DRAFT), (False, "quote_empty"))
        self.assertEqual(check_text("Most", DRAFT), (False, "quote_too_short"))
        self.assertEqual(check_text("x" * 161, "x" * 200), (False, "quote_too_long"))
        words = " ".join(["ab"] * 21)
        self.assertEqual(check_text(words, words), (False, "quote_too_many_words"))


if __name__ == "__main__":
    unittest.main()
