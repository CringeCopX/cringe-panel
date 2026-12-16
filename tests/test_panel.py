import json
import unittest

from cringe_panel import panel
from cringe_panel.schema import ROLES, ReplyError, parse_reply

from .helpers import DRAFT, att, reply

Q1 = "drops the vowels because the future doesn't need them"
Q2 = "Prices go up 15% from Monday."


def run(text, **kw):
    return panel.evaluate(DRAFT, parse_reply(text), kw.get("apology", False))


class PanelTests(unittest.TestCase):
    def test_attack_with_a_fake_quote_is_dropped(self):
        r = run(reply([att("journalist", "drops the vowels because nobody likes them", 3), att("lawyer", Q2, 1)]))
        self.assertEqual([a["role"] for a in r["accepted"]], ["lawyer"])
        self.assertEqual(r["dropped"], [{"role": "journalist", "quote": "drops the vowels because nobody likes them", "reason": "quote_not_in_draft"}])
        self.assertEqual(r["score"], 1)

    def test_clean_draft_scores_zero(self):
        r = run(reply([]))
        self.assertEqual((r["score"], r["accepted"], r["dropped"]), (0, [], []))
        self.assertEqual(r["role_scores"], {k: 0 for k in ROLES})

    def test_score_is_the_sum_of_accepted_severities(self):
        r = run(reply([att("journalist", Q1, 3), att("meme_poster", Q1, 2), att("lawyer", Q2, 1)]))
        self.assertEqual(r["score"], 6)
        self.assertEqual(r["role_scores"]["journalist"], 3)

    def test_dropped_attacks_add_nothing_to_the_score(self):
        r = run(reply([att("journalist", Q1, 1), att("lawyer", "a quote that is not in the draft", 3)]))
        self.assertEqual(r["score"], 1)

    def test_score_is_capped_at_10(self):
        attacks = [att(role, q, 3) for role in ROLES for q in (Q1, Q2, "Our new name drops")]
        r = run(reply(attacks))
        self.assertEqual(len(r["accepted"]), 15)
        self.assertEqual(r["uncapped_sum"], 45)
        self.assertEqual(r["score"], 10)

    def test_a_score_from_the_model_is_ignored(self):
        r = run(reply([att("journalist", "not in the draft at all", 3)], risk_score=9, score=9))
        self.assertEqual(r["score"], 0)
        self.assertEqual(r["ignored_fields"], ["risk_score", "score"])

    def test_fourth_attack_for_a_role_is_dropped(self):
        qs = [Q1, Q2, "Our new name drops", "the future doesn't need them"]
        r = run(reply([att("meme_poster", q, 1) for q in qs]))
        self.assertEqual(len(r["accepted"]), 3)
        self.assertEqual(r["dropped"][0]["reason"], "over_role_limit")
        self.assertEqual(r["score"], 3)

    def test_bad_shapes_are_dropped_with_a_reason(self):
        bad = [att("intern", Q1), att("lawyer", Q1, 4), att("lawyer", Q1, True), {"role": "lawyer", "quote": Q1, "severity": 1}, "text"]
        r = run(reply(bad))
        self.assertEqual([d["reason"] for d in r["dropped"]],
                         ["unknown_role", "severity_not_1_to_3", "severity_not_1_to_3", "why_missing", "attack_not_an_object"])
        self.assertEqual(r["score"], 0)

    def test_duplicate_attack_in_one_role_counts_once(self):
        r = run(reply([att("journalist", Q1, 2), att("journalist", "drops the vowels  because the future doesn't need them", 2)]))
        self.assertEqual(r["score"], 2)
        self.assertEqual(r["dropped"][0]["reason"], "duplicate_attack")

    def test_the_same_line_may_be_attacked_by_two_roles(self):
        self.assertEqual(run(reply([att("journalist", Q1, 2), att("lawyer", Q1, 2)]))["score"], 4)

    def test_garbage_replies_raise(self):
        for text in ("not json", "[]", json.dumps({"attacks": "x"}), json.dumps({"attacks": [], "rewrite": 5})):
            with self.assertRaises(ReplyError):
                parse_reply(text)


if __name__ == "__main__":
    unittest.main()
