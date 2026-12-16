"""Plain-text report. The first line always says it is an automated critique, not a fact."""
from __future__ import annotations

import textwrap

from . import __version__
from .schema import APOLOGY_MARKERS, ROLES

FIRST_LINE = "AUTOMATED CRITIQUE, NOT A FACT: simulated hostile readers, checked by code. It predicts nothing."


def _wrap(text, indent):
    return "\n".join(textwrap.fill(p, 100, initial_indent=indent, subsequent_indent=indent) if p.strip() else ""
                     for p in text.split("\n"))


def _panel(lines, title, run, apology):
    lines.append(title)
    lines.append("  Risk score: %d / %d  (%d attacks passed quote-lock, %d dropped; severity sum before the cap: %d)"
                 % (run["score"], run["score_cap"], len(run["accepted"]), len(run["dropped"]), run["uncapped_sum"]))
    for role, (name, _) in ROLES.items():
        mine = [a for a in run["accepted"] if a["role"] == role]
        lines.append("  %s: %d" % (name, run["role_scores"][role]) + ("" if mine else "  (no quoted attack)"))
        for a in mine:
            lines.append('    [severity %d] "%s"' % (a["severity"], a["quote"]))
            lines.append(_wrap(a["why"], "        "))
    if run["dropped"]:
        lines.append("  Dropped by code:")
        for d in run["dropped"]:
            lines.append('    %s: %s%s' % (d["role"], d["reason"], ' "%s"' % d["quote"] if d["quote"] else ""))
    if run["ignored_fields"]:
        lines.append("  Ignored fields in the reply (code does not read them): " + ", ".join(run["ignored_fields"]))
    if apology and run["apology"]:
        ap = run["apology"]
        lines.append("  Apology markers: %d of %d good markers quoted; red flag: %s"
                     % (ap["good_present"], ap["good_total"], ", ".join(ap["red_flags_present"]) or "none quoted"))
        for m, (polarity, _) in APOLOGY_MARKERS.items():
            slot = ap["markers"][m]
            tag = "red flag" if polarity == "red_flag" else "good"
            if slot["present"]:
                lines.append('    [yes] %s (%s): "%s"' % (m, tag, slot["quote"]))
            else:
                lines.append("    [no]  %s (%s)%s" % (m, tag, "" if slot["answered"] else ": not answered by the reply"))
        for d in ap["drops"]:
            lines.append("    marker dropped by code: %s: %s" % (d["marker"], d["reason"]))
    lines.append("")


def render(result: dict, label: str, mode: str, draft_sha: str) -> str:
    lines = [FIRST_LINE,
             "Cringe Panel %s | mode: %s | model label: %s | draft sha256: %s" % (__version__, mode, label, draft_sha[:12]),
             "The risk score is the sum of severities of attacks whose quote is word for word in the text, capped at 10.",
             "It counts quoted attacks. It is not a prediction of backlash.",
             ""]
    ap = result["apology_mode"]
    _panel(lines, "DRAFT", result["draft"], ap)
    if result["rewrite"]:
        lines.append("SAFER REWRITE (one rewrite, proposed by the model, not checked for facts)")
        lines.append(_wrap(result["rewrite"], "  "))
        lines.append("")
        if result["rewrite_run"]:
            _panel(lines, "REWRITE", result["rewrite_run"], ap)
        if result["second_rewrite_ignored"]:
            lines.append("A second rewrite in the reply was ignored: the panel stops after one rewrite.")
            lines.append("")
    else:
        lines.append("No rewrite was panelled (%s)." % result["rewrite_status"])
        lines.append("")
    after = "%d / 10" % result["rewrite_run"]["score"] if result["rewrite_run"] else "not scored"
    lines.append("SUMMARY: draft %d / 10, rewrite %s" % (result["draft"]["score"], after))
    return "\n".join(lines) + "\n"
