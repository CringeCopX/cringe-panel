"""Quote-lock for a draft: an attack or a marker only counts if its quote appears word for word in the draft.

It reuses normalize() and the quote limits of quotelock.py, which is copied unchanged from Cringe Index.
Allowed differences: runs of whitespace and curly versus straight quotes. Capital letters, punctuation and word order
must match. Code makes the accept or reject decision, never the model.
"""
from __future__ import annotations

from .quotelock import normalize
from .schema import QUOTE_MAX_CHARS, QUOTE_MAX_WORDS, QUOTE_MIN_CHARS


def check_text(quote: str, text: str):
    """Return (ok, reason). reason is "" when ok, else a short code."""
    q = normalize(quote)
    if not q:
        return False, "quote_empty"
    if len(q) < QUOTE_MIN_CHARS:
        return False, "quote_too_short"
    if len(q) > QUOTE_MAX_CHARS:
        return False, "quote_too_long"
    if len(q.split()) > QUOTE_MAX_WORDS:
        return False, "quote_too_many_words"
    if q not in normalize(text):
        return False, "quote_not_in_draft"
    return True, ""
