import unittest

from cringe_panel import grok_client, panel

from .helpers import DRAFT, REWRITE, att, reply

Q_DRAFT = "drops the vowels because the future doesn't need them"
Q_REWRITE = "we are telling you early"


def api(*replies, apology=False):
    c = grok_client.MockClient(list(replies))
    r1, r2 = grok_client.run_api(c, DRAFT, apology)
    return c, panel.combine(DRAFT, r1, r2, apology)


class RewriteTests(unittest.TestCase):
    def test_one_rewrite_is_panelled_and_both_scores_are_kept(self):
        c, res = api(reply([att("journalist", Q_DRAFT, 3)], rewrite=REWRITE), reply([att("journalist", Q_REWRITE, 1)]))
        self.assertEqual([x["want_rewrite"] for x in c.calls], [True, False])
        self.assertEqual(c.calls[1]["text"], REWRITE)
        self.assertEqual((res["draft"]["score"], res["rewrite_run"]["score"]), (3, 1))

    def test_the_panel_stops_after_one_rewrite(self):
        c, res = api(reply([], rewrite=REWRITE), reply([], rewrite="A second rewrite that must never be used."),
                     reply([], rewrite="A third."))
        self.assertEqual(len(c.calls), 2)
        self.assertEqual(res["rewrite"], REWRITE)
        self.assertTrue(res["second_rewrite_ignored"])

    def test_attacks_on_the_rewrite_are_checked_against_the_rewrite(self):
        c, res = api(reply([], rewrite=REWRITE), reply([att("journalist", Q_DRAFT, 3)]))
        self.assertEqual(res["rewrite_run"]["score"], 0)
        self.assertEqual(res["rewrite_run"]["dropped"][0]["reason"], "quote_not_in_draft")

    def test_no_rewrite_means_one_call_and_no_second_score(self):
        for bad, why in (("", "no_rewrite_given"), (DRAFT + "  ", "rewrite_same_as_draft"), ("x" * 5001, "rewrite_too_long")):
            c, res = api(reply([], rewrite=bad))
            self.assertEqual(len(c.calls), 1)
            self.assertEqual((res["rewrite_status"], res["rewrite_run"]), (why, None))

    def test_unusable_first_reply_stops_before_a_rewrite(self):
        c = grok_client.MockClient(["not json"])
        r1, r2 = grok_client.run_api(c, DRAFT, False)
        self.assertEqual((len(c.calls), r2), (1, None))


if __name__ == "__main__":
    unittest.main()
