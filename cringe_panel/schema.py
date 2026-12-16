"""Reply shapes and strict validation. Standard library only.

The model (or a bot in bot mode) returns one JSON object:
  {"attacks": [...], "apology_markers": [...], "rewrite": "..."}
Validation here checks shape only. Whether a quote is really in the draft is decided in draftlock.py, and the score
is computed in risk.py. Fields the code does not know, such as a "risk_score" the model adds, are never read.
"""
from __future__ import annotations

import json

# Quote limits, the same values as Cringe Index (quotelock.py imports these three names).
QUOTE_MIN_CHARS = 8
QUOTE_MAX_CHARS = 160
QUOTE_MAX_WORDS = 20

DRAFT_MAX_CHARS = 5000
WHY_MAX_CHARS = 240
REWRITE_MAX_CHARS = 5000
MAX_ATTACKS_PER_ROLE = 3
SEVERITY_MIN, SEVERITY_MAX = 1, 3

# role id -> (display name, who they are). Order is the report order.
ROLES = {
    "journalist": ("Journalist", "a reporter looking for a headline about the brand"),
    "meme_poster": ("Meme poster", "an account that turns lines into jokes and screenshots"),
    "competitor": ("Competitor", "a rival brand's social team looking for an opening"),
    "lawyer": ("Lawyer", "a lawyer reading for claims, promises and admissions"),
    "offended_group": ("Most likely offended group", "the readers this draft is most likely to hurt or leave out"),
}

# Apology mode: 7 yes/no markers. "good" markers help an apology, the "red_flag" marker hurts it.
# marker id -> (polarity, what counts as present)
APOLOGY_MARKERS = {
    "explicit_apology": ("good", "says sorry or apologises in plain words"),
    "names_the_harm": ("good", "names what went wrong, specifically"),
    "takes_responsibility": ("good", "says the brand itself caused it, without blaming others"),
    "addresses_affected": ("good", "speaks to the people who were hurt or let down"),
    "concrete_fix": ("good", "says what will change, concretely"),
    "follow_up": ("good", "gives a date, a check-in or a way to follow progress"),
    "conditional_or_deflecting": ("red_flag", "uses 'if anyone was offended', 'mistakes were made', blames the reader or a third party"),
}


class SchemaError(ValueError):
    """One attack or marker has the wrong shape. The message is a short reason code."""


class ReplyError(ValueError):
    """The whole reply is not usable."""


def parse_reply(text: str) -> dict:
    """Return the reply object. Raises ReplyError if it is not a JSON object with an attacks list."""
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        raise ReplyError("reply is not valid JSON")
    if not isinstance(data, dict):
        raise ReplyError("reply must be a JSON object")
    if not isinstance(data.get("attacks"), list):
        raise ReplyError('reply has no "attacks" list')
    markers = data.get("apology_markers", [])
    if not isinstance(markers, list):
        raise ReplyError('"apology_markers" must be a list')
    rewrite = data.get("rewrite", "")
    if rewrite is None:
        rewrite = ""
    if not isinstance(rewrite, str):
        raise ReplyError('"rewrite" must be text')
    known = ("attacks", "apology_markers", "rewrite")
    return {"attacks": data["attacks"], "apology_markers": markers, "rewrite": rewrite,
            "ignored_fields": sorted(k for k in data if k not in known), "raw": data}


def validate_attack(a) -> dict:
    """Return {"role", "quote", "why", "severity"} or raise SchemaError."""
    if not isinstance(a, dict):
        raise SchemaError("attack_not_an_object")
    role = a.get("role")
    if role not in ROLES:
        raise SchemaError("unknown_role")
    quote, why = a.get("quote"), a.get("why")
    if not isinstance(quote, str):
        raise SchemaError("quote_missing")
    if not isinstance(why, str) or not why.strip():
        raise SchemaError("why_missing")
    if len(why) > WHY_MAX_CHARS:
        raise SchemaError("why_too_long")
    sev = a.get("severity")
    if isinstance(sev, bool) or not isinstance(sev, int) or not SEVERITY_MIN <= sev <= SEVERITY_MAX:
        raise SchemaError("severity_not_1_to_3")
    return {"role": role, "quote": quote, "why": why.strip(), "severity": sev}


def validate_marker(m) -> dict:
    """Return {"marker", "present", "quote"} or raise SchemaError."""
    if not isinstance(m, dict):
        raise SchemaError("marker_not_an_object")
    name = m.get("marker")
    if name not in APOLOGY_MARKERS:
        raise SchemaError("unknown_marker")
    present = m.get("present")
    if not isinstance(present, bool):
        raise SchemaError("present_not_true_or_false")
    quote = m.get("quote", "")
    if quote is None:
        quote = ""
    if not isinstance(quote, str):
        raise SchemaError("quote_not_text")
    return {"marker": name, "present": present, "quote": quote}
