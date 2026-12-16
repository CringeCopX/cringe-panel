import unittest

from cringe_panel import panel
from cringe_panel.schema import APOLOGY_MARKERS, parse_reply

from .helpers import reply

TEXT = "We're sorry if anyone was offended. A partner wrote it. Every notification will be reviewed by a person."


def m(name, present, quote=""):
    return {"marker": name, "present": present, "quote": quote}


def run(markers, apology=True):
    return panel.evaluate(TEXT, parse_reply(reply([], markers)), apology)["apology"]


class ApologyTests(unittest.TestCase):
    def test_seven_markers_six_good_one_red_flag(self):
        self.assertEqual(len(APOLOGY_MARKERS), 7)
        self.assertEqual(sorted(v[0] for v in APOLOGY_MARKERS.values()), ["good"] * 6 + ["red_flag"])

    def test_present_marker_needs_a_quote(self):
        ap = run([m("explicit_apology", True, "")])
        self.assertFalse(ap["markers"]["explicit_apology"]["present"])
        self.assertEqual(ap["drops"], [{"marker": "explicit_apology", "reason": "present_but_quote_empty"}])

    def test_present_marker_with_a_fake_quote_is_absent(self):
        ap = run([m("takes_responsibility", True, "We take full responsibility")])
        self.assertFalse(ap["markers"]["takes_responsibility"]["present"])
        self.assertEqual(ap["drops"][0]["reason"], "present_but_quote_not_in_draft")
        self.assertEqual(ap["good_present"], 0)

    def test_quoted_markers_count(self):
        ap = run([m("explicit_apology", True, "We're sorry if anyone was offended"),
                  m("concrete_fix", True, "Every notification will be reviewed by a person"),
                  m("conditional_or_deflecting", True, "sorry if anyone was offended")])
        self.assertEqual((ap["good_present"], ap["good_total"], ap["red_flags_present"]), (2, 6, ["conditional_or_deflecting"]))

    def test_every_marker_is_reported_even_when_unanswered(self):
        ap = run([m("follow_up", False)])
        self.assertEqual(set(ap["markers"]), set(APOLOGY_MARKERS))
        self.assertEqual(len(ap["unanswered"]), 6)
        self.assertNotIn("follow_up", ap["unanswered"])

    def test_duplicate_and_unknown_markers_are_dropped(self):
        ap = run([m("follow_up", False), m("follow_up", True, "Every notification will be reviewed"), m("vibes", True, "A partner wrote it")])
        self.assertEqual([d["reason"] for d in ap["drops"]], ["duplicate_marker", "unknown_marker"])
        self.assertFalse(ap["markers"]["follow_up"]["present"])

    def test_markers_are_not_scored_without_apology_mode(self):
        self.assertIsNone(run([m("explicit_apology", True, "We're sorry if anyone was offended")], apology=False))


if __name__ == "__main__":
    unittest.main()
